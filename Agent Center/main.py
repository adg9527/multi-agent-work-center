from ChatGPTAgent.test.test_run import test_run as chat_run
from ClaudeCodeAgent.test.test_run import test_run as claude_run
from OpenCodeAgent.test.test_run import test_run as open_run
import asyncio

if __name__ == "__main__":
    agent = input("请输入要运行的agent:\n")
    question = "检查当前项目代码问题"
    if agent == "codex":
        asyncio.run(chat_run(question))
    elif agent == "claude":
        asyncio.run(claude_run(question))
    elif agent == "opencode":
        asyncio.run(open_run(question))
    else:
        print("无效参数")