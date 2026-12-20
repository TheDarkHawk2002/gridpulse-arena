"""Unit tests for BoundedLRUCache eviction and API latency telemetry header."""

from app.cache import BoundedLRUCache


def test_bounded_lru_cache_evicts_oldest_entries():
    cache: BoundedLRUCache[str, int] = BoundedLRUCache(maxsize=2)
    cache.set_item("a", 1)
    cache.set_item("b", 2)
    # Touch 'a' so 'b' becomes least-recently-used
    assert cache.get_item("a") == 1
    cache.set_item("c", 3)
    assert cache.get_item("b") is None
    assert cache.get_item("a") == 1
    assert cache.get_item("c") == 3


def test_health_exposes_process_time_header(client):
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert "x-process-time-ms" in resp.headers
    assert float(resp.headers["x-process-time-ms"]) >= 0.0
