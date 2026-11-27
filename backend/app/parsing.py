"""Pure functions that turn what we read from etrain.info into clean JSON.

Kept separate from the browser code so they can be tested on saved pages
(tests/fixtures) without opening a browser.
"""
from __future__ import annotations

import re

from app.stations import Station

BASE_URL = "https://etrain.info"

CLASS_LABELS = {
    "GN": "General",
    "SL": "Sleeper",
    "3A": "AC 3 Tier",
    "2A": "AC 2 Tier",
    "1A": "AC First",
    "CC": "Chair Car",
    "EC": "Executive Chair",
    "2S": "Second Sitting",
    "3E": "AC 3 Economy",
    "FC": "First Class",
}

DAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]

# A class code cell looks like "GN", "3A", "SL", "2S", "EC" ...
_CLASS_CODE = re.compile(r"^[0-9A-Z]{2,3}$")


def class_label(code: str) -> str:
    return CLASS_LABELS.get(code, code)


def parse_amount(text: str) -> int:
    """'₹ 1,690' -> 1690"""
    digits = re.sub(r"[^0-9]", "", text)
    if not digits:
        raise ValueError(f"no amount in {text!r}")
    return int(digits)


def parse_fare_table(rows: list[list[str]]) -> tuple[int | None, list[dict]]:
    """Read distance and per-class fares from the fare calculator's cell-text matrix.

    The calculator table contains (among dropdown rows) one row of class codes,
    e.g. ["3A", "SL", "GN"], immediately followed by a row of prices,
    e.g. ["₹ 1690", "₹ 635", "₹ 370"].
    """
    distance = None
    for row in rows:
        for cell in row:
            m = re.search(r"Distance:\s*([\d,]+)\s*Km", cell)
            if m:
                distance = int(m.group(1).replace(",", ""))

    fares: list[dict] = []
    for codes, prices in zip(rows, rows[1:]):
        if (
            codes
            and len(codes) == len(prices)
            and all(_CLASS_CODE.match(c) for c in codes)
            and all(p.startswith("₹") for p in prices)
        ):
            for c, p in zip(codes, prices):
                try:
                    amount = parse_amount(p)
                except ValueError:
                    continue  # e.g. "₹ -": class not sold on this segment
                fares.append({"class": c, "label": class_label(c), "amount": amount})
            break
    return distance, fares


def parse_train_json(raw: dict) -> dict:
    """Convert one row's `data-train` JSON into our API's train shape."""
    days = raw.get("dy", "")
    return {
        "number": raw["num"],
        "name": raw["name"],
        "departs": raw.get("st", ""),
        "arrives": raw.get("dt", ""),
        "duration": raw.get("tt", "").rstrip("H"),
        "runsOn": [DAYS[i] for i, flag in enumerate(days[:7]) if flag == "1"],
        "type": raw.get("typ", ""),
        "fromCode": raw.get("s", ""),
        "toCode": raw.get("d", ""),
    }


def train_slug(station: Station) -> str:
    """Station("BNJ", "BANGAON JN") -> "Bangaon-Jn-BNJ" (etrain only really needs the code)."""
    words = re.sub(r"[^A-Za-z0-9 ]", " ", station.name).split()
    return "-".join([w.capitalize() for w in words] + [station.code])


def trains_url(src: Station, dst: Station) -> str:
    return f"{BASE_URL}/trains/{train_slug(src)}-to-{train_slug(dst)}"


def parse_via(stops: list[dict], from_code: str, to_code: str) -> list[dict]:
    """Stops strictly between from and to, in travel order.

    `stops` is the train's full stop list as read from the fare calculator's
    "From" dropdown: [{"code": "BNJ", "name": "BANGAON JN"}, ...].
    """
    codes = [s["code"] for s in stops]
    if from_code not in codes or to_code not in codes:
        return []
    i, j = codes.index(from_code), codes.index(to_code)
    if i >= j:
        return []
    return [{"code": s["code"], "name": s["name"]} for s in stops[i + 1 : j]]
