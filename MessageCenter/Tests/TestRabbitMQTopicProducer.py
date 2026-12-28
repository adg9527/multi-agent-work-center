"""AgentLogProducer（RabbitMQTopicProducer.py）单元测试。

pika.Connection 换成 MagicMock，不连真实 RabbitMQ。
"""

from unittest.mock import MagicMock

import pytest

from MessageCenter import AgentLogProducer
from MessageCenter.RabbitMQ.Producers import RabbitMQTopicProducer as module


@pytest.fixture
def connection_cls(monkeypatch):
    cls = MagicMock(name="Connection")
    monkeypatch.setattr(module.pika, "Connection", cls)
    return cls


def test_defaults():
    producer = AgentLogProducer()

    assert (producer.host, producer.port) == ("192.168.79.100", 5672)
    assert (producer.exchange, producer.routing_key) == ("amq.topic", "agent.log")
    assert producer.connection is None and producer.channel is None


def test_create_connection_uses_host_and_port(connection_cls):
    producer = AgentLogProducer(host="mq.local", port=5673)
    producer.CreateConnection()

    params = connection_cls.call_args.args[0]
    assert (params.host, params.port) == ("mq.local", 5673)
    assert producer.channel is connection_cls.return_value.channel.return_value


def test_builtin_amq_exchange_is_not_declared(connection_cls):
    producer = AgentLogProducer(exchange="amq.topic")
    producer.CreateConnection()

    producer.channel.exchange_declare.assert_not_called()


def test_custom_exchange_is_declared_as_durable_topic(connection_cls):
    producer = AgentLogProducer(exchange="agent.events")
    producer.CreateConnection()

    producer.channel.exchange_declare.assert_called_once_with(
        exchange="agent.events", exchange_type="topic", durable=True
    )


def test_publish_log_connects_lazily_once(connection_cls):
    producer = AgentLogProducer(routing_key="agent.claude.log")

    producer.PublishLog("step 1")
    producer.PublishLog("step 2")

    connection_cls.assert_called_once()
    calls = producer.channel.basic_publish.call_args_list
    assert [c.kwargs for c in calls] == [
        {"exchange": "amq.topic", "routing_key": "agent.claude.log", "body": "step 1"},
        {"exchange": "amq.topic", "routing_key": "agent.claude.log", "body": "step 2"},
    ]


def test_close_connection_closes_and_resets(connection_cls):
    producer = AgentLogProducer()
    producer.CreateConnection()
    connection = producer.connection

    producer.CloseConnection()

    connection.close.assert_called_once()
    assert producer.connection is None and producer.channel is None


def test_close_connection_without_connection_does_nothing():
    AgentLogProducer().CloseConnection()  # 不应抛异常


def test_publish_after_close_reconnects(connection_cls):
    producer = AgentLogProducer()
    producer.PublishLog("before")
    producer.CloseConnection()

    producer.PublishLog("after")

    assert connection_cls.call_count == 2
