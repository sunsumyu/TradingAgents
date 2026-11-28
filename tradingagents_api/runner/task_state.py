"""Task state management for background analysis tasks.

Holds the mutable state for a single analysis task and the global task
registry shared across the SSE endpoint and the analysis thread.
"""

from __future__ import annotations

import os
import threading
import time
from datetime import datetime

from ..schemas import ProgressEvent, ReportResponse, StreamingTokenEvent


class TaskState:
    """Holds the mutable state for a single analysis task."""

    def __init__(self, task_id: str, ticker: str, request):
        self.task_id = task_id
        self.ticker = ticker
        self.request = request
        self.status: str = "pending"  # pending | running | completed | error
        self.config: dict = {}
        self.events: list[ProgressEvent] = []
        self.token_buffer: list[StreamingTokenEvent] = []
        self.report: ReportResponse | None = None
        self.error: str | None = None
        self.signal: str | None = None
        self.fingerprint: str | None = None  # request hash, for idempotency checks
        self.finished_at: float | None = None  # time.monotonic() when completed/error
        self._lock = threading.Lock()
        self._reported: set[str] = set()  # dedup: "agent:status" keys already emitted
        self._last_token_agent: str | None = None  # track current agent for tokens

    def add_event(self, phase: str, agent: str, status: str, message: str = ""):
        dedup_key = f"{agent}:{status}"
        if dedup_key in self._reported:
            return
        with self._lock:
            # Double-check under lock
            if dedup_key in self._reported:
                return
            self._reported.add(dedup_key)
            event = ProgressEvent(
                phase=phase,
                agent=agent,
                status=status,
                message=message,
                timestamp=datetime.now().isoformat(),
            )
            self.events.append(event)

    def set_completed(self, report: ReportResponse, signal: str):
        with self._lock:
            self.report = report
            self.signal = signal
            self.status = "completed"
            self.finished_at = time.monotonic()

    def set_error(self, error: str):
        with self._lock:
            self.error = error
            self.status = "error"
            self.finished_at = time.monotonic()

    def add_token(self, agent: str, token: str) -> None:
        """Append a streaming token (no dedup — called at high frequency)."""
        with self._lock:
            self.token_buffer.append(
                StreamingTokenEvent(
                    agent=agent,
                    token=token,
                    timestamp=datetime.now().isoformat(),
                )
            )

    def flush_tokens(self) -> list[StreamingTokenEvent]:
        """Return and clear the token buffer (called by SSE endpoint)."""
        with self._lock:
            tokens = list(self.token_buffer)
            self.token_buffer.clear()
            return tokens


# ---------------------------------------------------------------------------
# Global task registry
# ---------------------------------------------------------------------------
_tasks: dict[str, TaskState] = {}
_tasks_lock = threading.Lock()


# Idempotency index: "<namespace>:<key>" -> task_id.  Guarded by _tasks_lock so
# that "look up existing task" and "register new task" happen atomically —
# two concurrent identical submissions can never both create a task.
_idem_index: dict[str, str] = {}

ACTIVE_STATUSES = frozenset({"pending", "running"})

# Finished (completed / error) tasks are kept this long so the GUI can still
# fetch the report and explicit Idempotency-Keys keep resolving; after that
# they are evicted to bound memory.
TASK_TTL_SECONDS = max(60, int(os.getenv("TA_TASK_TTL_SECONDS", str(24 * 3600))))


def _evict_expired_locked(now: float | None = None) -> int:
    """Drop finished tasks older than TASK_TTL_SECONDS. Caller holds _tasks_lock."""
    now = time.monotonic() if now is None else now
    expired = [
        tid for tid, t in _tasks.items()
        if t.finished_at is not None and now - t.finished_at > TASK_TTL_SECONDS
    ]
    for tid in expired:
        del _tasks[tid]
    if expired:
        for key in [k for k, tid in _idem_index.items() if tid not in _tasks]:
            del _idem_index[key]
    return len(expired)


def evict_expired_tasks() -> int:
    """Public, thread-safe wrapper around the TTL eviction. Returns # evicted."""
    with _tasks_lock:
        return _evict_expired_locked()


class TooManyTasksError(Exception):
    """Raised when the number of active (pending + running) tasks hits the cap."""


class IdempotencyConflictError(Exception):
    """Raised when an explicit Idempotency-Key is reused with a different body."""


def register_task_idempotent(
    idem_key: str,
    fingerprint: str,
    factory,
    *,
    explicit: bool,
    max_active: int | None = None,
) -> tuple[TaskState, bool]:
    """Atomically return an existing task for *idem_key* or register a new one.

    - ``explicit=True`` (client sent ``Idempotency-Key``): the existing task is
      returned whatever its status; reusing the key with a different request
      body raises :class:`IdempotencyConflictError`.
    - ``explicit=False`` (key derived from the request fingerprint): only an
      *active* task is reused, so the user can re-run once it has finished.

    Raises :class:`TooManyTasksError` when a new task would exceed *max_active*.
    Returns ``(task, created)``.
    """
    with _tasks_lock:
        _evict_expired_locked()
        existing_id = _idem_index.get(idem_key)
        if existing_id is not None:
            existing = _tasks.get(existing_id)
            if existing is not None:
                if explicit:
                    if getattr(existing, "fingerprint", fingerprint) != fingerprint:
                        raise IdempotencyConflictError(
                            "Idempotency-Key already used with a different request body"
                        )
                    return existing, False
                if existing.status in ACTIVE_STATUSES:
                    return existing, False

        if max_active is not None:
            active = sum(1 for t in _tasks.values() if t.status in ACTIVE_STATUSES)
            if active >= max_active:
                raise TooManyTasksError(f"Too many active analysis tasks ({active})")

        task = factory()
        task.fingerprint = fingerprint
        _tasks[task.task_id] = task
        _idem_index[idem_key] = task.task_id
        return task, True


def get_task(task_id: str) -> TaskState | None:
    """Return the TaskState for *task_id*, or None if not found."""
    with _tasks_lock:
        return _tasks.get(task_id)


def register_task(task: TaskState) -> None:
    """Register a new task in the global registry."""
    with _tasks_lock:
        _tasks[task.task_id] = task


def get_progress_events(task_id: str) -> list[ProgressEvent]:
    """Return the current list of progress events for *task_id*."""
    task = get_task(task_id)
    if task is None:
        return []
    with task._lock:
        return list(task.events)
