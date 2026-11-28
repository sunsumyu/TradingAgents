"""Unit tests for tradingagents.data_cache (DataCache + make_cache_key)."""

from __future__ import annotations

import json
import os
import tempfile
import time

import pytest

import tradingagents.data_cache as data_cache_module
from tradingagents.data_cache import DataCache, make_cache_key


# ── make_cache_key ────────────────────────────────────────────────────────────

class TestMakeCacheKey:
    def test_deterministic(self):
        k1 = make_cache_key("ohlcv", ticker="600519", start="2026-01-01", end="2026-08-28")
        k2 = make_cache_key("ohlcv", ticker="600519", start="2026-01-01", end="2026-08-28")
        assert k1 == k2

    def test_different_params_different_keys(self):
        k1 = make_cache_key("ohlcv", ticker="600519", start="2026-01-01")
        k2 = make_cache_key("ohlcv", ticker="600519", start="2026-02-01")
        assert k1 != k2

    def test_different_types_different_keys(self):
        k1 = make_cache_key("ohlcv", ticker="600519")
        k2 = make_cache_key("indicator", ticker="600519")
        assert k1 != k2

    def test_key_format(self):
        key = make_cache_key("ohlcv", ticker="600519")
        assert key.startswith("ohlcv:")
        # Hash portion is 32 hex chars
        hash_part = key.split(":", 1)[1]
        assert len(hash_part) == 32
        assert all(c in "0123456789abcdef" for c in hash_part)

    def test_unicode_params(self):
        k1 = make_cache_key("feature", name="筹码分布")
        k2 = make_cache_key("feature", name="筹码分布")
        assert k1 == k2


# ── DataCache ─────────────────────────────────────────────────────────────────

@pytest.fixture
def tmp_cache(tmp_path, monkeypatch):
    """Provide a DataCache backed by a temp directory.

    Forces the SQLite fallback so tests stay isolated from the live
    PostgreSQL cache (rows from previous runs would otherwise leak into
    has()/clear()/stats() assertions).
    """
    monkeypatch.setattr(data_cache_module, "_pg_available", False)
    cache = DataCache(tmp_path, "TEST")
    yield cache
    cache.close()


class TestDataCacheBasic:
    def test_set_and_get(self, tmp_cache):
        tmp_cache.set("key1", {"price": 100.5}, "ohlcv")
        result = tmp_cache.get("key1")
        assert result == {"price": 100.5}

    def test_get_miss(self, tmp_cache):
        assert tmp_cache.get("nonexistent") is None

    def test_overwrite(self, tmp_cache):
        tmp_cache.set("key1", {"v": 1}, "test")
        tmp_cache.set("key1", {"v": 2}, "test")
        assert tmp_cache.get("key1") == {"v": 2}

    def test_has(self, tmp_cache):
        assert tmp_cache.has("key1") is False
        tmp_cache.set("key1", {"v": 1}, "test")
        assert tmp_cache.has("key1") is True

    def test_clear_all(self, tmp_cache):
        tmp_cache.set("a", {"v": 1}, "t1")
        tmp_cache.set("b", {"v": 2}, "t2")
        cleared = tmp_cache.clear()
        assert cleared == 2
        assert tmp_cache.get("a") is None
        assert tmp_cache.get("b") is None

    def test_clear_by_type(self, tmp_cache):
        tmp_cache.set("a", {"v": 1}, "ohlcv")
        tmp_cache.set("b", {"v": 2}, "indicator")
        tmp_cache.set("c", {"v": 3}, "ohlcv")
        cleared = tmp_cache.clear("ohlcv")
        assert cleared == 2
        assert tmp_cache.get("a") is None
        assert tmp_cache.get("c") is None
        assert tmp_cache.get("b") == {"v": 2}


class TestDataCacheTTL:
    def test_expired_entry_returns_none(self, tmp_cache):
        tmp_cache.set("key1", {"v": 1}, "test")
        # Manually backdate the entry
        tmp_cache._sqlite.execute(
            "UPDATE data_cache SET created_at = ? WHERE cache_key = ?",
            (time.time() - 7200, "key1"),  # 2 hours ago
        )
        tmp_cache._sqlite.commit()

        # With 1-hour TTL, should be expired
        result = tmp_cache.get("key1", ttl_seconds=3600)
        assert result is None

    def test_valid_entry_within_ttl(self, tmp_cache):
        tmp_cache.set("key1", {"v": 1}, "test")
        # Entry is brand new; 1-hour TTL should be fine
        result = tmp_cache.get("key1", ttl_seconds=3600)
        assert result == {"v": 1}

    def test_lazy_deletion(self, tmp_cache):
        tmp_cache.set("key1", {"v": 1}, "test")
        # Backdate
        tmp_cache._sqlite.execute(
            "UPDATE data_cache SET created_at = ? WHERE cache_key = ?",
            (time.time() - 7200, "key1"),
        )
        tmp_cache._sqlite.commit()

        tmp_cache.get("key1", ttl_seconds=3600)  # should trigger lazy delete
        # Verify it's actually deleted from the DB
        row = tmp_cache._sqlite.execute(
            "SELECT COUNT(*) FROM data_cache WHERE cache_key = ?", ("key1",)
        ).fetchone()
        assert row[0] == 0


