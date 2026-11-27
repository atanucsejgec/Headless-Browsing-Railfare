"""FastAPI app: the HTTP API the Android app talks to.

Endpoints (all except /health need header  X-API-Key: <API_KEY env var>):
  GET /health
  GET /stations?q=bong
  GET /trains?from=BNJ&to=SDAH
  GET /fare?from=BNJ&to=SDAH&train=33812
"""
from __future__ import annotations

import logging
import os
import re
import secrets
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.cache import TTLCache
from app.scraper import Scraper, ScrapeError, ScrapeTimeout, TrainNotOnRoute
from app.stations import Station, StationStore

log = logging.getLogger("railfare")

TRAINS_TTL = 6 * 60 * 60
FARE_TTL = 24 * 60 * 60


class ApiError(Exception):
    def __init__(self, status: int, error: str, message: str):
        self.status, self.error, self.message = status, error, message


def create_app(scraper=None, stations: StationStore | None = None) -> FastAPI:
    scraper = scraper or Scraper()
    stations = stations or StationStore()
    trains_cache = TTLCache(TRAINS_TTL)
    fare_cache = TTLCache(FARE_TTL)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        await scraper.start()
        try:
            await stations.ensure_fresh()
        except Exception:
            log.exception("could not load station list at startup; will retry on first request")
        yield
        await scraper.stop()

    app = FastAPI(title="Railway Fare API", lifespan=lifespan)

    @app.exception_handler(ApiError)
    async def api_error(_: Request, e: ApiError):
        return JSONResponse(status_code=e.status, content={"error": e.error, "message": e.message})

    @app.middleware("http")
    async def check_api_key(request: Request, call_next):
        if request.url.path != "/health":
            expected = os.environ.get("API_KEY", "")
            given = request.headers.get("X-API-Key", "")
            if not expected or not secrets.compare_digest(given, expected):
                return JSONResponse(status_code=401, content={"error": "unauthorized", "message": "Missing or wrong API key"})
        return await call_next(request)

    async def station(code: str) -> Station:
        try:
            await stations.ensure_fresh()
        except Exception as e:
            raise ApiError(502, "scrape_failed", "Could not load the station list") from e
        found = stations.get(code)
        if not found:
            raise ApiError(404, "unknown_station", f"Unknown station code: {code}")
        return found

    async def route(from_code: str, to_code: str) -> tuple[Station, Station]:
        src, dst = await station(from_code), await station(to_code)
        if src.code == dst.code:
            raise ApiError(400, "bad_request", "From and To must be different stations")
        return src, dst

    async def scrape(call):
        try:
            return await call
        except TrainNotOnRoute as e:
            raise ApiError(404, "train_not_on_route", f"Train is not on this route ({e})") from e
        except ScrapeTimeout as e:
            raise ApiError(504, "timeout", "etrain.info took too long to respond") from e
        except ScrapeError as e:
            log.warning("scrape failed: %s", e)
            raise ApiError(502, "scrape_failed", "Could not read data from etrain.info") from e
        except Exception as e:  # anything unexpected still answers with our JSON error shape
            log.exception("unexpected scraper failure")
            raise ApiError(502, "scrape_failed", "Could not read data from etrain.info") from e

    @app.get("/health")
    async def health():
        return {"ok": True}

    @app.get("/stations")
    async def search_stations(q: str = ""):
        if len(q.strip()) < 2:
            raise ApiError(400, "bad_request", "Type at least 2 characters")
        try:
            await stations.ensure_fresh()
        except Exception as e:
            raise ApiError(502, "scrape_failed", "Could not load the station list") from e
        return [{"code": s.code, "name": s.name} for s in stations.search(q)]

    @app.get("/trains")
    async def trains(request: Request):
        src, dst = await route(request.query_params.get("from", ""), request.query_params.get("to", ""))
        key = (src.code, dst.code)
        result = trains_cache.get(key)
        if result is None:
            result = await scrape(scraper.get_trains(src, dst))
            if not result:
                raise ApiError(404, "no_trains", f"No trains found from {src.name} to {dst.name}")
            trains_cache.set(key, result)
        return {"from": {"code": src.code, "name": src.name}, "to": {"code": dst.code, "name": dst.name}, "trains": result}

    @app.get("/fare")
    async def fare(request: Request):
        src, dst = await route(request.query_params.get("from", ""), request.query_params.get("to", ""))
        train_no = request.query_params.get("train", "").strip()
        if not re.fullmatch(r"[0-9A-Za-z]{1,6}", train_no):
            raise ApiError(400, "bad_request", "Train number looks wrong")
        key = (src.code, dst.code, train_no)
        result = fare_cache.get(key)
        if result is None:
            result = await scrape(scraper.get_fare(src, dst, train_no))
            fare_cache.set(key, result)
        return result

    return app


app = create_app()
