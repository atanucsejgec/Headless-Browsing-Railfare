import json
import re

from app.parsing import class_label, parse_amount, parse_fare_table, parse_train_json, parse_via, train_slug, trains_url
from app.stations import Station


def _rows(fixture_text, name):
    return json.loads(fixture_text(name))["rows"]


def test_local_train_fare(fixture_text):
    distance, fares = parse_fare_table(_rows(fixture_text, "fare_bnj_sdah_33812.json"))
    assert distance == 79
    assert fares == [{"class": "GN", "label": "General", "amount": 20}]


def test_long_distance_fare_multiple_classes(fixture_text):
    distance, fares = parse_fare_table(_rows(fixture_text, "fare_hwh_ndls.json"))
    assert distance == 1541
    assert [f["class"] for f in fares] == ["3A", "SL", "GN"]
    assert [f["amount"] for f in fares] == [1690, 635, 370]
    assert fares[0]["label"] == "AC 3 Tier"


def test_amount_with_comma():
    assert parse_amount("₹ 1,690") == 1690


def test_unknown_class_label_passes_through():
    assert class_label("XY") == "XY"


def test_fare_table_without_prices_returns_empty():
    assert parse_fare_table([["Distance: 10 Kms."]]) == (10, [])


def test_parse_train_json_from_fixture_row(fixture_text):
    html = fixture_text("trains_bnj_sdah.html")
    raw = re.search(r'data-train="([^"]+)"', html).group(1).replace("&quot;", '"')
    train = parse_train_json(json.loads(raw))
    assert train == {
        "number": "33812", "name": "BNJ SDAH LOCAL", "departs": "02:58", "arrives": "05:05",
        "duration": "02:07", "runsOn": ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"],
        "type": "pass", "fromCode": "BNJ", "toCode": "SDAH",
    }


def test_running_days_partial():
    train = parse_train_json({"num": "1", "name": "X", "s": "A", "st": "", "d": "B", "dt": "", "tt": "", "dy": "0111110", "typ": "exp"})
    assert train["runsOn"] == ["Mon", "Tue", "Wed", "Thu", "Fri"]


def test_slug_and_url():
    assert train_slug(Station("BNJ", "BANGAON JN")) == "Bangaon-Jn-BNJ"
    assert trains_url(Station("BNJ", "BANGAON JN"), Station("SDAH", "SEALDAH")) == \
        "https://etrain.info/trains/Bangaon-Jn-BNJ-to-Sealdah-SDAH"


def test_slug_strips_punctuation():
    assert train_slug(Station("SNHT", "SANHATI H.")) == "Sanhati-H-SNHT"


def test_via_lists_stops_between_from_and_to(fixture_text):
    stops = json.loads(fixture_text("stops_bnj_sdah_33812.json"))
    via = parse_via(stops, "BNJ", "SDAH")
    assert len(via) == 21
    assert via[0] == {"code": "CDP", "name": "CHANDPARA"}
    assert via[-1]["code"] not in ("BNJ", "SDAH")


def test_via_for_part_of_the_route(fixture_text):
    stops = json.loads(fixture_text("stops_bnj_sdah_33812.json"))
    assert parse_via(stops, "BNJ", "TKNR") == [{"code": "CDP", "name": "CHANDPARA"}]


def test_via_unknown_station_is_empty(fixture_text):
    stops = json.loads(fixture_text("stops_bnj_sdah_33812.json"))
    assert parse_via(stops, "BNJ", "ZZZ") == []


def test_class_without_price_is_skipped_not_crashing():
    rows = [["1A", "2A", "3A"], ["₹ 4,690", "₹ -", "₹ 1,690"]]
    _, fares = parse_fare_table(rows)
    assert [f["class"] for f in fares] == ["1A", "3A"]
