# 这三个是手动运行的脚本，会调用真实的 Claude / Codex / OpenCode，
# 里面的 async def test_run(question) 不是 pytest 用例，不让 pytest 收集。
collect_ignore = [
    "AgentCenter/Tests/TestClaudeAgent.py",
    "AgentCenter/Tests/TestCodexAgent.py",
    "AgentCenter/Tests/TestOpenCodeAgent.py",
]
