from opencode.types import (
    SessionIdleEvent, SessionTextDeltaEvent, SessionToolCalledEvent,
    SessionToolFailedEvent, SessionStepFailedEvent,
    SessionExecutionSucceededEvent,
    SessionExecutionFailedEvent,
    SessionExecutionInterruptedEvent,
    PermissionAskedEvent,
)
from opencode import AsyncOpencodeServer
import asyncio
from pathlib import Path

async def test_run(question:str):
    WorkSpacePath = str(Path(__file__).resolve().parents[1])     # 仓库里的 AgentCenter 目录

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

                    elif isinstance(event, (
                        SessionIdleEvent, SessionExecutionSucceededEvent, SessionExecutionFailedEvent,
                        SessionExecutionInterruptedEvent, PermissionAskedEvent,
                    )):
                        print("\n[任务结束]", type(event).__name__)
                        break

if __name__ =="__main__":
    question = "检查当前项目的 Python 代码"
    asyncio.run(test_run(question))