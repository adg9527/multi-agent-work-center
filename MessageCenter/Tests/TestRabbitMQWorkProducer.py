"""WorkModelQueues（RabbitMQWorkProducer.py）单元测试。

pika.Connection 换成 MagicMock，不连真实 RabbitMQ。
"""

from unittest.mock import MagicMock

import pytest

from MessageCenter import WorkModelQueues
from MessageCenter.RabbitMQ.Producers import RabbitMQWorkProducer as module


@pytest.fixture
def connection_cls(monkeypatch):
    cls = MagicMock(name="Connection")
    monkeypatch.setattr(module.pika, "Connection", cls)
    return cls


@pytest.fixture
def producer(connection_cls):
    return WorkModelQueues("task_queue", "task_queue")


def test_init_stores_settings_without_connecting(connection_cls):
    producer = WorkModelQueues("q1", "rk1", host="mq.local")

    assert (producer.queue, producer.routing_key, producer.host) == ("q1", "rk1", "mq.local")
    assert producer.connection is None and producer.channel is None
    connection_cls.assert_not_called()


def test_create_channel_connects_and_declares_quorum_queue(connection_cls):
    producer = WorkModelQueues("task_queue", "task_queue", host="mq.local")
    producer.create_channel()

    assert connection_cls.call_args.args[0].host == "mq.local"
    assert producer.channel is connection_cls.return_value.channel.return_value
    producer.channel.queue_declare.assert_called_once_with(
        queue="task_queue", durable=True, arguments={"x-queue-type": "quorum"}
    )


def test_send_message_connects_lazily_and_publishes_persistent_message(producer, connection_cls):
    producer.send_message("检查代码")

    connection_cls.assert_called_once()
    kwargs = producer.channel.basic_publish.call_args.kwargs
    assert kwargs["exchange"] == ""
    assert kwargs["routing_key"] == "task_queue"
    assert kwargs["body"] == "检查代码"
    assert kwargs["properties"].delivery_mode == 2  # 持久化，RabbitMQ 重启不丢
    assert producer.message == "检查代码"


def test_send_message_reuses_channel(producer, connection_cls):
    producer.send_message("task-1")
    producer.send_message("task-2")

    connection_cls.assert_called_once()
    bodies = [c.kwargs["body"] for c in producer.channel.basic_publish.call_args_list]
    assert bodies == ["task-1", "task-2"]


def test_close_closes_open_connection(producer):
    producer.connection = MagicMock(is_open=True)

    producer.close()

    producer.connection.close.assert_called_once()


def test_close_skips_already_closed_connection(producer):
    producer.connection = MagicMock(is_open=False)

    producer.close()

    producer.connection.close.assert_not_called()


def test_close_without_connection_does_nothing(producer):
    producer.close()  # 不应抛异常
