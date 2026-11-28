"""Analysis runner package.

Manages background analysis tasks, tracks progress, and stores results.
The public API is ``start_analysis`` and ``get_task``.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import threading
import time
import uuid

from ..schemas import AnalyzeRequest
from .config_builder import (
    build_config,
    compute_analysis_timeout_minutes,
)
from .graph_runner import _run_analysis
from .progress import PIPELINE_PHASES
from .task_state import (
    ACTIVE_STATUSES,
    IdempotencyConflictError,
    TaskState,
    TooManyTasksError,
    get_progress_events,
    get_task,
    register_task,
    register_task_idempotent,
)

__all__ = [
    "start_analysis",
    "submit_analysis",
    "get_task",
    "get_progress_events",
    "compute_analysis_timeout_minutes",
    "TooManyTasksError",
    "IdempotencyConflictError",
    # Re-export for tests that import _build_config directly
    "build_config",
    # Symbols used by server.py
    "PIPELINE_PHASES",
]

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Concurrency control
# ---------------------------------------------------------------------------
# At most MAX_CONCURRENT analyses run the LLM graph at the same time; extra
# tasks wait (status stays "pending") for a slot.  Once MAX_CONCURRENT +
# MAX_QUEUED tasks are active, new submissions are rejected (HTTP 429).
MAX_CONCURRENT = max(1, int(os.getenv("TA_MAX_CONCURRENT_ANALYSES", "2")))
MAX_QUEUED = max(0, int(os.getenv("TA_MAX_QUEUED_ANALYSES", "10")))
_run_slots = threading.BoundedSemaphore(MAX_CONCURRENT)


def _run_with_slot(task_id: str, request: AnalyzeRequest) -> None:
    """Wait for a free run slot, then execute the analysis.

    Safety net: if the pipeline exits without reaching a terminal state
    (unexpected exception / early return), mark the task as failed so it
    doesn't stay "running" forever — that would block identical requests
    and permanently occupy a queue slot.
    """
    try:
        with _run_slots:
            _run_analysis(task_id, request)
    except Exception as exc:  # thread boundary: log, then let finally mark it failed
        logger.error("Task %s crashed: %s", task_id[:8], exc, exc_info=True)
    finally:
        task = get_task(task_id)
        if task is not None and task.status in ACTIVE_STATUSES:
            task.set_error("分析异常终止（任务未正常结束）")


def request_fingerprint(request: AnalyzeRequest) -> str:
    """Stable hash of the request body, used as the implicit idempotency key."""
    data = request.model_dump(mode="json")
    data["ticker"] = (data.get("ticker") or "").strip().upper()
    data["analysts"] = sorted(data.get("analysts") or [])
    raw = json.dumps(data, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def start_analysis(request: AnalyzeRequest) -> str:
    """Start a background analysis task. Returns the task_id immediately."""
    task_id, _created = submit_analysis(request)
    return task_id


def submit_analysis(
    request: AnalyzeRequest, idempotency_key: str | None = None
) -> tuple[str, bool]:
    """Idempotently start an analysis. Returns ``(task_id, created)``.

    - With *idempotency_key*: the same key always maps to the same task.
    - Without it: an identical request that is still pending/running is
      reused instead of spawning a duplicate LLM run.

    Raises :class:`TooManyTasksError` or :class:`IdempotencyConflictError`.
    """
    fingerprint = request_fingerprint(request)
    explicit = bool(idempotency_key)
    idem_key = f"key:{idempotency_key}" if explicit else f"fp:{fingerprint}"

    task, created = register_task_idempotent(
        idem_key,
        fingerprint,
        lambda: TaskState(str(uuid.uuid4()), request.ticker, request),
        explicit=explicit,
        max_active=MAX_CONCURRENT + MAX_QUEUED,
    )
    task_id = task.task_id
    if not created:
        logger.info("Task %s: duplicate submission reused (%s)", task_id[:8], idem_key[:12])
        return task_id, False

    # Mark analysts as pending on startup
    for analyst_key in request.analysts:
        agent_name = {
            "market": "Market Analyst",
            "social": "Sentiment Analyst",
            "news": "News Analyst",
            "fundamentals": "Fundamentals Analyst",
        }.get(analyst_key, analyst_key)
        task.add_event("analysts", agent_name, "pending", f"Waiting for {agent_name}")

    # Check if async worker dispatching is enabled (10k concurrency architecture)
    use_async_worker = os.getenv("TA_ASYNC_WORKER", "").lower() in ("1", "true", "yes") or bool(os.getenv("RABBITMQ_URL"))
    if use_async_worker:
        from .broker import get_broker
        broker = get_broker()
        payload = {
            "task_id": task_id,
            "request": request.model_dump(mode="json"),
            "fingerprint": fingerprint,
            "created_at": time.time(),
        }
        published = broker.publish(f"job.{request.ticker}", payload, priority=5)
        if published:
            logger.info("Task %s dispatched to message broker (ticker: %s)", task_id[:8], request.ticker)
            return task_id, True
        logger.warning("Failed to publish task %s to broker; falling back to local thread", task_id[:8])

    # Spawn background thread
    thread = threading.Thread(
        target=_run_with_slot,
        args=(task_id, request),
        daemon=True,
        name=f"analysis-{task_id[:8]}",
    )
    thread.start()

    # Log provider configuration
    if request.quick_model:
        logger.info(
            "Task %s: quick=%s/%s, deep=%s/%s",
            task_id[:8],
            request.quick_model.provider,
            request.quick_model.model,
            request.deep_model.provider if request.deep_model else request.llm_provider,
            request.deep_model.model if request.deep_model else request.deep_think_llm,
        )
    else:
        logger.info(
            "Task %s: provider=%s, backend_url=%s, api_key=%s",
            task_id[:8],
            request.llm_provider,
            request.backend_url or "(default)",
            "***" + request.api_key[-4:] if request.api_key and len(request.api_key) >= 4 else request.api_key,
        )
    return task_id, True
