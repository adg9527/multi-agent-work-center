from AgentCenter.ClaudeCodeAgent.main.ClaudeAgentoRun import ClaudeAgentRun as claude_run
from AgentCenter.OpenCodeAgent.main.OpenAgentRun import OpenAgentRun as open_run
from AgentCenter.ChatGPTAgent.main.ChatAgentRun import ChatAgentRun as chat_run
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