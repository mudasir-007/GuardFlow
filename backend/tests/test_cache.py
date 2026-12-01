from cache import ResponseCache


class Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


def test_key_normalisation():
    k = ResponseCache.make_key
    assert k("What is Python?") == k("  what   IS python? ")
    assert k("a") != k("b")


def test_get_set_and_stats():
    c = ResponseCache()
    assert c.get("q") is None
    c.set("Q", {"r": 1})
    assert c.get("  q ") == {"r": 1}
    s = c.stats()
    assert (s["hits"], s["misses"], s["size"]) == (1, 1, 1)


def test_save_alias():
    c = ResponseCache()
    c.save("q", "v")
    assert c.get("q") == "v"


def test_ttl_expiry():
    clock = Clock()
    c = ResponseCache(ttl_seconds=10, time_func=clock)
    c.set("q", "v")
    clock.t = 9.9
    assert c.get("q") == "v"
    clock.t = 10.1
    assert c.get("q") is None and len(c) == 0


def test_lru_eviction():
    c = ResponseCache(max_size=2)
    c.set("a", 1)
    c.set("b", 2)
    c.get("a")  # a is now most recent
    c.set("c", 3)  # evicts b
    assert c.get("b") is None and c.get("a") == 1 and c.get("c") == 3
