"""Live tests: these open a real headless browser against etrain.info.

Run with:  .venv/bin/pytest -m live
"""
import pytest

from app.scraper import Scraper, TrainNotOnRoute
from app.stations import Station

pytestmark = pytest.mark.live

BNJ = Station("BNJ", "BANGAON JN")
SDAH = Station("SDAH", "SEALDAH")
KOAA = Station("KOAA", "KOLKATA")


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
