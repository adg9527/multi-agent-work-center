import asyncio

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

from MessageCenter import AgentLogProducer

async def OpenAgentRun(question:str,topicChannel):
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

                    producer.PublishLog(f"OpenCodeAgent->Processing event: {event}")

                    if isinstance(event, SessionReasoningDeltaEvent):
                        print(event.data.delta)
                    elif isinstance(event, (
                        SessionTextDeltaEvent,
                        SessionToolCalledEvent,
                        SessionToolFailedEvent,
                        SessionStepFailedEvent,
                        SessionIdleEvent,
                        SessionToolSuccessEvent,
                        SessionStepStreamedEvent,
                        SessionToolInputEndedEvent,
                        SessionToolInputStartedEvent,
                        SessionToolProgressEvent,
                        SessionInstructionsUpdatedEvent,
                        SessionStepStartedEvent,
                        SessionStepFirstTokenEvent,
                        SessionStepEndedEvent,
                        SessionReasoningStartedEvent,
                        SessionReasoningEndedEvent,
                        SessionUsageUpdatedEvent,
                    )):
                        event_info = {
                            "event_name": type(event).__name__,
                            **event.model_dump(mode="json"),
                        }
                        # print()
                        # print(f"{event_info['event_name']}----->", event_info)
                        # print()
                        # 步骤失败或会话空闲：结束事件循环
                        if isinstance(event, (SessionStepFailedEvent, SessionIdleEvent)):
                            break
                    else:
                        print("Unknown event type----->",event)

if __name__ =="__main__":
    question = r"只检查D:\project\Automatictaskprocessingplatform\Multiagentworkcenter\AgentCenter目录下的 Python 代码"
    # 整体超时 10 分钟，超时后取消任务并退出，避免一直挂着
    producer = AgentLogProducer()
    asyncio.run(OpenAgentRun(question, producer.CreateConnection()))
    # asyncio.run(asyncio.wait_for(OpenAgentRun(question), timeout=600))