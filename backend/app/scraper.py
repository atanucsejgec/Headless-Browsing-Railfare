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
TOTAL_TIMEOUT_S = 45  # whole request, including waiting for a free tab; under the app's 60 s
NO_TRAINS_TEXT = "No matching trains found"
# Safeguard: a long-running Chromium slowly grows. Restart it after this many searches,
# or when the whole server (container) uses more memory than this. Render free = 512 MB.
RESTART_AFTER_SEARCHES = 100
RESTART_ABOVE_BYTES = 400 * 1024 * 1024
MAX_PARALLEL_PAGES = 2  # Render free plan has ~512 MB RAM
BLOCKED_TYPES = {"image", "font", "media"}
BLOCKED_HOSTS = ("google-analytics.com", "googletagmanager.com", "doubleclick.net", "googlesyndication.com")

# Runs inside the page: returns the cell texts of the table around the fare calculator.
READ_FARE_TABLE_JS = """() => {
  const table = document.querySelector('select[name=src]').closest('table');
  return [...table.querySelectorAll('tr')].map(r => [...r.cells].map(c => c.innerText.trim()));
}"""

# Runs inside the page: true once the train table, or etrain's "no trains" message, is shown.
TRAINS_READY_JS = """noTrains => !!document.querySelector('tr[data-train]') || document.body.innerText.includes(noTrains)"""

# Runs inside the page: true once the fare table shows prices for the stations we selected.
# Changing a dropdown makes etrain fetch new prices; meanwhile it shows "Loading, Please Wait...".
FARE_READY_JS = """([src, dest]) => {
  const s = document.querySelector('select[name=src]'), d = document.querySelector('select[name=dest]');
  if (!s || !d || s.value !== src || d.value !== dest) return false;
  const text = s.closest('table').innerText;
  return !text.includes('Loading') && text.includes('\u20b9');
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
        self.total_timeout_s = TOTAL_TIMEOUT_S
        self.restart_after = RESTART_AFTER_SEARCHES
        self.restart_above_bytes = RESTART_ABOVE_BYTES
        # Restart bookkeeping: tabs open right now, searches since last restart,
        # and whether a restart is waiting for open tabs to finish.
        self._cond = asyncio.Condition()
        self._active = 0
        self._uses = 0
        self._restarting = False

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

    async def _open_trains_page(self, page: Page, src: Station, dst: Station) -> bool:
        """Open the route's train list. Returns False if etrain says there are no trains."""
        await page.goto(trains_url(src, dst), wait_until="domcontentloaded")
        try:
            await page.wait_for_function(TRAINS_READY_JS, arg=NO_TRAINS_TEXT, timeout=PAGE_TIMEOUT_MS)
        except PlaywrightTimeout as e:
            # The page loaded but shows neither trains nor "no trains": layout changed or we were blocked.
            raise ScrapeError("train list not found on etrain page") from e
        return await page.locator("tr[data-train]").count() > 0

    def _memory_used(self) -> int | None:
        """Memory used by this whole container (Python + Chromium), or None if unknown."""
        return container_memory_bytes()

    def _needs_restart(self) -> bool:
        if self._uses >= self.restart_after:
            return True
        used = self._memory_used()
        return used is not None and used > self.restart_above_bytes

    async def _restart_browser(self) -> None:
        log.info("restarting browser after %d searches (memory %s bytes)", self._uses, self._memory_used())
        old, self._browser = self._browser, None
        try:
            if old is not None:
                await old.close()
            await self._launch()
        except Exception:
            # Leave _browser as None; _browser_ok() will try again on the next search.
            log.exception("browser restart failed")
        self._uses = 0

    async def _enter(self) -> None:
        async with self._cond:
            # While a restart is pending, new searches wait for it.
            await self._cond.wait_for(lambda: not self._restarting)
            self._active += 1

    async def _leave(self) -> None:
        async with self._cond:
            self._active -= 1
            self._uses += 1
            if not self._restarting and self._needs_restart():
                self._restarting = True
            # The last open tab to finish performs the restart.
            if self._restarting and self._active == 0:
                await self._restart_browser()
                self._restarting = False
                self._cond.notify_all()

    async def _with_page(self, work):
        """Open a fresh tab, run `work(page)`, always close the tab; map errors."""
        try:
            # One deadline for everything, including waiting for a free tab.
            async with asyncio.timeout(self.total_timeout_s):
                async with self._slots:
                    await self._enter()
                    context = None
                    try:
                        browser = await self._browser_ok()
                        context = await browser.new_context()
                        page = await context.new_page()
                        await self._prepare_page(page)
                        return await work(page)
                    finally:
                        if context is not None:
                            await context.close()
                        # shield: even if this request timed out, the bookkeeping must finish.
                        await asyncio.shield(self._leave())
        except (TimeoutError, PlaywrightTimeout) as e:
            raise ScrapeTimeout(str(e) or "took too long") from e
        except PlaywrightError as e:
            raise ScrapeError(str(e)) from e
        except (ValueError, KeyError, TypeError) as e:
            # Data on the page didn't have the shape we expect.
            raise ScrapeError(f"unexpected page data: {e!r}") from e

    async def _prepare_page(self, page: Page) -> None:
        page.set_default_timeout(PAGE_TIMEOUT_MS)
        await page.route("**/*", _block_heavy)

    async def get_trains(self, src: Station, dst: Station) -> list[dict]:
        async def work(page: Page) -> list[dict]:
            if not await self._open_trains_page(page, src, dst):
                return []
            raws = await page.eval_on_selector_all(
                "tr[data-train]", "rows => rows.map(r => r.getAttribute('data-train'))"
            )
            return [parse_train_json(json.loads(r)) for r in raws]

        return await self._with_page(work)

    async def get_fare(self, src: Station, dst: Station, train_no: str) -> dict:
        async def work(page: Page) -> dict:
            if not await self._open_trains_page(page, src, dst):
                raise TrainNotOnRoute(train_no)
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
                    if await select.locator(f"option[value='{code}']").count() == 0:
                        raise TrainNotOnRoute(f"{train_no} does not stop at {code}")
                    await select.select_option(code)
            # Wait until etrain has fetched and drawn the prices for exactly these stations.
            await page.wait_for_function(FARE_READY_JS, arg=[src.code, dst.code])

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


def container_memory_bytes() -> int | None:
    """Read the container's memory use from Linux cgroups (what Render's limit counts).

    Page cache that the kernel can drop on its own ("inactive_file") is not counted.
    Returns None outside a container or on systems without cgroups.
    """
    try:
        with open("/sys/fs/cgroup/memory.current") as f:  # cgroup v2
            used = int(f.read())
        with open("/sys/fs/cgroup/memory.stat") as f:
            for line in f:
                key, _, value = line.partition(" ")
                if key == "inactive_file":
                    used -= int(value)
                    break
        return used
    except (OSError, ValueError):
        pass
    try:
        with open("/sys/fs/cgroup/memory/memory.usage_in_bytes") as f:  # cgroup v1
            return int(f.read())
    except (OSError, ValueError):
        return None


async def _block_heavy(route) -> None:
    req = route.request
    if req.resource_type in BLOCKED_TYPES or any(h in req.url for h in BLOCKED_HOSTS):
        await route.abort()
    else:
        await route.continue_()
