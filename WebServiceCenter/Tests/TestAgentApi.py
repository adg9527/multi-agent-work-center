"""POST /api/v1/agent/agent 流式接口测试。

不运行真实 Agent、不连 RabbitMQ：替换 AgentSDKCenter 的方法和 AgentLogProducer。
"""

import json
import sys
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from AgentCenter import AgentSDKCenter
from FasApi.app.services import agentService as service_module
from FasApi.main import app

URL = "/api/v1/agent/agent"
# 类和模块同名，从 sys.modules 里取模块才能拿到 AgentResult
AgentResult = sys.modules[AgentSDKCenter.__module__].AgentResult


@pytest.fixture
def producer(monkeypatch):
    cls = MagicMock(name="AgentLogProducer")
    monkeypatch.setattr(service_module, "AgentLogProducer", cls)
    return cls.return_value


@pytest.fixture
def client(producer):
    return TestClient(app)


def read_events(response):
    """把 SSE 文本解析成 [(事件名, 数据), ...]"""
    events = []
    for block in response.text.replace("\r\n", "\n").strip().split("\n\n"):
        fields = dict(line.split(": ", 1) for line in block.split("\n") if not line.startswith(":"))
        if fields:
            events.append((fields["event"], json.loads(fields["data"])))
    return events


def test_streams_events_then_result(client, producer, monkeypatch):
    async def fake(self, question):
        self._emit("tool", "Read")
        self._emit("text", "你")
        self._emit("text", "好")
        return AgentResult(agent="claude", question=question, success=True, answer="你好")

    monkeypatch.setattr(AgentSDKCenter, "ClaudeAgentRun", fake)

    response = client.post(URL, json={"AgentName": "claude", "question": "hi"})

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    assert read_events(response) == [
        ("tool", {"content": "Read"}),
        ("text", {"content": "你"}),
        ("text", {"content": "好"}),
        ("result", {"agent": "claude", "question": "hi", "success": True, "answer": "你好", "error": None}),
    ]
    producer.CloseConnection.assert_called_once()


def test_agent_exception_becomes_failed_result(client, producer, monkeypatch):
    async def broken(self, question):
        self._emit("text", "开始")
        raise RuntimeError("agent crashed")

    monkeypatch.setattr(AgentSDKCenter, "ChatAgentRun", broken)

    events = read_events(client.post(URL, json={"AgentName": "codex", "question": "hi"}))

    assert events[0] == ("text", {"content": "开始"})
    name, data = events[-1]
    assert name == "result"
    assert data["success"] is False
    assert "agent crashed" in data["error"]
    producer.CloseConnection.assert_called_once()


@pytest.mark.parametrize("body", [{}, {"question": "  "}, {"question": "hi", "AgentName": "gpt"}])
def test_rejects_invalid_request_without_running(client, producer, body):
    assert client.post(URL, json=body).status_code == 422
    producer.CloseConnection.assert_not_called()
