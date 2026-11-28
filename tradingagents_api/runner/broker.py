"""Asynchronous message queue broker abstraction for task peak shaving.

Supports RabbitMQ (AMQP 0-9-1) with dead-letter queue (DLQ) and prefetch
throttling, with a zero-dependency in-memory fallback for local development.
"""

from __future__ import annotations

import json
import logging
import os
import queue
import threading
from abc import ABC, abstractmethod
from typing import Any, Callable

logger = logging.getLogger(__name__)

# Default queue & exchange topology
DEFAULT_EXCHANGE = "ta.analysis.exchange"
DEFAULT_QUEUE = "ta.analysis.jobs"
DEFAULT_DLX = "ta.analysis.dlx"
DEFAULT_DLQ = "ta.analysis.dlq"


# ---------------------------------------------------------------------------
# Base Broker Contract
# ---------------------------------------------------------------------------


class BaseMessageBroker(ABC):
    """Abstract interface for queuing and consuming background analysis jobs."""

    @abstractmethod
    def publish(
        self,
        routing_key: str,
        payload: dict[str, Any],
        *,
        priority: int = 0,
        exchange: str = DEFAULT_EXCHANGE,
    ) -> bool:
        """Publish a serialized message to the queue."""

    @abstractmethod
    def consume(
        self,
        queue_name: str,
        callback: Callable[[dict[str, Any]], bool],
        *,
        prefetch_count: int = 2,
    ) -> None:
        """Start blocking consumer loop.

        *callback* returns True to ACK the message, or False to NACK/requeue.
        """

    @abstractmethod
    def close(self) -> None:
        """Close connections cleanly."""


# ---------------------------------------------------------------------------
# In-Memory Broker (Zero-dependency fallback / local testing)
# ---------------------------------------------------------------------------


class MemoryQueueBroker(BaseMessageBroker):
    """In-memory thread-safe priority queue for standalone/offline operation."""

    def __init__(self):
        self._queues: dict[str, queue.PriorityQueue] = {}
        self._lock = threading.Lock()
        self._running = True

    def _get_queue(self, name: str) -> queue.PriorityQueue:
        with self._lock:
            if name not in self._queues:
                self._queues[name] = queue.PriorityQueue()
            return self._queues[name]

    def publish(
        self,
        routing_key: str,
        payload: dict[str, Any],
        *,
        priority: int = 0,
        exchange: str = DEFAULT_EXCHANGE,
    ) -> bool:
        # In PriorityQueue, lower numbers = higher priority; invert priority (10 is higher than 0)
        prio_tuple = (-priority, json.dumps(payload, ensure_ascii=False))
        self._get_queue(routing_key).put(prio_tuple)
        return True

    def consume(
        self,
        queue_name: str,
        callback: Callable[[dict[str, Any]], bool],
        *,
        prefetch_count: int = 2,
    ) -> None:
        q = self._get_queue(queue_name)
        while self._running:
            try:
                _prio, raw = q.get(timeout=1.0)
                data = json.loads(raw)
                try:
                    ok = callback(data)
                except Exception as exc:
                    logger.error("Memory consumer callback failed: %s", exc, exc_info=True)
                    ok = False
                finally:
                    q.task_done()
            except queue.Empty:
                continue

    def close(self) -> None:
        self._running = False


# ---------------------------------------------------------------------------
# RabbitMQ Implementation (AMQP / pika)
# ---------------------------------------------------------------------------


