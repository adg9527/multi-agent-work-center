"""AgentWorkCenter（AgentDispatcher.py）单元测试。

不调用真实的 Claude / Codex / OpenCode：每个用例把 agents 字典里的
函数换成假的协程函数，只验证分发逻辑。
"""

import inspect
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from AgentCenter import AgentSDKCenter, AgentWorkCenter


@pytest.fixture
def sdk():
    # channel 是日志生产者，换成 MagicMock 就不会连 RabbitMQ
    return AgentSDKCenter(MagicMock(name="log_producer"))


@pytest.fixture
def center(sdk):
    """把三个真实代理换成会记录调用的假代理。"""
    work_center = AgentWorkCenter(sdk)
    work_center.calls = []

    def make_fake(name):
        async def fake(question):
            work_center.calls.append((name, question))

        return fake

    for name in list(work_center.agents):
        work_center.agents[name] = make_fake(name)
    return work_center


def test_default_workspace_is_this_repo(sdk):
    # 本文件在 AgentCenter/Tests/ 下，默认工作目录应是同一个仓库里的 AgentCenter
    assert Path(sdk.WorkSpacePath) == Path(__file__).resolve().parents[1]


def test_registers_the_three_agents(sdk):
    assert AgentWorkCenter(sdk).agents == {
        "codex": sdk.ChatAgentRun,
        "claude": sdk.ClaudeAgentRun,
        "opencode": sdk.OpenAgentRun,
    }


@pytest.mark.parametrize("agent_name", ["codex", "claude", "opencode"])
def test_runners_match_how_run_agent_calls_them(sdk, agent_name):
    runner = AgentWorkCenter(sdk).agents[agent_name]

    # run_agent 用 asyncio.run 执行它们，所以必须是 async def，且只收 question 一个参数
    assert inspect.iscoroutinefunction(runner)
    inspect.signature(runner).bind("question")


@pytest.mark.parametrize("agent_name", ["codex", "claude", "opencode"])
def test_run_agent_runs_only_the_selected_agent(center, agent_name):
    center.run_agent(agent_name, "检查当前项目代码问题")

    assert center.calls == [(agent_name, "检查当前项目代码问题")]


def test_run_agent_unknown_name_prints_error_and_runs_nothing(center, capsys):
    center.run_agent("gpt", "hello")

    assert "无效参数" in capsys.readouterr().out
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
