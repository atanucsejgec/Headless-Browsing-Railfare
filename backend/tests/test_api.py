import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.scraper import ScrapeError, ScrapeTimeout, TrainNotOnRoute
from app.stations import StationStore, parse_station_js

KEY = {"X-API-Key": "secret"}
TRAIN = {"number": "33812", "name": "BNJ SDAH LOCAL", "departs": "02:58", "arrives": "05:05",
         "duration": "02:07", "runsOn": ["Sun"], "type": "pass", "fromCode": "BNJ", "toCode": "SDAH"}
FARE = {"train": {"number": "33812", "name": "BNJ SDAH LOCAL"}, "distanceKm": 79,
        "fares": [{"class": "GN", "label": "General", "amount": 20}], "currency": "INR"}


class FakeScraper:
    def __init__(self, trains=None, fare=None, error=None):
        self.trains, self.fare, self.error = trains if trains is not None else [TRAIN], fare or FARE, error
        self.fare_calls = 0

    async def start(self): pass
    async def stop(self): pass

    async def get_trains(self, src, dst):
        if self.error:
            raise self.error
        return self.trains

    async def get_fare(self, src, dst, train_no):
        self.fare_calls += 1
        if self.error:
            raise self.error
        return self.fare


@pytest.fixture
def make_client(fixture_text, monkeypatch):
    monkeypatch.setenv("API_KEY", "secret")
    store = StationStore(parse_station_js(fixture_text("station_code.js")))

    def make(scraper=None):
        scraper = scraper or FakeScraper()
        return TestClient(create_app(scraper=scraper, stations=store)), scraper
    return make


def test_health_needs_no_key(make_client):
    client, _ = make_client()
    with client:
        assert client.get("/health").json() == {"ok": True}


def test_missing_key_is_401(make_client):
    client, _ = make_client()
    with client:
        r = client.get("/stations?q=bnj")
    assert r.status_code == 401
    assert r.json()["error"] == "unauthorized"


def test_wrong_key_is_401(make_client):
    client, _ = make_client()
    with client:
        assert client.get("/stations?q=bnj", headers={"X-API-Key": "nope"}).status_code == 401


def test_stations_search(make_client):
    client, _ = make_client()
    with client:
        r = client.get("/stations?q=bnj", headers=KEY)
    assert r.status_code == 200
    assert r.json()[0] == {"code": "BNJ", "name": "BANGAON JN"}


def test_stations_query_too_short(make_client):
    client, _ = make_client()
    with client:
        r = client.get("/stations?q=b", headers=KEY)
    assert r.status_code == 400
    assert r.json()["error"] == "bad_request"


def test_trains_ok(make_client):
    client, _ = make_client()
    with client:
        r = client.get("/trains?from=bnj&to=SDAH", headers=KEY)
    assert r.status_code == 200
    body = r.json()
    assert body["from"] == {"code": "BNJ", "name": "BANGAON JN"}
    assert body["to"] == {"code": "SDAH", "name": "SEALDAH"}
    assert body["trains"] == [TRAIN]


def test_trains_same_station_is_400(make_client):
    client, _ = make_client()
    with client:
        assert client.get("/trains?from=BNJ&to=BNJ", headers=KEY).status_code == 400


def test_unknown_station_is_404(make_client):
    client, _ = make_client()
    with client:
        r = client.get("/trains?from=ZZZZ&to=SDAH", headers=KEY)
    assert r.status_code == 404
    assert r.json()["error"] == "unknown_station"


def test_no_trains_is_404(make_client):
    client, _ = make_client(FakeScraper(trains=[]))
    with client:
        r = client.get("/trains?from=BNJ&to=SDAH", headers=KEY)
    assert r.status_code == 404
    assert r.json()["error"] == "no_trains"


def test_fare_ok(make_client):
    client, _ = make_client()
    with client:
        r = client.get("/fare?from=BNJ&to=SDAH&train=33812", headers=KEY)
    assert r.status_code == 200
    assert r.json() == FARE


def test_fare_train_not_on_route_is_404(make_client):
    client, _ = make_client(FakeScraper(error=TrainNotOnRoute("99999")))
    with client:
        r = client.get("/fare?from=BNJ&to=SDAH&train=99999", headers=KEY)
    assert r.status_code == 404
    assert r.json()["error"] == "train_not_on_route"


def test_fare_bad_train_number_is_400(make_client):
    client, _ = make_client()
    with client:
        assert client.get("/fare?from=BNJ&to=SDAH&train=abc'x", headers=KEY).status_code == 400


def test_scrape_error_is_502(make_client):
    client, _ = make_client(FakeScraper(error=ScrapeError("changed")))
    with client:
        r = client.get("/trains?from=BNJ&to=SDAH", headers=KEY)
    assert r.status_code == 502
    assert r.json()["error"] == "scrape_failed"


def test_scrape_timeout_is_504(make_client):
    client, _ = make_client(FakeScraper(error=ScrapeTimeout("slow")))
    with client:
        r = client.get("/fare?from=BNJ&to=SDAH&train=33812", headers=KEY)
    assert r.status_code == 504
    assert r.json()["error"] == "timeout"


def test_fare_is_cached(make_client):
    client, scraper = make_client()
    with client:
        client.get("/fare?from=BNJ&to=SDAH&train=33812", headers=KEY)
        client.get("/fare?from=bnj&to=sdah&train=33812", headers=KEY)
    assert scraper.fare_calls == 1


def test_unexpected_scraper_error_is_502_json(make_client):
    client, _ = make_client(FakeScraper(error=RuntimeError("boom")))
    with client:
        r = client.get("/trains?from=BNJ&to=SDAH", headers=KEY)
    assert r.status_code == 502
    assert r.json()["error"] == "scrape_failed"
