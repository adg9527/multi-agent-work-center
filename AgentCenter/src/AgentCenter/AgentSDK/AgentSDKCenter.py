import asyncio
import logging
import time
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

from .AgentResult import AgentError, AgentErrorCode, AgentResult, AgentStatus, AgentUsage

logger = logging.getLogger(__name__)

# 单个任务的最长执行时间（秒）。要小于 RabbitMQ 默认 30 分钟的确认超时，否则任务会回到队列重复执行
DEFAULT_TIMEOUT = 25 * 60

# 默认工作目录：仓库里的 AgentCenter 目录，按本文件位置计算，换电脑或换目录都能用
# parents: [0]=AgentSDK [1]=AgentCenter（包） [2]=src [3]=AgentCenter
DEFAULT_WORKSPACE = str(Path(__file__).resolve().parents[3])

class AgentSDKCenter:
    def __init__(
            self,
            channel,
            WorkSpacePath: str = DEFAULT_WORKSPACE,
            on_event=None,
            timeout: float | None = DEFAULT_TIMEOUT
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

        self.WorkSpacePath = WorkSpacePath

        self.channel = channel
        self._log_failed = False

        # 超时后取消任务并返回 timeout 错误；None 表示不限时
        self.timeout = timeout

        # 可选回调 on_event(类型, 内容)，类型为 text / reasoning / tool；用于实时输出
        # 回调里抛异常会中止正在运行的 Agent
        self.on_event = on_event

        # 名称到运行方法的映射，run_agent 按名称分发
        self.agents = {
            "codex": self.ChatAgentRun,
            "claude": self.ClaudeAgentRun,
            "opencode": self.OpenAgentRun
        }

    def run_agent(self, agent_name, question):
        if agent_name in self.agents:
            self._log_failed = False
            return asyncio.run(self._run_with_timeout(agent_name, question))
        else:
            print("无效参数")
            return AgentResult(
                agent=agent_name,
                question=question,
                error=AgentError(code=AgentErrorCode.INVALID_AGENT, message=f"未知的 Agent：{agent_name}"),
            )

    async def _run_with_timeout(self, agent_name, question):
        started = time.monotonic()
        timer = asyncio.timeout(self.timeout)
        try:
            async with timer:
                return await self.agents[agent_name](question)
        except TimeoutError:
            if not timer.expired():     # Agent 自己抛出的超时，不是这里触发的
                raise
            return self._finish(AgentResult(
                agent=agent_name,
                question=question,
                error=AgentError(code=AgentErrorCode.TIMEOUT, message=f"执行超过 {self.timeout} 秒，已取消"),
            ), started)

    def _log(self, message: str):
        """发布 Agent 日志。日志只是辅助，发不出去时告警一次，不影响任务执行"""
        if self._log_failed:
            return
        try:
            self.channel.PublishLog(message)
        except Exception:
            self._log_failed = True     # 本次任务不再尝试，避免每个事件都等一次连接超时
            logger.warning("Agent 日志发布失败，本次任务不再发送日志", exc_info=True)
            try:
                self.channel.CloseConnection()      # 丢弃坏连接，下次任务重新连接
            except Exception:
                logger.debug("关闭日志连接失败", exc_info=True)

    @staticmethod
    def _finish(agent_result: AgentResult, started: float) -> AgentResult:
        """三个 Agent 返回前的统一收尾：补上耗时，以及没收到结束事件时的错误"""
        agent_result.duration_ms = int((time.monotonic() - started) * 1000)
        if not agent_result.success and agent_result.error is None:
            agent_result.error = AgentError(code=AgentErrorCode.NO_RESULT, message="没有收到任务结束事件")
        return agent_result

    def _emit(self, event_type: str, content: str):
        if self.on_event is not None:
            self.on_event(event_type, content)

    async def ClaudeAgentRun(self, question:str) -> AgentResult:
        started = time.monotonic()
        agent_result = AgentResult(agent="claude", question=question)
        options = ClaudeAgentOptions(
            cwd=self.WorkSpacePath,
            allowed_tools=["Read", "Glob", "Grep", "Edit", "Write"],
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

                    self._log(f"ClaudeAgent->Processing content: {content}")
                    if isinstance(content, ToolUseBlock):
                        self._emit("tool", content.name)

                    # if isinstance(content, TextBlock):
                    #     print(content.text, flush=True)
                    # elif isinstance(content, ToolUseBlock):
                    #     print("\n[执行项开始]", content.name)
                    #     print(content.input)
                    #     print("\n[执行项结束]")

            elif isinstance(message, ResultMessage):    # 任务结束
                agent_result.session_id = message.session_id
                if message.usage:
                    # Claude 的 input_tokens 不含缓存，这里加上缓存读取和写入
                    cached = message.usage.get("cache_read_input_tokens") or 0
                    agent_result.usage = AgentUsage(
                        input_tokens=(message.usage.get("input_tokens") or 0) + cached
                        + (message.usage.get("cache_creation_input_tokens") or 0),
                        output_tokens=message.usage.get("output_tokens") or 0,
                        cached_tokens=cached,
                    )
                if message.is_error:
                    agent_result.status = AgentStatus.FAILED
                    agent_result.error = AgentError(
                        code=AgentErrorCode.AGENT_ERROR,
                        message="; ".join(message.errors or []) or message.result or message.subtype,
                    )
                else:
                    agent_result.status = AgentStatus.SUCCEEDED
                    agent_result.answer = message.result or ""

        return self._finish(agent_result, started)

    async def ChatAgentRun(self,question: str) -> AgentResult:
        started = time.monotonic()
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

            agent_result.session_id = thread.id

            result = await thread.turn(question)

            async for event in result.stream():
                event_type = event.method
                payload = event.payload

                self._log(f"Codex->Processing event:[{event_type}] {payload}")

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
                    turn_status = turn.status.value
                    message = turn.error.message if turn.error else turn_status
                    if turn_status == "completed":
                        agent_result.status = AgentStatus.SUCCEEDED
                    elif turn_status == "interrupted":
                        agent_result.status = AgentStatus.INTERRUPTED
                        agent_result.error = AgentError(code=AgentErrorCode.INTERRUPTED, message=message)
                    else:
                        agent_result.error = AgentError(code=AgentErrorCode.AGENT_ERROR, message=message)

                elif event_type == "thread/tokenUsage/updated":
                    # 每次任务都新建 thread，所以 total 就是本次任务的累计用量；input_tokens 已含缓存
                    total = payload.token_usage.total
                    agent_result.usage = AgentUsage(
                        input_tokens=total.input_tokens,
                        output_tokens=total.output_tokens,
                        cached_tokens=total.cached_input_tokens,
                    )

                elif event_type not in self.EVENT_LABELS:
                    logger.debug("未知的 Codex 事件：%s %s", event_type, payload)

        return self._finish(agent_result, started)

    async def OpenAgentRun(self,question:str) -> AgentResult:
        started = time.monotonic()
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

                agent_result.session_id = session.id

                async with client.events.for_session(session.id) as events:
                    await client.session.prompt(
                        session.id,
                        text=question
                    )
                    async for event in events:

                        self._log(f"OpenCodeAgent->Processing event: {event}")

                        if isinstance(event, SessionReasoningDeltaEvent):
                            self._emit("reasoning", event.data.delta)

                        # 任务结束以 session.execution.* 为准，收不到 SessionIdleEvent
                        elif isinstance(event, (SessionExecutionSucceededEvent, SessionIdleEvent)):
                            agent_result.status = AgentStatus.SUCCEEDED
                            agent_result.error = None       # 中途失败但重试成功的，不算失败
                            break
                        elif isinstance(event, SessionExecutionFailedEvent):
                            agent_result.error = AgentError(
                                code=AgentErrorCode.AGENT_ERROR, message=event.data.error.message
                            )
                            break
                        elif isinstance(event, SessionExecutionInterruptedEvent):
                            agent_result.status = AgentStatus.INTERRUPTED
                            agent_result.error = AgentError(
                                code=AgentErrorCode.INTERRUPTED, message=f"任务被中断：{event.data.reason}"
                            )
                            break
                        elif isinstance(event, PermissionAskedEvent):
                            # 没有人能在队列里点确认，继续等会一直卡住
                            agent_result.status = AgentStatus.PERMISSION_REQUIRED
                            agent_result.error = AgentError(
                                code=AgentErrorCode.PERMISSION_REQUIRED,
                                message=f"需要授权：{event.data.action} {', '.join(event.data.resources)}",
                            )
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
                                agent_result.error = AgentError(
                                    code=AgentErrorCode.AGENT_ERROR, message=event.data.error.message
                                )
                            elif isinstance(event, SessionStepEndedEvent):
                                # 每步各报一次用量，逐步累加；缓存和推理是单独计数的，分别并入输入和输出
                                tokens = event.data.tokens
                                usage = agent_result.usage or AgentUsage()
                                usage.input_tokens += int(tokens.input + tokens.cache.read + tokens.cache.write)
                                usage.output_tokens += int(tokens.output + tokens.reasoning)
                                usage.cached_tokens += int(tokens.cache.read)
                                agent_result.usage = usage
                        # else:
                        #     print("Unknown event type----->",event)

        return self._finish(agent_result, started)


async def main():
    """把 agent-worker 注册到 Nacos，并保持运行"""
    # 只有注册服务时才需要 Nacos，放在这里避免导入 AgentCenter 就依赖它
    from Nacos import NacosRegistrClient

    client = NacosRegistrClient()
    await client.connect()
    try:
        result = await client.registerService(
            serviceName="agent-worker",
            ip="192.168.79.100",
            port=8080
        )
        print(result)
        await asyncio.Event().wait()
    finally:
        await client.close()

if __name__ == "__main__":
    asyncio.run(main())
