"""Task registry abstraction supporting in-memory and Redis distributed backends.

Enables seamless transition from single-node desktop development to
multi-instance, high-concurrency production clustering without breaking
the existing TaskState contract.
"""

from __future__ import annotations

import json
import logging
import os
import threading
import time
from abc import ABC, abstractmethod
from collections.abc import Callable

from .task_state import (
    ACTIVE_STATUSES,
    TASK_TTL_SECONDS,
    IdempotencyConflictError,
    TaskState,
    TooManyTasksError,
)

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Base Registry Interface
# ---------------------------------------------------------------------------


class BaseTaskRegistry(ABC):
    """Abstract contract for analysis task persistence and deduplication."""

    @abstractmethod
    def get(self, task_id: str) -> TaskState | None:
        """Return the TaskState for *task_id*, or None if not found."""

    @abstractmethod
    def register(self, task: TaskState) -> None:
        """Register a new task in the registry."""

    @abstractmethod
    def register_idempotent(
        self,
        idem_key: str,
        fingerprint: str,
        factory: Callable[[], TaskState],
        *,
        explicit: bool,
        max_active: int | None = None,
    ) -> tuple[TaskState, bool]:
        """Atomically return an existing task or register a new one.

        Returns (task, created).
        """

    @abstractmethod
    def evict_expired(self) -> int:
        """Drop finished tasks older than TASK_TTL_SECONDS."""


# ---------------------------------------------------------------------------
# Memory Implementation (Single-process)
# ---------------------------------------------------------------------------


class MemoryTaskRegistry(BaseTaskRegistry):
    """Thread-safe in-memory task registry for single-node / desktop use."""

    def __init__(self):
        self._tasks: dict[str, TaskState] = {}
        self._idem_index: dict[str, str] = {}
        self._lock = threading.Lock()

    def get(self, task_id: str) -> TaskState | None:
        with self._lock:
            return self._tasks.get(task_id)

    def register(self, task: TaskState) -> None:
        with self._lock:
            self._tasks[task.task_id] = task

    def _evict_expired_locked(self, now: float | None = None) -> int:
        now = time.monotonic() if now is None else now
        expired = [
            tid
            for tid, t in self._tasks.items()
            if t.finished_at is not None and now - t.finished_at > TASK_TTL_SECONDS
        ]
        for tid in expired:
            del self._tasks[tid]
        if expired:
            for key in [k for k, tid in self._idem_index.items() if tid not in self._tasks]:
                del self._idem_index[key]
        return len(expired)

    def evict_expired(self) -> int:
        with self._lock:
            return self._evict_expired_locked()

    def register_idempotent(
        self,
        idem_key: str,
        fingerprint: str,
        factory: Callable[[], TaskState],
        *,
        explicit: bool,
        max_active: int | None = None,
    ) -> tuple[TaskState, bool]:
        with self._lock:
            self._evict_expired_locked()
            existing_id = self._idem_index.get(idem_key)
            if existing_id is not None:
                existing = self._tasks.get(existing_id)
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
                active = sum(1 for t in self._tasks.values() if t.status in ACTIVE_STATUSES)
                if active >= max_active:
                    raise TooManyTasksError(f"Too many active analysis tasks ({active})")

            task = factory()
            task.fingerprint = fingerprint
            self._tasks[task.task_id] = task
            self._idem_index[idem_key] = task.task_id
            return task, True


# ---------------------------------------------------------------------------
# Redis Distributed Implementation (10k Concurrency Architecture)
# ---------------------------------------------------------------------------

_LUA_REGISTER_IDEMPOTENT = """
local idem_key = KEYS[1]
local active_set = KEYS[2]
local task_hash = KEYS[3]

local task_id = ARGV[1]
local fingerprint = ARGV[2]
local explicit = ARGV[3]
local max_active = tonumber(ARGV[4])
local ttl_seconds = tonumber(ARGV[5])
local task_json = ARGV[6]

-- 1. Check existing idempotency key
local existing_id = redis.call('GET', idem_key)
if existing_id then
    local existing_fp = redis.call('HGET', 'ta:task:' .. existing_id, 'fingerprint')
    if explicit == "1" then
        if existing_fp and existing_fp ~= fingerprint then
            return redis.error_reply("IDEMPOTENCY_CONFLICT")
        end
        return {existing_id, 0}
    else
        local is_active = redis.call('SISMEMBER', active_set, existing_id)
        if is_active == 1 then
            return {existing_id, 0}
        end
    end
end

-- 2. Check active task concurrency cap
if max_active and max_active > 0 then
    local cur_active = redis.call('SCARD', active_set)
    if cur_active >= max_active then
        return redis.error_reply("TOO_MANY_TASKS")
    end
end

-- 3. Register new task
redis.call('SET', idem_key, task_id, 'EX', ttl_seconds)
redis.call('SADD', active_set, task_id)
redis.call('HSET', task_hash, 'task_id', task_id, 'fingerprint', fingerprint, 'status', 'pending', 'meta', task_json)
redis.call('EXPIRE', task_hash, ttl_seconds)

return {task_id, 1}
"""


