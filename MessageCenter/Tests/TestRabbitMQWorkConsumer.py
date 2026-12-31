"""WorkModelConsumer（RabbitMQWorkConsumer.py）单元测试。

不连真实 RabbitMQ、不跑真实代理：pika.BlockingConnection 换成 MagicMock，
传给 ConsumeWork 的 agent_work_center 也是 MagicMock。
"""

from unittest.mock import MagicMock

import pytest

from MessageCenter import WorkModelConsumer
from MessageCenter.RabbitMQ.Consumers import RabbitMQWorkConsumer as module


@pytest.fixture
def blocking_connection(monkeypatch):
    connection_cls = MagicMock(name="BlockingConnection")
    monkeypatch.setattr(module.pika, "BlockingConnection", connection_cls)
    return connection_cls


@pytest.fixture
def dispatcher():
    # MessageCenter 不导入 AgentCenter（避免循环导入），由调用方把它传给 ConsumeWork
    return MagicMock(name="agent_work_center")


@pytest.fixture
def consumer(blocking_connection):
    return WorkModelConsumer("task_queue", "task_queue")


def make_channel():
    ch = MagicMock(name="channel_in_callback")
    ch._impl.connection.params.host = "192.168.79.100"
    return ch


def deliver(consumer, ch, body=b"hello", tag=1):
    """取出 ConsumeWork 注册的 callback，模拟投递一条消息。"""
    callback = consumer.channel.basic_consume.call_args.kwargs["on_message_callback"]
    method = MagicMock(delivery_tag=tag, routing_key=consumer.routing_key)
    callback(ch, method, None, body)


def test_init_stores_settings_without_connecting(blocking_connection):
    consumer = WorkModelConsumer("q1", "rk1", host="mq.local")

    assert (consumer.queue, consumer.routing_key, consumer.host) == ("q1", "rk1", "mq.local")
    assert consumer.connection is None and consumer.channel is None
    blocking_connection.assert_not_called()


def test_create_channel_connects_and_declares_quorum_queue(blocking_connection):
    consumer = WorkModelConsumer("task_queue", "task_queue", host="mq.local")
    consumer.create_channel()

    params = blocking_connection.call_args.args[0]
    assert params.host == "mq.local"
    assert params.port == 5672
    assert consumer.connection is blocking_connection.return_value
    assert consumer.channel is blocking_connection.return_value.channel.return_value
    consumer.channel.queue_declare.assert_called_once_with(
        queue="task_queue", durable=True, arguments={"x-queue-type": "quorum"}
    )


def test_consume_work_sets_up_fair_dispatch_and_starts(consumer, blocking_connection, dispatcher):
    consumer.ConsumeWork("claude", dispatcher)

    channel = consumer.channel
    blocking_connection.assert_called_once()
    channel.basic_qos.assert_called_once_with(prefetch_count=1)
    assert channel.basic_consume.call_args.kwargs["queue"] == "task_queue"
    channel.start_consuming.assert_called_once()


def test_consume_work_reuses_existing_channel(consumer, blocking_connection, dispatcher):
    existing = MagicMock(name="existing_channel")
    consumer.channel = existing

    consumer.ConsumeWork("claude", dispatcher)

    blocking_connection.assert_not_called()
    existing.start_consuming.assert_called_once()


def test_callback_runs_agent_with_decoded_body_and_acks(consumer, dispatcher):
    consumer.ConsumeWork("claude", dispatcher)
    ch = make_channel()

    deliver(consumer, ch, body="检查代码".encode(), tag=7)

    dispatcher.run_agent.assert_called_once_with("claude", "检查代码")
    ch.basic_ack.assert_called_once_with(delivery_tag=7)


def test_callback_acks_only_after_agent_finishes(consumer, dispatcher):
    consumer.ConsumeWork("codex", dispatcher)
    ch = make_channel()
    events = []
    dispatcher.run_agent.side_effect = lambda *args: events.append("run")
    ch.basic_ack.side_effect = lambda **kwargs: events.append("ack")

    deliver(consumer, ch)

    assert events == ["run", "ack"]


def test_callback_handles_each_message(consumer, dispatcher):
    consumer.ConsumeWork("opencode", dispatcher)
    ch = make_channel()

    deliver(consumer, ch, body=b"task-1", tag=1)
    deliver(consumer, ch, body=b"task-2", tag=2)

    assert [c.args for c in dispatcher.run_agent.call_args_list] == [
        ("opencode", "task-1"),
        ("opencode", "task-2"),
    ]
    assert [c.kwargs for c in ch.basic_ack.call_args_list] == [
        {"delivery_tag": 1},
        {"delivery_tag": 2},
    ]


def test_close_closes_open_connection(consumer):
    consumer.connection = MagicMock(is_open=True)

    consumer.close()

    consumer.connection.close.assert_called_once()


def test_close_skips_already_closed_connection(consumer):
    consumer.connection = MagicMock(is_open=False)

    consumer.close()

    consumer.connection.close.assert_not_called()


def test_close_without_connection_does_nothing(consumer):
    consumer.close()  # 不应抛异常


def test_agent_error_does_not_kill_consumer(consumer, dispatcher):
    consumer.ConsumeWork("claude", dispatcher)
    ch = make_channel()
    dispatcher.run_agent.side_effect = RuntimeError("agent crashed")

    deliver(consumer, ch, tag=3)

    ch.basic_ack.assert_called_once_with(delivery_tag=3)


def test_heartbeat_covers_long_agent_tasks(blocking_connection):
    WorkModelConsumer("task_queue", "task_queue").create_channel()

    heartbeat = blocking_connection.call_args.args[0].heartbeat
    # OpenCode 代理的超时是 600 秒；0 表示关闭心跳
    assert heartbeat is not None and (heartbeat == 0 or heartbeat >= 600)


@pytest.mark.parametrize("headers, expected", [(None, "codex"), ({}, "codex"), ({"agent": "claude"}, "claude")])
def test_task_agent_overrides_consumer_agent(consumer, dispatcher, headers, expected):
    consumer.create_channel()
    consumer.channel.basic_get.return_value = (MagicMock(delivery_tag=1), MagicMock(headers=headers), b"hi")

    consumer.ConsumeOne("codex", dispatcher)

    dispatcher.run_agent.assert_called_once_with(expected, "hi")


def test_invalid_utf8_message_does_not_kill_consumer(consumer, dispatcher):
    consumer.ConsumeWork("claude", dispatcher)
    ch = make_channel()

    deliver(consumer, ch, body=b"\xff\xfe", tag=9)

    ch.basic_ack.assert_called_once_with(delivery_tag=9)
