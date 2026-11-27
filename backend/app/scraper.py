"""Headless-browser scraping of etrain.info with Playwright.

How a person gets a fare on etrain.info, and what this code does the same way:
  1. Open  https://etrain.info/trains/<FROM>-to-<TO>   -> a table of trains appears
     (drawn by JavaScript, so plain HTTP can't see it — that's why we need a browser).
  2. Click a train's departure time                    -> a detail panel opens.
  3. Click "Fare Calculator"                           -> the fare table appears.
  4. Make sure From/To dropdowns are our stations, then read the table.

One Chromium is started when the server starts and reused; each request gets its
own fresh tab (a "context" + "page") that is closed afterwards.
"""
from __future__ import annotations

import asyncio
import json
import logging

from playwright.async_api import Browser, Page, Playwright, async_playwright
from playwright.async_api import Error as PlaywrightError
from playwright.async_api import TimeoutError as PlaywrightTimeout

from app.parsing import parse_fare_table, parse_train_json, parse_via, trains_url
from app.stations import Station

log = logging.getLogger(__name__)

PAGE_TIMEOUT_MS = 20_000
MAX_PARALLEL_PAGES = 2  # Render free plan has ~512 MB RAM
BLOCKED_TYPES = {"image", "font", "media"}
BLOCKED_HOSTS = ("google-analytics.com", "googletagmanager.com", "doubleclick.net", "googlesyndication.com")

# Runs inside the page: returns the cell texts of the table around the fare calculator.
READ_FARE_TABLE_JS = """() => {
  const table = document.querySelector('select[name=src]').closest('table');
  return [...table.querySelectorAll('tr')].map(r => [...r.cells].map(c => c.innerText.trim()));
}"""

# Runs inside the page: every stop of the train, from the "From" dropdown.
READ_STOPS_JS = """() => [...document.querySelectorAll('select[name=src] option')]
  .map(o => ({code: o.value, name: o.textContent.trim()}))"""


class ScrapeError(Exception):
    """etrain.info did not look the way we expected (site changed, or we were blocked)."""


class ScrapeTimeout(ScrapeError):
    """etrain.info took too long."""


class TrainNotOnRoute(Exception):
    """The requested train number is not in the list for this route."""


class Scraper:
    def __init__(self) -> None:
        self._pw: Playwright | None = None
        self._browser: Browser | None = None
        self._lock = asyncio.Lock()
        self._slots = asyncio.Semaphore(MAX_PARALLEL_PAGES)

    async def start(self) -> None:
        self._pw = await async_playwright().start()
        await self._launch()

    async def stop(self) -> None:
        if self._browser:
            await self._browser.close()
        if self._pw:
            await self._pw.stop()

    async def _launch(self) -> None:
        # --disable-dev-shm-usage: Docker's /dev/shm is tiny; avoids crashes.
        self._browser = await self._pw.chromium.launch(
            headless=True, args=["--disable-dev-shm-usage", "--no-sandbox"]
        )

    async def _browser_ok(self) -> Browser:
        async with self._lock:
            if self._browser is None or not self._browser.is_connected():
                log.warning("browser not running, relaunching")
                await self._launch()
            return self._browser

    async def _open_trains_page(self, page: Page, src: Station, dst: Station) -> None:
        await page.goto(trains_url(src, dst), wait_until="domcontentloaded")
        try:
            await page.wait_for_selector("tr[data-train]", timeout=PAGE_TIMEOUT_MS)
        except PlaywrightTimeout:
            # Either no trains on this route, or the page changed. Check for "no trains".
            if await page.locator("table").count() > 0 and await page.locator("tr[data-train]").count() == 0:
                return
            raise

    async def _with_page(self, work):
        """Open a fresh tab, run `work(page)`, always close the tab; map errors."""
        async with self._slots:
            browser = await self._browser_ok()
            context = await browser.new_context()
            try:
                page = await context.new_page()
                page.set_default_timeout(PAGE_TIMEOUT_MS)
                await page.route("**/*", _block_heavy)
                return await work(page)
            except PlaywrightTimeout as e:
                raise ScrapeTimeout(str(e)) from e
            except PlaywrightError as e:
                raise ScrapeError(str(e)) from e
            finally:
                await context.close()

    async def get_trains(self, src: Station, dst: Station) -> list[dict]:
        async def work(page: Page) -> list[dict]:
            await self._open_trains_page(page, src, dst)
            raws = await page.eval_on_selector_all(
                "tr[data-train]", "rows => rows.map(r => r.getAttribute('data-train'))"
            )
            return [parse_train_json(json.loads(r)) for r in raws]

        return await self._with_page(work)

    async def get_fare(self, src: Station, dst: Station, train_no: str) -> dict:
        async def work(page: Page) -> dict:
            await self._open_trains_page(page, src, dst)
            row = page.locator(f"tr[data-train*='\"num\":\"{train_no}\"']").first
            if await row.count() == 0:
                raise TrainNotOnRoute(train_no)
            train = json.loads(await row.get_attribute("data-train"))

            await row.locator("td:nth-child(4)").click()  # departure time cell
            await page.click("a.falcsmenu:visible")       # "Fare Calculator"
            await page.wait_for_selector("select[name=src]")

            # etrain preselects the train's own end points, which may differ from ours.
            for name, code in (("src", src.code), ("dest", dst.code)):
                select = page.locator(f"select[name={name}]")
                if await select.input_value() != code:
                    try:
                        await select.select_option(code, timeout=3000)
                    except PlaywrightTimeout as e:
                        raise TrainNotOnRoute(f"{train_no} does not stop at {code}") from e
            await page.wait_for_timeout(500)  # fare is recalculated by page JS

            distance, fares = parse_fare_table(await page.evaluate(READ_FARE_TABLE_JS))
            if not fares:
                raise ScrapeError("fare table found but no prices in it")
            via = parse_via(await page.evaluate(READ_STOPS_JS), src.code, dst.code)
            return {
                "train": {"number": train["num"], "name": train["name"]},
                "distanceKm": distance,
                "fares": fares,
                "via": via,
                "currency": "INR",
            }

        return await self._with_page(work)


async def _block_heavy(route) -> None:
    req = route.request
    if req.resource_type in BLOCKED_TYPES or any(h in req.url for h in BLOCKED_HOSTS):
        await route.abort()
    else:
        await route.continue_()
