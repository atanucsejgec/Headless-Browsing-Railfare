from app.stations import Station, parse_station_js, search


def test_parse_station_js_contains_known_stations(fixture_text):
    stations = parse_station_js(fixture_text("station_code.js"))
    assert Station("BNJ", "BANGAON JN") in stations
    assert Station("SDAH", "SEALDAH") in stations
    assert len(stations) > 5000


def test_search_by_code_lowercase(fixture_text):
    stations = parse_station_js(fixture_text("station_code.js"))
    assert search(stations, "bnj")[0].code == "BNJ"


def test_search_trims_spaces_and_matches_name(fixture_text):
    stations = parse_station_js(fixture_text("station_code.js"))
    assert "SDAH" in [s.code for s in search(stations, " sealdah ")]


def test_code_prefix_ranks_first(fixture_text):
    stations = parse_station_js(fixture_text("station_code.js"))
    assert search(stations, "SDA")[0].code == "SDAH"


def test_search_limits_results(fixture_text):
    stations = parse_station_js(fixture_text("station_code.js"))
    assert len(search(stations, "an")) <= 10


def test_name_contains_matches(fixture_text):
    stations = parse_station_js(fixture_text("station_code.js"))
    assert "BNJ" in [s.code for s in search(stations, "bangaon", limit=50)]
