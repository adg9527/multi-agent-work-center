"""AgentLogConsumer（RabbitMQTopicConsumer.py）单元测试。

pika.BlockingConnection 换成 MagicMock，不连真实 RabbitMQ。
"""

from unittest.mock import MagicMock

import pytest

from MessageCenter import AgentLogConsumer
from MessageCenter.RabbitMQ.Consumers import RabbitMQTopicConsumer as module


@pytest.fixture
def blocking_connection(monkeypatch):
    cls = MagicMock(name="BlockingConnection")
    channel = cls.return_value.channel.return_value
    channel.queue_declare.return_value.method.queue = "amq.gen-test"
    monkeypatch.setattr(module.pika, "BlockingConnection", cls)
    return cls


def test_defaults():
    consumer = AgentLogConsumer()

    assert (consumer.host, consumer.port) == ("192.168.79.100", 5672)
    assert (consumer.exchange, consumer.routing_key) == ("amq.topic", "agent.log")


def test_connect_uses_host_and_port_and_keeps_connection(blocking_connection):
    consumer = AgentLogConsumer(host="mq.local", port=5673)
    consumer.connect()

    params = blocking_connection.call_args.args[0]
    assert (params.host, params.port) == ("mq.local", 5673)
    assert consumer.connection is blocking_connection.return_value


def test_connect_passes_username_and_password(blocking_connection):
    consumer = AgentLogConsumer(host="mq.local", username="admin", password="secret")
    consumer.connect()

    params = blocking_connection.call_args.args[0]
    assert params.credentials.username == "admin"
    assert params.credentials.password == "secret"


def test_connect_declares_exclusive_queue_and_binds_it(blocking_connection):
    channel, queue_name = AgentLogConsumer(routing_key="agent.*.log").connect()

    assert channel is blocking_connection.return_value.channel.return_value
    assert queue_name == "amq.gen-test"
    channel.queue_declare.assert_called_once_with(queue="", exclusive=True)
    channel.queue_bind.assert_called_once_with(
        exchange="amq.topic", queue="amq.gen-test", routing_key="agent.*.log"
    )


def test_builtin_amq_exchange_is_not_declared(blocking_connection):
    channel, _ = AgentLogConsumer(exchange="amq.topic").connect()

    channel.exchange_declare.assert_not_called()


def test_custom_exchange_is_declared_as_durable_topic(blocking_connection):
    channel, _ = AgentLogConsumer(exchange="agent.events").connect()

    channel.exchange_declare.assert_called_once_with(
        exchange="agent.events", exchange_type="topic", durable=True
    )


def test_start_consumes_with_auto_ack(blocking_connection):
    consumer = AgentLogConsumer()
    consumer.start()

    channel = blocking_connection.return_value.channel.return_value
    channel.basic_consume.assert_called_once_with(
        queue="amq.gen-test", on_message_callback=consumer.callback, auto_ack=True
    )
    channel.start_consuming.assert_called_once()


def test_callback_prints_decoded_message(capsys):
    AgentLogConsumer().callback(None, None, None, "代理已启动".encode())

    assert "Received message: 代理已启动" in capsys.readouterr().out


def test_close_closes_the_connection_opened_by_start(blocking_connection):
    consumer = AgentLogConsumer()
    consumer.start()

    consumer.close()

    blocking_connection.return_value.close.assert_called_once()
    assert consumer.connection is None


def test_close_twice_closes_only_once(blocking_connection):
    consumer = AgentLogConsumer()
    consumer.connect()

    consumer.close()
    consumer.close()

    blocking_connection.return_value.close.assert_called_once()


def test_close_without_connection_does_nothing():
    AgentLogConsumer().close()  # 不应抛异常
