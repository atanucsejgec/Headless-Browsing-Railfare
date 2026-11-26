"""Indian railway station list.

etrain.info publishes every station in one plain JavaScript file:
    slist="AA,ATARIA;AABH,AMBIKA BHAWANI HALT;...";
No browser is needed for this part — a normal HTTP GET is enough.
"""
from __future__ import annotations

import re
import time
from dataclasses import dataclass

import httpx

STATION_JS_URL = "https://etrain.info/jscss/station_code.js"
REFRESH_SECONDS = 24 * 60 * 60
USER_AGENT = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36"


@dataclass(frozen=True)
class Station:
    code: str
    name: str


def parse_station_js(text: str) -> list[Station]:
    """Turn the `slist="CODE,NAME;..."` JavaScript into Station objects."""
    match = re.search(r'slist\s*=\s*"([^"]*)"', text)
    if not match:
        raise ValueError("station list not found in station_code.js")
    stations = []
    for entry in match.group(1).split(";"):
        code, _, name = entry.partition(",")
        if code and name:
            stations.append(Station(code.strip().upper(), name.strip()))
    return stations


def search(stations: list[Station], q: str, limit: int = 10) -> list[Station]:
    """Best matches first: code starts with q, then name starts with q, then name contains q."""
    q = q.strip().upper()
    if not q:
        return []
    code_prefix, name_prefix, contains = [], [], []
    for s in stations:
        if s.code.startswith(q):
            code_prefix.append(s)
        elif s.name.startswith(q):
            name_prefix.append(s)
        elif q in s.name:
            contains.append(s)
    # Within the code-prefix group, an exact code match beats longer codes.
    code_prefix.sort(key=lambda s: (s.code != q, len(s.code), s.code))
    return (code_prefix + name_prefix + contains)[:limit]


class StationStore:
    """Downloads the station list once and keeps it in memory, refreshing daily."""

    def __init__(self, stations: list[Station] | None = None):
        self._stations: list[Station] = stations or []
        self._by_code = {s.code: s for s in self._stations}
        self._loaded_at = time.monotonic() if stations else 0.0

    async def load(self) -> None:
        async with httpx.AsyncClient(timeout=30, headers={"User-Agent": USER_AGENT}) as client:
            resp = await client.get(STATION_JS_URL)
            resp.raise_for_status()
        self._stations = parse_station_js(resp.text)
        self._by_code = {s.code: s for s in self._stations}
        self._loaded_at = time.monotonic()

    async def ensure_fresh(self) -> None:
        """Load if empty or older than a day. If a refresh fails, keep the old list."""
        if self._stations and time.monotonic() - self._loaded_at < REFRESH_SECONDS:
            return
        try:
            await self.load()
        except Exception:
            if not self._stations:
                raise

    def get(self, code: str) -> Station | None:
        return self._by_code.get(code.strip().upper())

    def search(self, q: str) -> list[Station]:
        return search(self._stations, q)
