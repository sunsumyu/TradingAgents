"""Idempotency + concurrency control for POST /api/analyze."""

from __future__ import annotations

import threading
import time

import pytest
from fastapi.testclient import TestClient

import tradingagents_api.runner as runner
from tradingagents_api.runner import task_state
from tradingagents_api.schemas import AnalyzeRequest


@pytest.fixture(autouse=True)
def _isolate(monkeypatch):
    """Fresh task registry; replace the LLM pipeline with a controllable stub."""
    monkeypatch.setattr(task_state, "_tasks", {})
    monkeypatch.setattr(task_state, "_idem_index", {})

    release = threading.Event()
    state = {"running": 0, "peak": 0}
    lock = threading.Lock()

    def fake_run(task_id, request):
        task = task_state.get_task(task_id)
        task.status = "running"
        with lock:
            state["running"] += 1
            state["peak"] = max(state["peak"], state["running"])
        release.wait(5)
        with lock:
            state["running"] -= 1
        task.status = "completed"

    monkeypatch.setattr(runner, "_run_analysis", fake_run)
    yield release, state
    release.set()


def _req(ticker="AAPL", **kw) -> AnalyzeRequest:
    return AnalyzeRequest(ticker=ticker, date="2026-10-30", **kw)


def _wait_status(task_id, status, timeout=3.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if task_state.get_task(task_id).status == status:
            return
        time.sleep(0.01)
    raise AssertionError(f"task {task_id} never reached {status}")


def test_identical_active_request_is_deduplicated():
    tid1, created1 = runner.submit_analysis(_req())
    tid2, created2 = runner.submit_analysis(_req(ticker=" aapl ", analysts=["news", "market", "social", "fundamentals"]))
    assert created1 is True
    assert created2 is False
    assert tid1 == tid2


def test_different_request_creates_new_task():
    tid1, _ = runner.submit_analysis(_req("AAPL"))
    tid2, created = runner.submit_analysis(_req("MSFT"))
    assert created is True and tid1 != tid2


def test_finished_request_can_be_rerun_without_key(_isolate):
    release, _ = _isolate
    tid1, _ = runner.submit_analysis(_req())
    release.set()
    _wait_status(tid1, "completed")
    tid2, created = runner.submit_analysis(_req())
    assert created is True and tid2 != tid1


def test_explicit_key_returns_same_task_even_after_completion(_isolate):
    release, _ = _isolate
    tid1, _ = runner.submit_analysis(_req(), "k-1")
    release.set()
    _wait_status(tid1, "completed")
    tid2, created = runner.submit_analysis(_req(), "k-1")
    assert created is False and tid2 == tid1


def test_explicit_key_with_different_body_conflicts():
    runner.submit_analysis(_req("AAPL"), "k-2")
    with pytest.raises(runner.IdempotencyConflictError):
        runner.submit_analysis(_req("MSFT"), "k-2")


def test_concurrent_identical_submissions_create_one_task():
    results: list[str] = []
    barrier = threading.Barrier(20)

    def submit():
        barrier.wait()
        results.append(runner.submit_analysis(_req())[0])

    threads = [threading.Thread(target=submit) for _ in range(20)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert len(set(results)) == 1
    assert len(task_state._tasks) == 1


def test_running_tasks_capped_by_semaphore(monkeypatch, _isolate):
    release, state = _isolate
    monkeypatch.setattr(runner, "_run_slots", threading.BoundedSemaphore(2))
    ids = [runner.submit_analysis(_req(f"T{i}"))[0] for i in range(5)]
    time.sleep(0.3)
    assert state["peak"] == 2
    statuses = sorted(task_state.get_task(i).status for i in ids)
    assert statuses == ["pending", "pending", "pending", "running", "running"]
    release.set()
    for i in ids:
        _wait_status(i, "completed")
    assert state["peak"] == 2


def test_queue_full_raises(monkeypatch):
    monkeypatch.setattr(runner, "MAX_CONCURRENT", 1)
    monkeypatch.setattr(runner, "MAX_QUEUED", 1)
    runner.submit_analysis(_req("A"))
    runner.submit_analysis(_req("B"))
    with pytest.raises(runner.TooManyTasksError):
        runner.submit_analysis(_req("C"))
    # a duplicate of an active task is still answered, not rejected
    assert runner.submit_analysis(_req("A"))[1] is False


# ---------------------------------------------------------------------------
# TTL eviction + stuck-task safety net
# ---------------------------------------------------------------------------


def test_finished_tasks_evicted_after_ttl(monkeypatch):
    monkeypatch.setattr(task_state, "TASK_TTL_SECONDS", 60)
    tid, _ = runner.submit_analysis(_req("OLD"), "k-old")
    task = task_state.get_task(tid)
    task.set_error("boom")
    task.finished_at -= 61  # pretend it finished 61s ago

    running_tid, _ = runner.submit_analysis(_req("LIVE"))  # triggers eviction

    assert task_state.get_task(tid) is None
    assert "key:k-old" not in task_state._idem_index
    assert task_state.get_task(running_tid) is not None  # active task untouched
    # key expired → reusable for a brand-new task
    new_tid, created = runner.submit_analysis(_req("OTHER"), "k-old")
    assert created is True and new_tid != tid


def test_recent_finished_task_not_evicted(monkeypatch):
    monkeypatch.setattr(task_state, "TASK_TTL_SECONDS", 60)
    tid, _ = runner.submit_analysis(_req("A"))
    task_state.get_task(tid).set_error("boom")
    assert task_state.evict_expired_tasks() == 0
    assert task_state.get_task(tid) is not None


@pytest.mark.parametrize("behaviour", ["raise", "return"])
def test_crashed_or_silent_run_is_marked_error(monkeypatch, behaviour):
    def bad_run(task_id, request):
        task_state.get_task(task_id).status = "running"
        if behaviour == "raise":
            raise RuntimeError("kaboom")
        # "return": exits without set_completed / set_error

    monkeypatch.setattr(runner, "_run_analysis", bad_run)
    tid, _ = runner.submit_analysis(_req())
    _wait_status(tid, "error")
    task = task_state.get_task(tid)
    assert task.finished_at is not None
    # no longer blocks an identical request
    assert runner.submit_analysis(_req())[1] is True


# ---------------------------------------------------------------------------
# HTTP layer
# ---------------------------------------------------------------------------


@pytest.fixture
def client():
    from tradingagents_api.server import app

    return TestClient(app)


BODY = {"ticker": "AAPL", "date": "2026-10-30"}


def test_http_duplicate_returns_existing(client):
    r1 = client.post("/api/analyze", json=BODY)
    r2 = client.post("/api/analyze", json=BODY)
    assert r1.status_code == r2.status_code == 200
    assert r1.json()["status"] == "started"
    assert r2.json() == {"task_id": r1.json()["task_id"], "status": "existing"}


def test_http_idempotency_key_conflict(client):
    h = {"Idempotency-Key": "abc"}
    assert client.post("/api/analyze", json=BODY, headers=h).status_code == 200
    r = client.post("/api/analyze", json={**BODY, "ticker": "MSFT"}, headers=h)
    assert r.status_code == 422


def test_http_429_when_full(client, monkeypatch):
    monkeypatch.setattr(runner, "MAX_CONCURRENT", 1)
    monkeypatch.setattr(runner, "MAX_QUEUED", 0)
    assert client.post("/api/analyze", json=BODY).status_code == 200
    r = client.post("/api/analyze", json={**BODY, "ticker": "MSFT"})
    assert r.status_code == 429
    assert r.headers.get("Retry-After") == "30"
