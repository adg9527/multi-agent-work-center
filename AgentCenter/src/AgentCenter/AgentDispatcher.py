import asyncio

from .AgentSDK.AgentSDKCenter import AgentSDKCenter
from Nacos import NacosRegistrClient
from MessageCenter.RabbitMQ.Producers import AgentLogProducer

class AgentWorkCenter():
    def __init__(self,agentSDKCenter):
        self.agents = {
            "codex": agentSDKCenter.ChatAgentRun,
            "claude": agentSDKCenter.ClaudeAgentRun,
            "opencode": agentSDKCenter.OpenAgentRun
        }

    def run_agent(self, agent_name, question):
        if agent_name in self.agents:
            return asyncio.run(self.agents[agent_name](question))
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
    producer = AgentLogProducer()
    agentSDKCenter = AgentSDKCenter(producer.CreateConnection())  # Replace 'None' with your actual channel object
    asyncio.run(main())