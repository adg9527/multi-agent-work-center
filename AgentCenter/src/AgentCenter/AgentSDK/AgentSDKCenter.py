import asyncio

from claude_agent_sdk import (
    query,
    ClaudeAgentOptions,
    AssistantMessage,
    ResultMessage, 
    TextBlock, 
    ToolUseBlock, 
    UserMessage,SystemMessage, 
    RateLimitEvent,
    HookEventMessage,
    ThinkingBlock
)

from openai_codex import AsyncCodex, Sandbox
from openai_codex.generated.v2_all import (
    ThreadItem,
    AgentMessageThreadItem,
    CommandExecutionThreadItem,
    McpToolCallThreadItem,
)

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

class AgentSDKCenter:
    def __init__(
            self,
            channel,
            WorkSpacePath: str = r"D:\project\Automatic task processing platform\Multiagentworkcenter\AgentCenter"
            ):
        # 除 item/completed 外，其余已知事件统一在一个 elif 里处理
        self.EVENT_LABELS = {
            "turn/started": "任务开始",
            "turn/completed": "任务结束",
            "turn/moderationMetadata": "审核元数据",
            "hook/started": "钩子开始",
            "hook/completed": "钩子完成",
            "item/started": "执行项开始",
            "item/agentMessage/delta": "执行项消息增量",
            "item/commandExecution/outputDelta": "命令执行输出增量",
            "item/autoApprovalReview/started": "自动审批开始",
            "item/autoApprovalReview/completed": "自动审批完成",
            "thread/tokenUsage/updated": "Token 用量更新",
        }
        # 增量事件：打印时不换行
        DELTA_EVENTS = {"item/agentMessage/delta", "item/commandExecution/outputDelta"}

        self.WorkSpacePath = WorkSpacePath

        self.channel = channel
        
    async def ClaudeAgentRun(self, question:str):
        options = ClaudeAgentOptions(
            cwd=self.WorkSpacePath,
            allowed_tools=["Read", "Glob", "Grep", "Edit", "Write"],
            model="claude-sonnet-5-6",
        )

        async for message in query(prompt=question,options=options):
            if isinstance(message, AssistantMessage):
                for content in message.content:

                    self.channel.PublishLog(f"ClaudeAgent->Processing content: {content}")

                    if isinstance(content, TextBlock):
                        print(content.text, flush=True)
                    elif isinstance(content, ToolUseBlock):
                        print("\n[执行项开始]", content.name)
                        print(content.input)
                        print("\n[执行项结束]")

    async def ChatAgentRun(self,question: str) -> str:
        async with AsyncCodex() as codex:
            thread = await codex.thread_start(
                cwd=self.WorkSpacePath,
                sandbox=Sandbox.workspace_write,
                model="gpt-6.3-astra",
                config={
                    "model_reasoning_effort": "medium"
                }
            )

            result = await thread.turn(question)

            async for event in result.stream():
                event_type = event.method
                payload = event.payload

                self.channel.PublishLog(f"Codex->Processing event:[{event_type}] {payload}")

                if event_type == "item/completed":
                    item = payload.item.root
                    if isinstance(item, AgentMessageThreadItem):        # AI 的回复
                        print(item.text)

                    elif isinstance(item, CommandExecutionThreadItem):  # 执行命令
                        print(item.command, "退出码:", item.exit_code)
                        print(item.aggregated_output)

                    elif isinstance(item, McpToolCallThreadItem):       # 调用 MCP 工具
                        print(item.server, item.arguments)
                        print(item.result, item.error)

                elif event_type in self.EVENT_LABELS:
                    label = self.EVENT_LABELS[event_type]

                else:
                    print("[未知事件]", event_type, payload)

    async def OpenAgentRun(self,question:str):
        config = {
            "model":"opencode-go/deepseek-v4.1-flash",
            "model_reasoning_effort": "max"
        }

        async with AsyncOpencodeServer(cwd=self.WorkSpacePath) as server:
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

                        self.channel.PublishLog(f"OpenCodeAgent->Processing event: {event}")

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
                            if isinstance(event, (SessionStepFailedEvent, SessionIdleEvent)):
                                break
                        else:
                            print("Unknown event type----->",event)
                