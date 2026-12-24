"""AgentWorkCenter（AgentDispatcher.py）单元测试。

不调用真实的 Claude / Codex / OpenCode：每个用例把 agents 字典里的
函数换成假的协程函数，只验证分发逻辑。
"""

import inspect

import pytest

from AgentCenter import AgentWorkCenter, ChatAgentRun, ClaudeAgentRun, OpenAgentRun


@pytest.fixture
def center():
    """把三个真实代理换成会记录调用的假代理。"""
    work_center = AgentWorkCenter()
    work_center.calls = []

    def make_fake(name):
        async def fake(question):
            work_center.calls.append((name, question))

        return fake

    for name in list(work_center.agents):
        work_center.agents[name] = make_fake(name)
    return work_center


def test_registers_the_three_agents():
    assert AgentWorkCenter().agents == {
        "codex": ChatAgentRun,
        "claude": ClaudeAgentRun,
        "opencode": OpenAgentRun,
    }


@pytest.mark.parametrize("runner", [ClaudeAgentRun, ChatAgentRun, OpenAgentRun])
def test_runners_are_coroutine_functions(runner):
    # run_agent 用 asyncio.run 执行它们，所以必须是 async def
    assert inspect.iscoroutinefunction(runner)


@pytest.mark.parametrize("agent_name", ["codex", "claude", "opencode"])
def test_run_agent_runs_only_the_selected_agent(center, agent_name):
    center.run_agent(agent_name, "检查当前项目代码问题")

    assert center.calls == [(agent_name, "检查当前项目代码问题")]


def test_run_agent_unknown_name_prints_error_and_runs_nothing(center, capsys):
    center.run_agent("gpt", "hello")

    assert "无效参数" in capsys.readouterr().out
    assert center.calls == []


def test_run_agent_is_synchronous_and_returns_none(center):
    # run_agent 内部已经 asyncio.run 过；调用方不能再套一层 asyncio.run
    assert center.run_agent("claude", "hello") is None


def test_run_agent_propagates_agent_errors(center):
    async def broken(question):
        raise RuntimeError("agent crashed")

    center.agents["claude"] = broken

    with pytest.raises(RuntimeError, match="agent crashed"):
        center.run_agent("claude", "hello")
