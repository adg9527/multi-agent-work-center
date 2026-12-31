"""POST /api/v1/agent/agent 流式接口测试。

不运行真实 Agent、不连 RabbitMQ：替换 AgentSDKCenter 的方法和 AgentLogProducer。
"""

import json
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from AgentCenter import AgentResult, AgentSDKCenter, AgentStatus
from FasApi.app.services import agentService as service_module
from FasApi.main import app

URL = "/api/v1/agent/agent"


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


def running(event_type, content, agent="claude"):
    """运行中的事件：统一格式的全部字段 + type / content"""
    return (event_type, {
        "agent": agent, "question": "hi", "status": "running", "answer": "", "error": None,
        "session_id": None, "duration_ms": None, "usage": None, "success": False,
        "type": event_type, "content": content,
    })


def test_streams_events_then_result(client, producer, monkeypatch):
    async def fake(self, question):
        self._emit("tool", "Read")
        self._emit("text", "你")
        self._emit("text", "好")
        return AgentResult(agent="claude", question=question, status=AgentStatus.SUCCEEDED, answer="你好")

    monkeypatch.setattr(AgentSDKCenter, "ClaudeAgentRun", fake)

    response = client.post(URL, json={"AgentName": "claude", "question": "hi"})

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/event-stream")
    assert read_events(response) == [
        running("tool", "Read"),
        running("text", "你"),
        running("text", "好"),
        ("result", {
            "agent": "claude", "question": "hi", "status": "succeeded", "answer": "你好", "error": None,
            "session_id": None, "duration_ms": None, "usage": None, "success": True,
            "type": "result", "content": "",
        }),
    ]
    producer.CloseConnection.assert_called_once()


def test_agent_exception_becomes_failed_result(client, producer, monkeypatch):
    async def broken(self, question):
        self._emit("text", "开始")
        raise RuntimeError("agent crashed")

    monkeypatch.setattr(AgentSDKCenter, "ChatAgentRun", broken)

    events = read_events(client.post(URL, json={"AgentName": "codex", "question": "hi"}))

    assert events[0] == running("text", "开始", agent="codex")
    name, data = events[-1]
    assert name == "result"
    assert data["success"] is False
    assert data["status"] == "failed"
    assert data["error"] == {"code": "internal_error", "message": "RuntimeError: agent crashed"}
    producer.CloseConnection.assert_called_once()


@pytest.mark.parametrize("body", [{}, {"question": "  "}, {"question": "hi", "AgentName": "gpt"}])
def test_rejects_invalid_request_without_running(client, producer, body):
    assert client.post(URL, json=body).status_code == 422
    producer.CloseConnection.assert_not_called()


# ---------- POST /api/v1/agent/run：结束后一次性返回 JSON ----------

RUN_URL = "/api/v1/agent/run"


def test_run_returns_result_as_json(client, producer, monkeypatch):
    async def fake(self, question):
        self._emit("text", "你好")      # 没有 on_event 时应被忽略
        return AgentResult(agent="claude", question=question, status=AgentStatus.SUCCEEDED, answer="你好")

    monkeypatch.setattr(AgentSDKCenter, "ClaudeAgentRun", fake)

    response = client.post(RUN_URL, json={"AgentName": "claude", "question": "hi"})

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/json"
    assert response.json() == {
        "agent": "claude", "question": "hi", "status": "succeeded", "answer": "你好", "error": None,
        "session_id": None, "duration_ms": None, "usage": None, "success": True,
    }
    producer.CloseConnection.assert_called_once()


def test_run_exception_becomes_failed_result(client, producer, monkeypatch):
    async def broken(self, question):
        raise RuntimeError("agent crashed")

    monkeypatch.setattr(AgentSDKCenter, "ChatAgentRun", broken)

    data = client.post(RUN_URL, json={"AgentName": "codex", "question": "hi"}).json()

    assert (data["status"], data["success"]) == ("failed", False)
    assert data["error"] == {"code": "internal_error", "message": "RuntimeError: agent crashed"}
    producer.CloseConnection.assert_called_once()


def test_run_rejects_invalid_request(client, producer):
    assert client.post(RUN_URL, json={"question": "hi", "AgentName": "gpt"}).status_code == 422
    producer.CloseConnection.assert_not_called()


def test_close_failure_does_not_lose_result_or_hang_stream(client, producer, monkeypatch):
    async def fake(self, question):
        return AgentResult(agent="claude", question=question, status=AgentStatus.SUCCEEDED, answer="ok")

    monkeypatch.setattr(AgentSDKCenter, "ClaudeAgentRun", fake)
    producer.CloseConnection.side_effect = ConnectionError("已断开")
    body = {"AgentName": "claude", "question": "hi"}

    assert client.post(RUN_URL, json=body).json()["answer"] == "ok"
    assert read_events(client.post(URL, json=body))[-1][1]["answer"] == "ok"
