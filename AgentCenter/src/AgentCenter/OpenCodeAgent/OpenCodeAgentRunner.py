from opencode.types import (
    SessionIdleEvent, 
    SessionTextDeltaEvent, 
    SessionToolCalledEvent,
    SessionToolFailedEvent, 
    SessionStepFailedEvent,
    SessionToolSuccessEvent,
    SessionStepStreamedEvent,
    SessionToolInputEndedEvent,
    SessionInstructionsUpdatedEvent,
    SessionStepStartedEvent,
    SessionStepFirstTokenEvent,
    SessionStepEndedEvent,
    SessionReasoningStartedEvent,
    SessionReasoningDeltaEvent,
    SessionReasoningEndedEvent,
    SessionToolInputStartedEvent,
    SessionToolProgressEvent,
    SessionUsageUpdatedEvent,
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
                        print()
                        print("SessionTextDeltaEvent----->",event)
                        print()
                    elif isinstance(event, SessionToolCalledEvent):
                        print()
                        print("SessionToolCalledEvent----->",event)
                        print()
                    elif isinstance(event, SessionToolFailedEvent):
                        print()
                        print("SessionToolFailedEvent----->",event)
                        print()
                    elif isinstance(event, SessionStepFailedEvent):
                        print()
                        print("SessionStepFailedEvent----->",event)
                        print()
                        break
                    elif isinstance(event, SessionIdleEvent):
                        print()
                        print("SessionIdleEvent----->",event)
                        print()
                        break
                    elif isinstance(event, SessionToolSuccessEvent):
                        print()
                        print("SessionToolSuccessEvent----->",event)
                        print()
                    elif isinstance(event, SessionStepStreamedEvent):
                        print()
                        print("SessionStepStreamedEvent----->",event)
                        print()
                        
                    elif isinstance(event, SessionToolInputEndedEvent):
                        print()
                        print("SessionToolInputEndedEvent----->",event)
                        print()
                    elif isinstance(event, SessionToolInputStartedEvent):
                        print()
                        print("SessionToolInputStartedEvent----->",event)
                        print()
                    elif isinstance(event, SessionToolProgressEvent):
                        print()
                        print("SessionToolProgressEvent----->",event)
                        print()
                    elif isinstance(event, SessionInstructionsUpdatedEvent):
                        print()
                        print("SessionInstructionsUpdatedEvent----->",event)
                        print()
                    elif isinstance(event, SessionStepStartedEvent):
                        print()
                        print("SessionStepStartedEvent----->",event)
                        print()
                    elif isinstance(event, SessionStepFirstTokenEvent):
                        print()
                        print("SessionStepFirstTokenEvent----->",event)
                        print()
                    elif isinstance(event, SessionStepEndedEvent):
                        print()
                        print("SessionStepEndedEvent----->",event)
                        print()
                    elif isinstance(event, SessionReasoningStartedEvent):
                        print()
                        print("SessionReasoningStartedEvent----->",event)
                        print()
                    elif isinstance(event, SessionReasoningDeltaEvent):
                        print()
                        print("SessionReasoningDeltaEvent----->",event.data.delta)
                        print()
                    elif isinstance(event, SessionReasoningEndedEvent):
                        print()
                        print("SessionReasoningEndedEvent----->",event)
                        print()
                    elif isinstance(event, SessionUsageUpdatedEvent):
                        print()
                        print("SessionUsageUpdatedEvent----->",event)
                        print()
                    else:
                        print()
                        print("Unknown event type----->",event)
                        print()
                    # print()
                    # print("Event received:", event)
                    # print()
                # async for event in events:
                #     if isinstance(event, SessionTextDeltaEvent):
                #         print(event.data.delta, end="", flush=True)

                #     elif isinstance(event, SessionToolCalledEvent):
                #         print("\n[执行项开始]", event.data.id)
                #         print(event.data.input)

                #     elif isinstance(event, SessionToolFailedEvent):
                #         print("\n[执行项失败]", event.data.error)

                #     elif isinstance(event, SessionStepFailedEvent):
                #         print("\n[任务失败]", event.data.error)
                #         break

                #     elif isinstance(event, SessionIdleEvent):
                #         print("\n[任务结束]")
                #         break

if __name__ =="__main__":
    question = "只检查D:\project\Automatictaskprocessingplatform\Multiagentworkcenter\AgentCenter目录下的 Python 代码"
    # 整体超时 10 分钟，超时后取消任务并退出，避免一直挂着
    asyncio.run(asyncio.wait_for(OpenAgentRun(question), timeout=600))