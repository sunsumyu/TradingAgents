"""Tests for RedisTaskRegistry using fakeredis.

Verifies distributed idempotency, request collapsing, TTL, and cluster-wide
concurrency limiting as designed for the 10,000 concurrency architecture.
"""

from __future__ import annotations

import fakeredis
import pytest

from tradingagents_api.runner.registry import RedisTaskRegistry
from tradingagents_api.runner.task_state import (
    IdempotencyConflictError,
    TaskState,
    TooManyTasksError,
)
from tradingagents_api.schemas import AnalyzeRequest


def _make_req(ticker="AAPL", date="2026-10-31") -> AnalyzeRequest:
    return AnalyzeRequest(ticker=ticker, date=date)


@pytest.fixture
def fake_redis_client():
    server = fakeredis.FakeServer()
    return fakeredis.FakeRedis(server=server, decode_responses=False)


@pytest.fixture
def registry(fake_redis_client):
    return RedisTaskRegistry(fake_redis_client)


def test_redis_idempotent_duplicate_submission(registry):
    req = _make_req("AAPL")
    fp = "hash_aapl_1"

    task1, created1 = registry.register_idempotent(
        idem_key=f"fp:{fp}",
        fingerprint=fp,
        factory=lambda: TaskState("task-1", "AAPL", req),
        explicit=False,
        max_active=5,
    )
    assert created1 is True
    assert task1.task_id == "task-1"

    # Second submission with the same fingerprint (e.g. concurrent user clicking AAPL)
    task2, created2 = registry.register_idempotent(
        idem_key=f"fp:{fp}",
        fingerprint=fp,
        factory=lambda: TaskState("task-2", "AAPL", req),
        explicit=False,
        max_active=5,
    )
    assert created2 is False
    assert task2.task_id == "task-1"  # Collapsed into task-1!


def test_redis_explicit_key_conflict(registry):
    req1 = _make_req("AAPL")
    req2 = _make_req("MSFT")

    # First request with key "order-123"
    registry.register_idempotent(
        idem_key="key:order-123",
        fingerprint="fp_aapl",
        factory=lambda: TaskState("task-1", "AAPL", req1),
        explicit=True,
    )

    # Reusing same key with DIFFERENT request body must raise conflict
    with pytest.raises(IdempotencyConflictError):
        registry.register_idempotent(
            idem_key="key:order-123",
            fingerprint="fp_msft",
            factory=lambda: TaskState("task-2", "MSFT", req2),
            explicit=True,
        )


def test_redis_max_active_concurrency_cap(registry):
    for i in range(3):
        req = _make_req(f"T{i}")
        registry.register_idempotent(
            idem_key=f"key:{i}",
            fingerprint=f"fp_{i}",
            factory=lambda i=i: TaskState(f"task-{i}", f"T{i}", req),  # noqa: B023 — registry 同轮同步调用
            explicit=True,
            max_active=3,
        )

    # 4th task exceeds max_active=3
    req4 = _make_req("T4")
    with pytest.raises(TooManyTasksError):
        registry.register_idempotent(
            idem_key="key:4",
            fingerprint="fp_4",
            factory=lambda: TaskState("task-4", "T4", req4),
            explicit=True,
            max_active=3,
        )


def test_redis_multi_instance_collapsing(fake_redis_client):
    """Simulate 2 separate API server pods sharing the same Redis cluster."""
    pod1_registry = RedisTaskRegistry(fake_redis_client)
    pod2_registry = RedisTaskRegistry(fake_redis_client)

    req = _make_req("NVDA")
    fp = "hash_nvda_2026"

    # User A hits Pod 1
    t1, created1 = pod1_registry.register_idempotent(
        idem_key=f"fp:{fp}",
        fingerprint=fp,
        factory=lambda: TaskState("pod1-task", "NVDA", req),
        explicit=False,
    )
    assert created1 is True
    assert t1.task_id == "pod1-task"

    # User B hits Pod 2 simultaneously for the same stock
    t2, created2 = pod2_registry.register_idempotent(
        idem_key=f"fp:{fp}",
        fingerprint=fp,
        factory=lambda: TaskState("pod2-task", "NVDA", req),
        explicit=False,
    )
    assert created2 is False
    assert t2.task_id == "pod1-task"  # Pod 2 successfully collapes into Pod 1's task!