class RabbitMQBroker(BaseMessageBroker):
    """Production RabbitMQ message broker with dead-letter and QoS support."""

    def __init__(self, amqp_url: str):
        self.amqp_url = amqp_url
        self._conn = None
        self._channel = None
        self._lock = threading.Lock()
        self._setup_topology()

    def _setup_topology(self) -> None:
        """Declare exchanges, queues, and DLQ bindings on startup."""
        import pika

        params = pika.URLParameters(self.amqp_url)
        params.socket_timeout = 5
        self._conn = pika.BlockingConnection(params)
        self._channel = self._conn.channel()

        # 1. Dead-Letter Exchange & Queue
        self._channel.exchange_declare(
            exchange=DEFAULT_DLX, exchange_type="direct", durable=True
        )
        self._channel.queue_declare(queue=DEFAULT_DLQ, durable=True)
        self._channel.queue_bind(
            exchange=DEFAULT_DLX, queue=DEFAULT_DLQ, routing_key="dead_letter"
        )

        # 2. Main Exchange & Work Queue with Dead-Letter Forwarding
        self._channel.exchange_declare(
            exchange=DEFAULT_EXCHANGE, exchange_type="topic", durable=True
        )
        self._channel.queue_declare(
            queue=DEFAULT_QUEUE,
            durable=True,
            arguments={
                "x-dead-letter-exchange": DEFAULT_DLX,
                "x-dead-letter-routing-key": "dead_letter",
                "x-max-priority": 10,  # Enable message priority support (0-10)
            },
        )
        self._channel.queue_bind(
            exchange=DEFAULT_EXCHANGE, queue=DEFAULT_QUEUE, routing_key="job.#"
        )
        logger.info("RabbitMQ topology initialized successfully: %s -> %s", DEFAULT_EXCHANGE, DEFAULT_QUEUE)

    def publish(
        self,
        routing_key: str,
        payload: dict[str, Any],
        *,
        priority: int = 0,
        exchange: str = DEFAULT_EXCHANGE,
    ) -> bool:
        import pika

        with self._lock:
            try:
                if self._conn is None or self._conn.is_closed:
                    self._setup_topology()

                props = pika.BasicProperties(
                    delivery_mode=2,  # Make message persistent on disk
                    content_type="application/json",
                    priority=min(10, max(0, priority)),
                )
                self._channel.basic_publish(
                    exchange=exchange,
                    routing_key=routing_key,
                    body=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
                    properties=props,
                )
                return True
            except Exception as exc:
                logger.error("Failed to publish to RabbitMQ: %s", exc)
                return False

    def consume(
        self,
        queue_name: str,
        callback: Callable[[dict[str, Any]], bool],
        *,
        prefetch_count: int = 2,
    ) -> None:
        import pika

        if self._conn is None or self._conn.is_closed:
            self._setup_topology()

        # Prefetch control: Worker only takes N unacked jobs to prevent overload
        self._channel.basic_qos(prefetch_count=prefetch_count)

        def _on_message(ch, method, properties, body):
            try:
                data = json.loads(body.decode("utf-8"))
                success = callback(data)
                if success:
                    ch.basic_ack(delivery_tag=method.delivery_tag)
                else:
                    # Nack without requeue sends it directly to DLQ
                    ch.basic_nack(delivery_tag=method.delivery_tag, requeue=False)
            except Exception as exc:
                logger.error("Error processing message, routing to DLQ: %s", exc)
                ch.basic_nack(delivery_tag=method.delivery_tag, requeue=False)

        self._channel.basic_consume(
            queue=queue_name,
            on_message_callback=_on_message,
            auto_ack=False,
        )
        logger.info("RabbitMQ worker started consuming from queue '%s' (qos=%d)...", queue_name, prefetch_count)
        self._channel.start_consuming()

    def close(self) -> None:
        with self._lock:
            try:
                if self._conn and not self._conn.is_closed:
                    self._conn.close()
            except Exception:
                pass


# ---------------------------------------------------------------------------
# Global Factory
# ---------------------------------------------------------------------------

_broker_instance: BaseMessageBroker | None = None
_broker_lock = threading.Lock()


def get_broker() -> BaseMessageBroker:
    """Return active broker (RabbitMQ if configured, else Memory fallback)."""
    global _broker_instance
    if _broker_instance is not None:
        return _broker_instance

    with _broker_lock:
        if _broker_instance is not None:
            return _broker_instance

        amqp_url = os.getenv("RABBITMQ_URL")
        if amqp_url:
            try:
                _broker_instance = RabbitMQBroker(amqp_url)
                logger.info("Using RabbitMQ broker at %s", amqp_url)
                return _broker_instance
            except Exception as exc:
                logger.warning(
                    "Failed to connect to RABBITMQ_URL (%s): %s. Falling back to MemoryQueueBroker.",
                    amqp_url,
                    exc,
                )

        _broker_instance = MemoryQueueBroker()
        return _broker_instance


def set_broker(broker: BaseMessageBroker | None) -> None:
    """Override broker (for testing)."""
    global _broker_instance
    with _broker_lock:
        _broker_instance = broker
