"""Scraper behaviour that needs no real browser."""
import asyncio

import pytest

from app.scraper import Scraper, ScrapeTimeout
from app.stations import Station


async def test_busy_scraper_gives_up_with_timeout_instead_of_waiting_forever():
    s = Scraper()
    s.total_timeout_s = 0.2
    # Both browser slots are taken by other (stuck) requests.
    await s._slots.acquire()
    await s._slots.acquire()
    with pytest.raises(ScrapeTimeout):
        await asyncio.wait_for(s.get_trains(Station("BNJ", "BANGAON JN"), Station("SDAH", "SEALDAH")), 2)


# ---- browser restart safeguard (fake browser, no real Chromium) ----

class FakePage:
    def set_default_timeout(self, ms): pass
    async def route(self, pattern, handler): pass


class FakeContext:
    async def new_page(self): return FakePage()
    async def close(self): pass


class FakeBrowser:
    def __init__(self, n):
        self.n, self.closed = n, False
    def is_connected(self): return not self.closed
    async def new_context(self):
        assert not self.closed, "used a browser that was already closed"
        return FakeContext()
    async def close(self): self.closed = True


class FakeBrowserScraper(Scraper):
    def __init__(self, memory=None):
        super().__init__()
        self.launched: list[FakeBrowser] = []
        self.memory = memory  # bytes reported for the container, or None
    async def _launch(self):
        self._browser = FakeBrowser(len(self.launched))
        self.launched.append(self._browser)
    def _memory_used(self):
        return self.memory


async def _ok(page):
    return "ok"


async def test_browser_restarts_after_n_searches():
    s = FakeBrowserScraper()
    s.restart_after = 3
    await s._launch()
    for _ in range(3):
        await s._with_page(_ok)
    assert len(s.launched) == 2
    assert s.launched[0].closed and not s.launched[1].closed
    await s._with_page(_ok)  # counter was reset: no extra restart
    assert len(s.launched) == 2


async def test_browser_restarts_when_memory_is_high():
    s = FakeBrowserScraper(memory=450 * 1024 * 1024)
    await s._launch()
    await s._with_page(_ok)
    assert len(s.launched) == 2


async def test_no_restart_when_memory_unknown_or_low():
    for mem in (None, 200 * 1024 * 1024):
        s = FakeBrowserScraper(memory=mem)
        await s._launch()
        await s._with_page(_ok)
        assert len(s.launched) == 1


async def test_restart_waits_for_search_in_progress():
    s = FakeBrowserScraper()
    s.restart_after = 1
    await s._launch()
    release = asyncio.Event()

    async def slow(page):
        await release.wait()
        return "slow"

    slow_task = asyncio.create_task(s._with_page(slow))
    await asyncio.sleep(0.01)
    assert await s._with_page(_ok) == "ok"     # hits the limit while `slow` is still running
    assert not s.launched[0].closed             # must not pull the browser from under it
    release.set()
    assert await slow_task == "slow"
    assert s.launched[0].closed and len(s.launched) == 2

    # Requests arriving after the restart use the new browser.
    assert await s._with_page(_ok) == "ok"