class RedisTaskRegistry(BaseTaskRegistry):
    """Distributed task registry backed by Redis Cluster / Sentinel."""

    def __init__(self, client):
        self.redis = client
        self._local_cache: dict[str, TaskState] = {}
        self._local_lock = threading.Lock()
        self._script_register = self.redis.register_script(_LUA_REGISTER_IDEMPOTENT)

    def get(self, task_id: str) -> TaskState | None:
        # Check local active cache first
        with self._local_lock:
            local = self._local_cache.get(task_id)
            if local is not None:
                return local

        # Fallback to Redis
        data = self.redis.hgetall(f"ta:task:{task_id}")
        if not data:
            return None

        # Reconstruct TaskState from Redis
        try:
            meta = json.loads(data.get(b"meta", data.get("meta", b"{}")))
            from ..schemas import AnalyzeRequest
            req = AnalyzeRequest(**meta.get("request", {}))
            ticker = data.get(b"ticker", data.get("ticker", req.ticker))
            if isinstance(ticker, bytes):
                ticker = ticker.decode("utf-8")
            task = TaskState(task_id, ticker, req)
            status = data.get(b"status", data.get("status", b"pending"))
            task.status = status.decode("utf-8") if isinstance(status, bytes) else status
            task.fingerprint = data.get(b"fingerprint", data.get("fingerprint", b"")).decode("utf-8") if isinstance(data.get(b"fingerprint"), bytes) else data.get("fingerprint")
            with self._local_lock:
                self._local_cache[task_id] = task
            return task
        except Exception as exc:
            logger.warning("Failed to deserialize task %s from Redis: %s", task_id, exc)
            return None

    def register(self, task: TaskState) -> None:
        with self._local_lock:
            self._local_cache[task.task_id] = task

        meta = {
            "ticker": task.ticker,
            "request": task.request.model_dump(mode="json") if hasattr(task.request, "model_dump") else {},
        }
        pipe = self.redis.pipeline()
        pipe.hset(
            f"ta:task:{task.task_id}",
            mapping={
                "task_id": task.task_id,
                "ticker": task.ticker,
                "status": task.status,
                "fingerprint": task.fingerprint or "",
                "meta": json.dumps(meta, ensure_ascii=False),
            },
        )
        pipe.sadd("ta:active_tasks", task.task_id)
        pipe.expire(f"ta:task:{task.task_id}", TASK_TTL_SECONDS)
        pipe.execute()

    def register_idempotent(
        self,
        idem_key: str,
        fingerprint: str,
        factory: Callable[[], TaskState],
        *,
        explicit: bool,
        max_active: int | None = None,
    ) -> tuple[TaskState, bool]:
        new_task = factory()
        new_task.fingerprint = fingerprint

        meta = {
            "ticker": new_task.ticker,
            "request": new_task.request.model_dump(mode="json") if hasattr(new_task.request, "model_dump") else {},
        }

        try:
            res = self._script_register(
                keys=[
                    f"ta:idem:{idem_key}",
                    "ta:active_tasks",
                    f"ta:task:{new_task.task_id}",
                ],
                args=[
                    new_task.task_id,
                    fingerprint,
                    "1" if explicit else "0",
                    max_active or 0,
                    TASK_TTL_SECONDS,
                    json.dumps(meta, ensure_ascii=False),
                ],
            )
        except Exception as exc:
            err_msg = str(exc)
            if "IDEMPOTENCY_CONFLICT" in err_msg:
                raise IdempotencyConflictError(
                    "Idempotency-Key already used with a different request body"
                ) from exc
            if "TOO_MANY_TASKS" in err_msg:
                raise TooManyTasksError("Too many active analysis tasks in cluster") from exc
            raise

        task_id = res[0]
        if isinstance(task_id, bytes):
            task_id = task_id.decode("utf-8")
        created = bool(res[1])

        if created:
            with self._local_lock:
                self._local_cache[task_id] = new_task
            return new_task, True
        else:
            existing = self.get(task_id)
            if existing is None:
                existing = new_task
            return existing, False

    def evict_expired(self) -> int:
        with self._local_lock:
            now = time.monotonic()
            expired = [
                tid for tid, t in self._local_cache.items()
                if t.finished_at is not None and now - t.finished_at > TASK_TTL_SECONDS
            ]
            for tid in expired:
                del self._local_cache[tid]
            return len(expired)


# ---------------------------------------------------------------------------
# Global Registry Factory
# ---------------------------------------------------------------------------

_registry_instance: BaseTaskRegistry | None = None
_registry_lock = threading.Lock()


def get_registry() -> BaseTaskRegistry:
    """Return the active task registry (Memory or Redis based on environment)."""
    global _registry_instance
    if _registry_instance is not None:
        return _registry_instance

    with _registry_lock:
        if _registry_instance is not None:
            return _registry_instance

        redis_url = os.getenv("REDIS_URL")
        if redis_url:
            try:
                import redis
                client = redis.from_url(redis_url, socket_timeout=2)
                client.ping()
                logger.info("Connected to Redis registry at %s", redis_url)
                _registry_instance = RedisTaskRegistry(client)
                return _registry_instance
            except Exception as exc:
                logger.warning(
                    "Failed to connect to REDIS_URL (%s): %s. Falling back to MemoryTaskRegistry.",
                    redis_url,
                    exc,
                )

        _registry_instance = MemoryTaskRegistry()
        return _registry_instance


def set_registry(registry: BaseTaskRegistry | None) -> None:
    """Explicitly override registry (useful for testing or hot-swapping)."""
    global _registry_instance
    with _registry_lock:
        _registry_instance = registry