class TestDataCachePrune:
    def test_prune_expired(self, tmp_cache):
        tmp_cache.set("old", {"v": 1}, "test")
        tmp_cache.set("new", {"v": 2}, "test")
        # Backdate "old" entry beyond 24h
        cutoff = time.time() - 86401
        tmp_cache._sqlite.execute(
            "UPDATE data_cache SET created_at = ? WHERE cache_key = ?",
            (cutoff, "old"),
        )
        tmp_cache._sqlite.commit()

        pruned = tmp_cache.prune_expired()
        assert pruned == 1
        assert tmp_cache.get("old") is None
        assert tmp_cache.get("new") == {"v": 2}


class TestDataCacheStats:
    def test_stats_empty(self, tmp_cache):
        s = tmp_cache.stats()
        assert s["total_entries"] == 0
        assert s["hits"] == 0
        assert s["misses"] == 0

    def test_stats_after_operations(self, tmp_cache):
        tmp_cache.set("a", {"v": 1}, "ohlcv")
        tmp_cache.set("b", {"v": 2}, "indicator")
        tmp_cache.get("a")  # hit
        tmp_cache.get("nonexistent")  # miss

        s = tmp_cache.stats()
        assert s["total_entries"] == 2
        assert s["hits"] == 1
        assert s["misses"] == 1
        assert s["by_type"]["ohlcv"] == 1
        assert s["by_type"]["indicator"] == 1


class TestDataCacheContextManager:
    def test_context_manager(self, tmp_path):
        with DataCache(tmp_path, "CTX") as cache:
            cache.set("k", {"v": 1}, "test")
            assert cache.get("k") == {"v": 1}
        # Connection should be closed after exiting context


class TestDataCachePersistence:
    def test_data_persists_across_instances(self, tmp_path):
        cache1 = DataCache(tmp_path, "PERSIST")
        cache1.set("key1", {"value": 42}, "test")
        cache1.close()

        cache2 = DataCache(tmp_path, "PERSIST")
        result = cache2.get("key1")
        assert result == {"value": 42}
        cache2.close()


# ── Phase 17.46: fetch in-flight 去重 ────────────────────────────────────────


class TestFetchInFlightDedup:
    """并发 miss 同一 key → source_fn 只跑一次（平台级防惊群）。"""

    def test_concurrent_miss_calls_source_once(self, tmp_path):
        import threading
        import time
        import uuid

        from tradingagents.cache.manager import CacheManager

        mgr = CacheManager(str(tmp_path), "001232")
        calls = {"n": 0}
        lock = threading.Lock()

        def slow_source():
            with lock:
                calls["n"] += 1
            time.sleep(0.3)  # 模拟慢拉取，给第二个线程入场窗口
            return "payload"

        results = []
        # 唯一 date 避开共享 PG 池中同 key 的历史数据（PG 池全局共享，
        # tmp_path 只隔离 SQLite 侧）——uuid 在 worker 外生成一次共享。
        shared_date = f"2026-01-01T{uuid.uuid4().hex[:8]}"

        def worker():
            with mgr.fetch("hot_stocks", shared_date, source_fn=slow_source) as (data, hit):
                results.append((data, hit))

        threads = [threading.Thread(target=worker) for _ in range(3)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=15)

        assert calls["n"] == 1  # 三个并发 miss 只跑一次 source_fn
        assert len(results) == 3
        # 首个请求 miss（hit=False），等待者二次查缓存命中（hit=True）
        assert sum(1 for _, hit in results if hit) >= 1
        assert all(data == "payload" for data, _ in results)

    def test_different_keys_dont_collapse(self, tmp_path):
        """不同 params/date 的 miss 互不合并（各自拉取）。"""
        import threading

        from tradingagents.cache.manager import CacheManager

        mgr = CacheManager(str(tmp_path), "001232")
        calls = {"n": 0}
        lock = threading.Lock()

        def source():
            with lock:
                calls["n"] += 1
            return "x"

        def worker(date):
            with mgr.fetch("hot_stocks", date, source_fn=source) as (data, hit):
                pass

        import uuid
        threads = [threading.Thread(target=worker, args=(f"2026-02-0{i}T{uuid.uuid4().hex[:8]}",)) for i in range(1, 4)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=10)

        assert calls["n"] == 3  # 不同 key 各拉一次
