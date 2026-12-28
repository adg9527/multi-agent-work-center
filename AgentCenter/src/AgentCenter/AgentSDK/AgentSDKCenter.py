import asyncio
from pathlib import Path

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
    ThinkingBlock,
    StreamEvent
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
    SessionExecutionSucceededEvent,
    SessionExecutionFailedEvent,
    SessionExecutionInterruptedEvent,
    PermissionAskedEvent,
)
from opencode import AsyncOpencodeServer

from pydantic import BaseModel

# 默认工作目录：仓库里的 AgentCenter 目录，按本文件位置计算，换电脑或换目录都能用
# parents: [0]=AgentSDK [1]=AgentCenter（包） [2]=src [3]=AgentCenter
DEFAULT_WORKSPACE = str(Path(__file__).resolve().parents[3])

class AgentResult(BaseModel):
    """三个 Agent 统一的返回值；转 JSON 用 result.model_dump_json()"""
    agent: str                  # codex / claude / opencode
    question: str
    success: bool = False       # 没有收到正常结束的事件时保持 False
    answer: str = ""            # Agent 的最终回复
    error: str | None = None    # 失败原因

class AgentSDKCenter:
    def __init__(
            self,
            channel,
            WorkSpacePath: str = DEFAULT_WORKSPACE,
            on_event=None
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

        # 可选回调 on_event(类型, 内容)，类型为 text / reasoning / tool；用于实时输出
        # 回调里抛异常会中止正在运行的 Agent
        self.on_event = on_event

    def _emit(self, event_type: str, content: str):
        if self.on_event is not None:
            self.on_event(event_type, content)

    async def ClaudeAgentRun(self, question:str) -> AgentResult:
        agent_result = AgentResult(agent="claude", question=question)
        options = ClaudeAgentOptions(
            cwd=self.WorkSpacePath,
            allowed_tools=["Read", "Glob", "Grep", "Edit", "Write"],
            model="claude-sonnet-5-6",
            include_partial_messages=self.on_event is not None,     # 需要实时输出时才要增量
        )

        async for message in query(prompt=question,options=options):
            if isinstance(message, StreamEvent):
                delta = message.event.get("delta") or {}
                if delta.get("type") == "text_delta":
                    self._emit("text", delta["text"])
                elif delta.get("type") == "thinking_delta":
                    self._emit("reasoning", delta["thinking"])

            elif isinstance(message, AssistantMessage):
                for content in message.content:

                    self.channel.PublishLog(f"ClaudeAgent->Processing content: {content}")
                    if isinstance(content, ToolUseBlock):
                        self._emit("tool", content.name)

                    # if isinstance(content, TextBlock):
                    #     print(content.text, flush=True)
                    # elif isinstance(content, ToolUseBlock):
                    #     print("\n[执行项开始]", content.name)
                    #     print(content.input)
                    #     print("\n[执行项结束]")

            elif isinstance(message, ResultMessage):    # 任务结束
                agent_result.success = not message.is_error
                if message.is_error:
                    agent_result.error = "; ".join(message.errors or []) or message.result or message.subtype
                else:
                    agent_result.answer = message.result or ""

        return agent_result

    async def ChatAgentRun(self,question: str) -> AgentResult:
        agent_result = AgentResult(agent="codex", question=question)
        async with AsyncCodex() as codex:
            thread = await codex.thread_start(
                cwd=self.WorkSpacePath,
                sandbox=Sandbox.workspace_write,
                model="gpt-6-luna",
                config={
                    "model_reasoning_effort": "medium"
                }
            )

            result = await thread.turn(question)

            async for event in result.stream():
                event_type = event.method
                payload = event.payload

                self.channel.PublishLog(f"Codex->Processing event:[{event_type}] {payload}")

                if event_type == "item/agentMessage/delta":
                    self._emit("text", payload.delta)

                elif event_type in ("item/reasoning/textDelta", "item/reasoning/summaryTextDelta"):
                    self._emit("reasoning", payload.delta)

                elif event_type == "item/started":
                    item = payload.item.root
                    if isinstance(item, CommandExecutionThreadItem):
                        self._emit("tool", item.command)
                    elif isinstance(item, McpToolCallThreadItem):
                        self._emit("tool", f"{item.server}.{item.tool}")

                elif event_type == "item/completed":
                    item = payload.item.root
                    if isinstance(item, AgentMessageThreadItem):        # AI 的回复
                        # print(item.text)
                        agent_result.answer = item.text     # 可能有多条，保留最后一条

                    # elif isinstance(item, CommandExecutionThreadItem):  # 执行命令
                    #     print(item.command, "退出码:", item.exit_code)
                    #     print(item.aggregated_output)

                    # elif isinstance(item, McpToolCallThreadItem):       # 调用 MCP 工具
                    #     print(item.server, item.arguments)
                    #     print(item.result, item.error)

                elif event_type == "turn/completed":        # 任务结束
                    turn = payload.turn
                    agent_result.success = turn.status.value == "completed"
                    if not agent_result.success:
                        agent_result.error = turn.error.message if turn.error else turn.status.value

                elif event_type in self.EVENT_LABELS:
                    label = self.EVENT_LABELS[event_type]

                else:
                    print("[未知事件]", event_type, payload)

        return agent_result

    async def OpenAgentRun(self,question:str) -> AgentResult:
        agent_result = AgentResult(agent="opencode", question=question)
        answer_message_id = None
        # 不传 model 时 OpenCode 会用它自己的默认模型
        model = {
            "provider_id": "opencode-go",
            "id": "deepseek-v4.1-flash",
            "variant": "max",       # 推理强度：low / high / max
        }

        async with AsyncOpencodeServer(cwd=self.WorkSpacePath) as server:
            async with server.client() as client:

                session = await client.session.create(
                    title="代码检查",
                    model=model
                )

                async with client.events.for_session(session.id) as events:
                    await client.session.prompt(
                        session.id,
                        text=question
                    )
                    async for event in events:

                        self.channel.PublishLog(f"OpenCodeAgent->Processing event: {event}")

                        if isinstance(event, SessionReasoningDeltaEvent):
                            self._emit("reasoning", event.data.delta)

                        # 任务结束以 session.execution.* 为准，收不到 SessionIdleEvent
                        elif isinstance(event, (SessionExecutionSucceededEvent, SessionIdleEvent)):
                            agent_result.success = True
                            agent_result.error = None       # 中途失败但重试成功的，不算失败
                            break
                        elif isinstance(event, SessionExecutionFailedEvent):
                            agent_result.error = event.data.error.message
                            break
                        elif isinstance(event, SessionExecutionInterruptedEvent):
                            agent_result.error = f"任务被中断：{event.data.reason}"
                            break
                        elif isinstance(event, PermissionAskedEvent):
                            # 没有人能在队列里点确认，继续等会一直卡住
                            agent_result.error = f"需要授权：{event.data.action} {event.data.resources}"
                            break

                        elif isinstance(event, (
                            SessionTextDeltaEvent,
                            SessionToolCalledEvent,
                            SessionToolFailedEvent,
                            SessionStepFailedEvent,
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
                            if isinstance(event, SessionTextDeltaEvent):
                                # 换了一条消息就重新拼接，只保留最后一条回复
                                if event.data.assistant_message_id != answer_message_id:
                                    answer_message_id = event.data.assistant_message_id
                                    agent_result.answer = ""
                                agent_result.answer += event.data.delta
                                self._emit("text", event.data.delta)
                            elif isinstance(event, SessionToolInputStartedEvent):
                                self._emit("tool", event.data.name)
                            elif isinstance(event, SessionStepFailedEvent):
                                # 单步失败可能会自动重试，先记下原因，不在这里结束
                                agent_result.error = event.data.error.message
                        # else:
                        #     print("Unknown event type----->",event)

        return agent_result
