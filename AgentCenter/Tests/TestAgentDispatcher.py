"""AgentSDKCenter 按名称分发（run_agent）的单元测试。

不调用真实的 Claude / Codex / OpenCode：每个用例把 agents 字典里的
函数换成假的协程函数，只验证分发逻辑。
"""

import asyncio
import inspect
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from AgentCenter import AgentSDKCenter


@pytest.fixture
def sdk():
    # channel 是日志生产者，换成 MagicMock 就不会连 RabbitMQ
    return AgentSDKCenter(MagicMock(name="log_producer"))


@pytest.fixture
def center(sdk):
    """把三个真实代理换成会记录调用的假代理。"""
    sdk.calls = []

    def make_fake(name):
        async def fake(question):
            sdk.calls.append((name, question))

        return fake

    for name in list(sdk.agents):
        sdk.agents[name] = make_fake(name)
    return sdk


def test_default_workspace_is_this_repo(sdk):
    # 本文件在 AgentCenter/Tests/ 下，默认工作目录应是同一个仓库里的 AgentCenter
    assert Path(sdk.WorkSpacePath) == Path(__file__).resolve().parents[1]


def test_registers_the_three_agents(sdk):
    assert sdk.agents == {
        "codex": sdk.ChatAgentRun,
        "claude": sdk.ClaudeAgentRun,
        "opencode": sdk.OpenAgentRun,
    }


@pytest.mark.parametrize("agent_name", ["codex", "claude", "opencode"])
def test_runners_match_how_run_agent_calls_them(sdk, agent_name):
    runner = sdk.agents[agent_name]

    # run_agent 用 asyncio.run 执行它们，所以必须是 async def，且只收 question 一个参数
    assert inspect.iscoroutinefunction(runner)
    inspect.signature(runner).bind("question")


@pytest.mark.parametrize("agent_name", ["codex", "claude", "opencode"])
def test_run_agent_runs_only_the_selected_agent(center, agent_name):
    center.run_agent(agent_name, "检查当前项目代码问题")

    assert center.calls == [(agent_name, "检查当前项目代码问题")]


def test_run_agent_unknown_name_returns_error_and_runs_nothing(center, capsys):
    result = center.run_agent("gpt", "hello")

    assert "无效参数" in capsys.readouterr().out
    assert (result.status, result.error.code) == ("failed", "invalid_agent")
    assert center.calls == []


def test_run_agent_returns_the_agent_result(center):
    expected = object()

    async def fake(question):
        return expected

    center.agents["claude"] = fake

    # run_agent 内部已经 asyncio.run 过，直接拿到结果；调用方不能再套一层 asyncio.run
    assert center.run_agent("claude", "hello") is expected


def test_run_agent_propagates_agent_errors(center):
    async def broken(question):
        raise RuntimeError("agent crashed")

    center.agents["claude"] = broken

    with pytest.raises(RuntimeError, match="agent crashed"):
        center.run_agent("claude", "hello")


def test_timeout_cancels_agent_and_returns_error():
    sdk = AgentSDKCenter(MagicMock(), timeout=0.05)
    cancelled = []

    async def stuck(question):
        try:
            await asyncio.sleep(30)
        except asyncio.CancelledError:
            cancelled.append(True)
            raise

    sdk.agents["claude"] = stuck
    result = sdk.run_agent("claude", "hello")

    assert (result.status, result.error.code) == ("failed", "timeout")
    assert cancelled == [True]


def test_agents_own_timeout_error_is_not_swallowed(center):
    async def broken(question):
        raise TimeoutError("SDK 超时")

    center.agents["claude"] = broken

    with pytest.raises(TimeoutError, match="SDK 超时"):
        center.run_agent("claude", "hello")


def test_log_failure_does_not_stop_agent(sdk):
    sdk.channel.PublishLog.side_effect = ConnectionError("RabbitMQ 未启动")

    async def fake(question):
        sdk._log("a")
        sdk._log("b")
        return "done"

    sdk.agents["claude"] = fake

    assert sdk.run_agent("claude", "hello") == "done"
    sdk.channel.PublishLog.assert_called_once()     # 同一任务内不反复重试
    sdk.run_agent("claude", "hello")
    assert sdk.channel.PublishLog.call_count == 2   # 下一个任务会重新尝试
