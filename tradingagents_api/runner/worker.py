"""Standalone background analysis worker process.

Consumes tasks from the message broker (RabbitMQ / Memory queue) and executes
the LangGraph analysis pipeline, reporting status and ACKing/NACKing jobs.

Usage:
    python -m tradingagents_api.runner.worker
"""

from __future__ import annotations

import logging
import os
import signal
import sys
import time

from ..schemas import AnalyzeRequest
from .broker import DEFAULT_QUEUE, get_broker
from .graph_runner import _run_analysis
from .task_state import get_task

logger = logging.getLogger("tradingagents.worker")


def execute_job(payload: dict) -> bool:
    """Execute a single analysis job pulled from the queue.

    Returns True to ACK the job, False to NACK and route to DLQ.
    """
    task_id = payload.get("task_id")
    raw_req = payload.get("request")

    if not task_id or not raw_req:
        logger.error("Malformed job payload received: %s", payload)
        return False

    logger.info("Worker picked up job %s (ticker: %s)", task_id[:8], raw_req.get("ticker"))

    try:
        request = AnalyzeRequest(**raw_req)
    except Exception as exc:
        logger.error("Failed to deserialize AnalyzeRequest for task %s: %s", task_id[:8], exc)
        task = get_task(task_id)
        if task:
            task.set_error(f"请求参数反序列化失败: {exc}")
        return False  # Bad request payload -> DLQ

    task = get_task(task_id)
    if task is None:
        logger.warning("Task %s not found in registry (may have expired)", task_id[:8])

    try:
        _run_analysis(task_id, request)
        # Check task completion status
        task = get_task(task_id)
        if task and task.status == "error":
            logger.warning("Job %s completed with task-level error: %s", task_id[:8], task.error)
            # Domain-level analysis error (e.g. invalid ticker) is still considered processed
            return True
        logger.info("Job %s finished successfully", task_id[:8])
        return True
    except Exception as exc:
        logger.error("Job %s crashed with unhandled exception: %s", task_id[:8], exc, exc_info=True)
        task = get_task(task_id)
        if task:
            task.set_error(f"Worker 异常退出: {exc}")
        return False  # Transport / Worker crash -> NACK to DLQ


def run_worker(queue_name: str = DEFAULT_QUEUE, prefetch_count: int | None = None) -> None:
    """Start blocking worker consumer loop."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    prefetch = prefetch_count or max(1, int(os.getenv("TA_WORKER_CONCURRENCY", "2")))
    broker = get_broker()

    logger.info("Starting TradingAgents Worker on queue '%s' (concurrency=%d)...", queue_name, prefetch)

    def _sig_handler(sig, frame):
        logger.info("Shutdown signal received (%s), closing worker broker...", sig)
        broker.close()
        sys.exit(0)

    signal.signal(signal.SIGINT, _sig_handler)
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, _sig_handler)

    try:
        broker.consume(queue_name, callback=execute_job, prefetch_count=prefetch)
    except KeyboardInterrupt:
        logger.info("Worker interrupted by user.")
    finally:
        broker.close()


if __name__ == "__main__":
    run_worker()
