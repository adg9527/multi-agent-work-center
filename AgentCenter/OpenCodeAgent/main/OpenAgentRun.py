from opencode.types import (
    SessionIdleEvent, SessionTextDeltaEvent, SessionToolCalledEvent,
    SessionToolFailedEvent, SessionStepFailedEvent,
)
from opencode import AsyncOpencodeServer
import asyncio

async def OpenAgentRun(question:str):
    WorkSpacePath = r"D:\project\Automatic task processing platform\Multiagentworkcenter\AgentCenter"
    config = {
        "model":"opencode-go/deepseek-v4.1-flash",
        "model_reasoning_effort": "max"
    }

    async with AsyncOpencodeServer(cwd=WorkSpacePath) as server:
        async with server.client() as client:

            session = await client.session.create(
                title="代码检查"
            )

            async with client.events.for_session(session.id) as events:
                await client.session.prompt(
                    session.id,
                    text=question
                )
                async for event in events:
                    if isinstance(event, SessionTextDeltaEvent):
                        print(event.data.delta, end="", flush=True)

                    elif isinstance(event, SessionToolCalledEvent):
                        print("\n[执行项开始]", event.data.id)
                        print(event.data.input)

                    elif isinstance(event, SessionToolFailedEvent):
                        print("\n[执行项失败]", event.data.error)

                    elif isinstance(event, SessionStepFailedEvent):
                        print("\n[任务失败]", event.data.error)

                    elif isinstance(event, SessionIdleEvent):
                        print("\n[任务结束]")
                        break

if __name__ =="__main__":
    question = "检查当前项目的 Python 代码"
    asyncio.run(OpenAgentRun(question))