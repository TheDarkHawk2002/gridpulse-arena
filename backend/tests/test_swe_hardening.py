"""Unit tests for SWE/AppSec/SRE hardening: LRU cache, telemetry/request-id headers, and 413 DoS guard."""

from app.cache import BoundedLRUCache


def test_bounded_lru_cache_evicts_oldest_entries():
    cache: BoundedLRUCache[str, int] = BoundedLRUCache(maxsize=2)
    cache.set_item("a", 1)
    cache.set_item("b", 2)
    assert cache.get_item("a") == 1
    cache.set_item("c", 3)
    assert cache.get_item("b") is None
    assert cache.get_item("a") == 1
    assert cache.get_item("c") == 3


def test_health_exposes_process_time_and_request_id_headers(client):
    resp = client.get("/api/health", headers={"X-Request-ID": "trace-abc-123"})
    assert resp.status_code == 200
    assert "x-process-time-ms" in resp.headers
    assert float(resp.headers["x-process-time-ms"]) >= 0.0
    assert resp.headers.get("x-request-id") == "trace-abc-123"


def test_csv_upload_rejects_payload_over_2mb_with_413(client):
    oversized = b"a,b\n" + (b"1,2\n" * 600_000)  # > 2.4 MB
    resp = client.post("/api/csv/analyze", files={"file": ("huge.csv", oversized, "text/csv")})
    assert resp.status_code == 413
