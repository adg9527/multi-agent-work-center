"""三个 Agent 的事件到统一返回值 AgentResult 的映射测试。

不运行真实 Agent：把各 SDK 的入口换成按顺序吐出事件的假对象。
"""

import asyncio
import sys
from types import SimpleNamespace as NS
from unittest.mock import AsyncMock, MagicMock

import pytest
from claude_agent_sdk import ResultMessage
from opencode import types as oc

from AgentCenter import AgentResult, AgentSDKCenter, AgentStatus

# 类和模块同名，从 sys.modules 里取模块才能替换里面的 SDK 入口
module = sys.modules[AgentSDKCenter.__module__]


async def stream(items):
    for item in items:
        yield item


def context(value):
    """返回 async with 时得到 value 的对象"""
    cm = MagicMock()
    cm.__aenter__ = AsyncMock(return_value=value)
    cm.__aexit__ = AsyncMock(return_value=False)
    return cm


@pytest.fixture
def sdk():
    return AgentSDKCenter(MagicMock(name="log_producer"))


def summary(result):
    return result.status.value, result.success, result.error and result.error.code.value


# ---------- AgentResult ----------

def test_success_follows_status():
    result = AgentResult(agent="claude", question="q")
    assert (result.status, result.success) == ("failed", False)
    result.status = AgentStatus.SUCCEEDED
    assert result.model_dump(mode="json")["success"] is True


# ---------- Claude ----------

def run_claude(sdk, monkeypatch, *messages):
    monkeypatch.setattr(module, "query", lambda **kwargs: stream(messages))
    return asyncio.run(sdk.ClaudeAgentRun("q"))


def claude_message(**kwargs):
    return ResultMessage(**{
        "subtype": "success", "duration_ms": 1, "duration_api_ms": 1, "is_error": False,
        "num_turns": 1, "session_id": "s1", **kwargs,
    })


def test_claude_success(sdk, monkeypatch):
    result = run_claude(sdk, monkeypatch, claude_message(result="ok", usage={
        "input_tokens": 10, "cache_read_input_tokens": 100, "cache_creation_input_tokens": 5, "output_tokens": 7,
    }))
    assert summary(result) == ("succeeded", True, None)
    assert (result.answer, result.session_id) == ("ok", "s1")
    assert result.duration_ms is not None
    assert result.usage.model_dump() == {"input_tokens": 115, "output_tokens": 7, "cached_tokens": 100}


def test_claude_error(sdk, monkeypatch):
    result = run_claude(sdk, monkeypatch, claude_message(is_error=True, errors=["boom"]))
    assert summary(result) == ("failed", False, "agent_error")
    assert (result.error.message, result.usage) == ("boom", None)


def test_no_end_event_is_no_result(sdk, monkeypatch):
    assert summary(run_claude(sdk, monkeypatch)) == ("failed", False, "no_result")


# ---------- Codex ----------

def run_codex(sdk, monkeypatch, *events):
    turn = MagicMock()
    turn.stream = lambda: stream(events)
    thread = NS(id="t1", turn=AsyncMock(return_value=turn))
    codex = NS(thread_start=AsyncMock(return_value=thread))
    monkeypatch.setattr(module, "AsyncCodex", lambda: context(codex))
    return asyncio.run(sdk.ChatAgentRun("q"))


def turn_completed(status, error=None):
    return NS(method="turn/completed", payload=NS(turn=NS(status=NS(value=status), error=error)))


def test_codex_success(sdk, monkeypatch):
    def usage(i, o, c):
        total = NS(input_tokens=i, output_tokens=o, cached_input_tokens=c)
        return NS(method="thread/tokenUsage/updated", payload=NS(token_usage=NS(total=total)))

    # total 本身是累计值，取最后一次，不能相加
    result = run_codex(sdk, monkeypatch, usage(10, 1, 4), usage(30, 3, 20), turn_completed("completed"))
    assert summary(result) == ("succeeded", True, None)
    assert result.session_id == "t1"
    assert result.usage.model_dump() == {"input_tokens": 30, "output_tokens": 3, "cached_tokens": 20}


@pytest.mark.parametrize("status, error, expected, message", [
    ("failed", NS(message="boom"), ("failed", False, "agent_error"), "boom"),
    ("interrupted", None, ("interrupted", False, "interrupted"), "interrupted"),
])
def test_codex_not_completed(sdk, monkeypatch, status, error, expected, message):
    result = run_codex(sdk, monkeypatch, turn_completed(status, error))
    assert summary(result) == expected
    assert result.error.message == message


# ---------- OpenCode ----------

def oc_event(cls, **data):
    event = MagicMock(spec=cls)     # spec 让 isinstance 判断成立
    event.data = NS(**data)
    event.model_dump = lambda **kwargs: {}
    return event


def run_opencode(sdk, monkeypatch, *events):
    client = MagicMock()
    client.session.create = AsyncMock(return_value=NS(id="ses_1"))
    client.session.prompt = AsyncMock()
    client.events.for_session.return_value = context(stream(events))
    server = NS(client=lambda: context(client))
    monkeypatch.setattr(module, "AsyncOpencodeServer", lambda **kwargs: context(server))
    return asyncio.run(sdk.OpenAgentRun("q"))


def step_ended():
    tokens = NS(input=10.0, output=2.0, reasoning=1.0, cache=NS(read=5.0, write=3.0))
    return oc_event(oc.SessionStepEndedEvent, tokens=tokens)


def test_opencode_success_after_retry(sdk, monkeypatch):
    result = run_opencode(
        sdk, monkeypatch,
        oc_event(oc.SessionStepFailedEvent, error=NS(message="重试前的错误")),
        step_ended(),
        oc_event(oc.SessionTextDeltaEvent, assistant_message_id="m1", delta="你"),
        oc_event(oc.SessionTextDeltaEvent, assistant_message_id="m1", delta="好"),
        step_ended(),
        oc_event(oc.SessionExecutionSucceededEvent),
    )
    assert summary(result) == ("succeeded", True, None)
    assert (result.answer, result.session_id) == ("你好", "ses_1")
    # 两步用量累加
    assert result.usage.model_dump() == {"input_tokens": 36, "output_tokens": 6, "cached_tokens": 10}


@pytest.mark.parametrize("cls, data, expected, message", [
    (oc.SessionExecutionFailedEvent, {"error": NS(message="boom")}, ("failed", False, "agent_error"), "boom"),
    (oc.SessionExecutionInterruptedEvent, {"reason": "user"}, ("interrupted", False, "interrupted"), "任务被中断：user"),
    (oc.PermissionAskedEvent, {"action": "edit", "resources": ["a.py", "b.py"]},
     ("permission_required", False, "permission_required"), "需要授权：edit a.py, b.py"),
])
def test_opencode_not_succeeded(sdk, monkeypatch, cls, data, expected, message):
    result = run_opencode(sdk, monkeypatch, oc_event(cls, **data))
    assert summary(result) == expected
    assert result.error.message == message
