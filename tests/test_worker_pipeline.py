"""End-to-end tests for the async Worker & Broker dispatch pipeline.

Verifies that when asynchronous worker mode is activated (TA_ASYNC_WORKER=1):
1. submit_analysis publishes tasks to the message broker instead of running in-process.
2. The standalone worker pulls jobs, executes them, and ACKs/NACKs properly.
"""

from __future__ import annotations

from unittest.mock import patch

import pytest

import tradingagents_api.runner as runner
from tradingagents_api.runner.broker import MemoryQueueBroker, set_broker
from tradingagents_api.runner.task_state import TaskState, get_task, register_task
from tradingagents_api.runner.worker import execute_job
from tradingagents_api.schemas import AnalyzeRequest


def _req(ticker="AAPL") -> AnalyzeRequest:
    return AnalyzeRequest(ticker=ticker, date="2026-10-31")


@pytest.fixture(autouse=True)
def _clean_broker():
    mem_broker = MemoryQueueBroker()
    set_broker(mem_broker)
    yield mem_broker
    mem_broker.close()
    set_broker(None)


def test_submit_analysis_publishes_to_broker(monkeypatch, _clean_broker):
    monkeypatch.setenv("TA_ASYNC_WORKER", "1")

    task_id, created = runner.submit_analysis(_req("NVDA"))
    assert created is True

    # Job should be waiting in MemoryQueueBroker
    q = _clean_broker._get_queue("job.NVDA")
    assert not q.empty()

    prio, raw_data = q.get_nowait()
    assert prio == -5  # default priority 5 inverted
    import json
    data = json.loads(raw_data)
    assert data["task_id"] == task_id
    assert data["request"]["ticker"] == "NVDA"


def test_execute_job_success():
    req = _req("GOOG")
    task_id = "test-job-123"
    task = TaskState(task_id, "GOOG", req)
    register_task(task)

    payload = {
        "task_id": task_id,
        "request": req.model_dump(mode="json"),
    }

    with patch("tradingagents_api.runner.worker._run_analysis") as mock_run:
        ack = execute_job(payload)
        assert ack is True
        mock_run.assert_called_once()
        call_args = mock_run.call_args[0]
        assert call_args[0] == task_id


def test_execute_job_malformed_payload():
    # Missing request field
    payload = {"task_id": "bad-id"}
    ack = execute_job(payload)
    # Must NACK so poison pill goes to DLQ
    assert ack is False


def test_execute_job_crashed_worker():
    req = _req("AMZN")
    task_id = "test-crash-456"
    task = TaskState(task_id, "AMZN", req)
    register_task(task)

    payload = {
        "task_id": task_id,
        "request": req.model_dump(mode="json"),
    }

    with patch("tradingagents_api.runner.worker._run_analysis", side_effect=RuntimeError("GPU OOM")):
        ack = execute_job(payload)
        # Crash should return False (NACK to DLQ) and mark task as error
        assert ack is False
        assert task.status == "error"
        assert "Worker 异常退出" in task.error
