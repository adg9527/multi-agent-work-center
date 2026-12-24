import asyncio

from AgentCenter import ClaudeAgentRun,ChatAgentRun,OpenAgentRun

from Nacos import NacosRegistrClient

class AgentWorkCenter():
    def __init__(self):
        self.agents = {
            "codex": ChatAgentRun,
            "claude": ClaudeAgentRun,
            "opencode": OpenAgentRun
        }

    def run_agent(self, agent_name, question):
        if agent_name in self.agents:
            asyncio.run(self.agents[agent_name](question))
        else:
            print("无效参数")



async def main():
    client = NacosRegistrClient()
    await client.connect()
    result = await client.registerService(
        serviceName="agent-worker",
        ip="127.0.0.1",
        port=8080
    )
    print(result)
    await asyncio.Event().wait()
    # await client.close()

if __name__ == "__main__":
    asyncio.run(main())