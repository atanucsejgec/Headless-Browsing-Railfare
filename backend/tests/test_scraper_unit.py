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
