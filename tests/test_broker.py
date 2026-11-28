"""Tests for the message broker subsystem.

Verifies priority dispatching, JSON serialization, consumer ACK/NACK behavior,
and dead-letter queue routing for RabbitMQ and Memory backends.
"""

from __future__ import annotations

import threading
import time
from unittest.mock import MagicMock, patch

import pytest

from tradingagents_api.runner.broker import (
    DEFAULT_DLQ,
    DEFAULT_DLX,
    DEFAULT_EXCHANGE,
    DEFAULT_QUEUE,
    MemoryQueueBroker,
    RabbitMQBroker,
    get_broker,
    set_broker,
)


def test_memory_broker_priority_and_ack():
    broker = MemoryQueueBroker()
    received = []

    # Publish 3 jobs with different priorities
    broker.publish("test_queue", {"id": "low"}, priority=1)
    broker.publish("test_queue", {"id": "vip"}, priority=10)
    broker.publish("test_queue", {"id": "normal"}, priority=5)

    def handle(msg):
        received.append(msg["id"])
        return True

    # Run consumer in worker thread
    t = threading.Thread(
        target=broker.consume,
        args=("test_queue", handle),
        daemon=True,
    )
    t.start()

    # Wait for consumer to process
    time.sleep(0.5)
    broker.close()

    # VIP (10) should be processed first, then normal (5), then low (1)
    assert received == ["vip", "normal", "low"]


@patch("pika.BlockingConnection")
def test_rabbitmq_broker_topology_and_publish(mock_conn_cls):
    mock_conn = MagicMock()
    mock_channel = MagicMock()
    mock_conn.channel.return_value = mock_channel
    mock_conn_cls.return_value = mock_conn

    broker = RabbitMQBroker("amqp://guest:guest@localhost:5672/%2F")

    # Verify DLX and Main topology declared
    mock_channel.exchange_declare.assert_any_call(
        exchange=DEFAULT_DLX, exchange_type="direct", durable=True
    )
    mock_channel.queue_declare.assert_any_call(queue=DEFAULT_DLQ, durable=True)
    mock_channel.exchange_declare.assert_any_call(
        exchange=DEFAULT_EXCHANGE, exchange_type="topic", durable=True
    )

    # Publish message
    success = broker.publish(
        routing_key="job.AAPL",
        payload={"task_id": "t-1", "ticker": "AAPL"},
        priority=8,
    )
    assert success is True
    assert mock_channel.basic_publish.called

    # Check publishing arguments
    call_args = mock_channel.basic_publish.call_args[1]
    assert call_args["exchange"] == DEFAULT_EXCHANGE
    assert call_args["routing_key"] == "job.AAPL"
    assert call_args["properties"].priority == 8
    assert call_args["properties"].delivery_mode == 2  # persistent


@patch("pika.BlockingConnection")
def test_rabbitmq_broker_consume_ack_nack(mock_conn_cls):
    mock_conn = MagicMock()
    mock_channel = MagicMock()
    mock_conn.channel.return_value = mock_channel
    mock_conn_cls.return_value = mock_conn

    broker = RabbitMQBroker("amqp://guest:guest@localhost:5672/%2F")

    # Capture the callback registered in basic_consume
    broker.consume(DEFAULT_QUEUE, callback=lambda msg: msg["status"] == "ok", prefetch_count=5)
    mock_channel.basic_qos.assert_called_with(prefetch_count=5)

    on_message = mock_channel.basic_consume.call_args[1]["on_message_callback"]

    # Test Case 1: Callback returns True -> basic_ack
    method_ok = MagicMock(delivery_tag=101)
    on_message(mock_channel, method_ok, None, b'{"status": "ok"}')
    mock_channel.basic_ack.assert_called_with(delivery_tag=101)

    # Test Case 2: Callback returns False -> basic_nack with requeue=False (routes to DLQ)
    method_fail = MagicMock(delivery_tag=102)
    on_message(mock_channel, method_fail, None, b'{"status": "fatal"}')
    mock_channel.basic_nack.assert_called_with(delivery_tag=102, requeue=False)


def test_factory_fallback(monkeypatch):
    monkeypatch.delenv("RABBITMQ_URL", raising=False)
    set_broker(None)
    b = get_broker()
    assert isinstance(b, MemoryQueueBroker)
