from app.cache import TTLCache


def test_returns_value_before_expiry():
    now = [100.0]
    c = TTLCache(10, clock=lambda: now[0])
    c.set("k", 1)
    now[0] = 109.0
    assert c.get("k") == 1


def test_expires_after_ttl():
    now = [100.0]
    c = TTLCache(10, clock=lambda: now[0])
    c.set("k", 1)
    now[0] = 111.0
    assert c.get("k") is None
