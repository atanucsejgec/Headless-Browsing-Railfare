"""A tiny in-memory cache whose entries expire after `ttl_seconds`."""
from __future__ import annotations

import time
from typing import Any, Callable


class TTLCache:
    def __init__(self, ttl_seconds: float, clock: Callable[[], float] = time.monotonic, max_items: int = 1000):
        self.ttl = ttl_seconds
        self._clock = clock
        self._max = max_items
        self._data: dict[Any, tuple[float, Any]] = {}

    def get(self, key):
        item = self._data.get(key)
        if item is None:
            return None
        expires, value = item
        if self._clock() > expires:
            del self._data[key]
            return None
        return value

    def set(self, key, value) -> None:
        if len(self._data) >= self._max:
            self._data.pop(next(iter(self._data)))  # drop the oldest entry
        self._data[key] = (self._clock() + self.ttl, value)
