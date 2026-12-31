"""POST /api/v1/mess/workconsumer 接口测试：从队列取一条任务执行，返回统一格式的结果。

不连真实 RabbitMQ、不运行真实 Agent：只替换 pika 连接、日志生产者和 Agent 方法。
"""

from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from AgentCenter import AgentError, AgentErrorCode, AgentResult, AgentSDKCenter, AgentStatus
from FasApi.app.services import workMessageQueueService as service_module
from FasApi.main import app
from MessageCenter import WorkModelConsumer

URL = "/api/v1/mess/workconsumer"


@pytest.fixture
def channel(monkeypatch):
    """假的队列通道，默认有一条任务"""
    channel = MagicMock(name="channel")
    channel.basic_get.return_value = (MagicMock(delivery_tag=7), None, "检查代码".encode())
    monkeypatch.setattr(WorkModelConsumer, "create_channel", lambda self: setattr(self, "channel", channel))
    monkeypatch.setattr(service_module, "AgentLogProducer", MagicMock())
    return channel


@pytest.fixture
def client(channel):
    return TestClient(app, raise_server_exceptions=False)


def use_agent(monkeypatch, **fields):
    async def fake(self, question):
        return AgentResult(agent="claude", question=question, **fields)

    monkeypatch.setattr(AgentSDKCenter, "ClaudeAgentRun", fake)


def test_returns_agent_result(client, channel, monkeypatch):
    use_agent(monkeypatch, status=AgentStatus.SUCCEEDED, answer="没有问题")

    response = client.post(URL, json={"AgentName": "claude"})

    assert response.status_code == 200
    data = response.json()
    assert data["answer"] == "没有问题"
    assert data["result"]["question"] == "检查代码"
    assert (data["result"]["status"], data["result"]["success"]) == ("succeeded", True)
    channel.basic_ack.assert_called_once_with(delivery_tag=7)


def test_failed_task_is_acked_and_reported(client, channel, monkeypatch):
    use_agent(monkeypatch, error=AgentError(code=AgentErrorCode.AGENT_ERROR, message="boom"))

    data = client.post(URL, json={"AgentName": "claude"}).json()

    assert data["result"]["status"] == "failed"
    assert data["result"]["error"] == {"code": "agent_error", "message": "boom"}
    channel.basic_ack.assert_called_once()


def test_empty_queue(client, channel):
    channel.basic_get.return_value = (None, None, None)

    response = client.post(URL, json={"AgentName": "claude"})

    assert response.json() == {"answer": "", "result": None}
    channel.basic_ack.assert_not_called()


def test_invalid_agent_name_does_not_take_task(client, channel):
    assert client.post(URL, json={"AgentName": "gpt"}).status_code == 422
    channel.basic_get.assert_not_called()


def test_agent_exception_returns_500_without_ack(client, channel, monkeypatch):
    async def broken(self, question):
        raise RuntimeError("agent crashed")

    monkeypatch.setattr(AgentSDKCenter, "ClaudeAgentRun", broken)

    assert client.post(URL, json={"AgentName": "claude"}).status_code == 500
    channel.basic_ack.assert_not_called()


def test_old_submit_request_is_rejected(client, channel):
    # 旧用法是往这个地址提交任务，现在应报错，而不是取走并执行别的任务
    assert client.post(URL, json={"AgentName": "claude", "question": "检查代码"}).status_code == 422
    channel.basic_get.assert_not_called()
