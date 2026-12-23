from ChatGPTAgent.test.test_run import test_run as chat_run
from ClaudeCodeAgent.test.test_run import test_run as claude_run
from OpenCodeAgent.test.test_run import test_run as open_run
import asyncio

class AgentWorkCenter():
    def __init__(self):
        self.agents = {
            "codex": chat_run,
            "claude": claude_run,
            "opencode": open_run
        }

    def run_agent(self, agent_name, question):
        if agent_name in self.agents:
            asyncio.run(self.agents[agent_name](question))
        else:
            print("无效参数")

if __name__ == "__main__":
    agent_work_center = AgentWorkCenter()
    agent = input("请输入要运行的agent:\n")
    question = "检查当前项目代码问题"
    agent_work_center.run_agent(agent, question)
    # agent = input("请输入要运行的agent:\n")
    # question = "检查当前项目代码问题"
    # if agent == "codex":
    #     asyncio.run(chat_run(question))
    # elif agent == "claude":
    #     asyncio.run(claude_run(question))
    # elif agent == "opencode":
    #     asyncio.run(open_run(question))
    # else:
    #     print("无效参数")