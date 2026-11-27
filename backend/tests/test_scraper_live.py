"""Live tests: these open a real headless browser against etrain.info.

Run with:  .venv/bin/pytest -m live
"""
import asyncio
import time

import pytest

from app.scraper import Scraper, TrainNotOnRoute
from app.stations import Station

pytestmark = pytest.mark.live

BNJ = Station("BNJ", "BANGAON JN")
SDAH = Station("SDAH", "SEALDAH")
KOAA = Station("KOAA", "KOLKATA")


class SlowFareScraper(Scraper):
    """Makes etrain's fare recalculation (ajax farecsv) answer slowly, like a busy server."""

    async def _prepare_page(self, page):
        await super()._prepare_page(page)

        async def slow(route):
            await asyncio.sleep(1.5)
            await route.continue_()
        await page.route("**/ajax.php?q=farecsv*", slow)


@pytest.fixture
async def scraper():
    s = Scraper()
    await s.start()
    yield s
    await s.stop()


async def test_trains_bnj_sdah(scraper):
    trains = await scraper.get_trains(BNJ, SDAH)
    assert "33812" in [t["number"] for t in trains]


async def test_fare_local_train(scraper):
    fare = await scraper.get_fare(BNJ, SDAH, "33812")
    assert fare["train"] == {"number": "33812", "name": "BNJ SDAH LOCAL"}
    assert {"class": "GN", "label": "General", "amount": 20} in fare["fares"]
    assert fare["distanceKm"] == 79
    assert fare["currency"] == "INR"
    assert fare["via"][0] == {"code": "CDP", "name": "CHANDPARA"}


async def test_fare_uses_requested_destination_not_train_terminus(scraper):
    # 30342 runs BNJ -> MJT; etrain preselects MJT (88 km, Rs 25). We ask for KOAA.
    fare = await scraper.get_fare(BNJ, KOAA, "30342")
    assert fare["distanceKm"] != 88


async def test_unknown_train_raises(scraper):
    with pytest.raises(TrainNotOnRoute):
        await scraper.get_fare(BNJ, SDAH, "99999")


async def test_fare_waits_for_recalculation_when_etrain_is_slow():
    s = SlowFareScraper()
    await s.start()
    try:
        fare = await s.get_fare(BNJ, KOAA, "30342")
    finally:
        await s.stop()
    # BNJ -> KOAA is 72 km; 88 km is the stale BNJ -> MJT value shown before recalculation.
    assert fare["distanceKm"] == 72
    assert {"class": "GN", "label": "General", "amount": 20} in fare["fares"]


async def test_route_with_no_trains_is_empty_list_quickly(scraper):
    t = time.monotonic()
    trains = await scraper.get_trains(Station("AA", "ATARIA"), Station("AAY", "ARALVAYMOZHI"))
    assert trains == []
    assert time.monotonic() - t < 15


async def test_real_browser_restart_between_searches():
    s = Scraper()
    s.restart_after = 1
    await s.start()
    try:
        first = s._browser
        assert await s.get_trains(BNJ, SDAH)
        assert s._browser is not first and not first.is_connected()
        assert await s.get_trains(BNJ, SDAH)  # works on the fresh browser
    finally:
        await s.stop()
