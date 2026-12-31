import asyncio
import sys
import logging
from pathlib import Path

from openai_codex import AsyncCodex, Sandbox
from openai_codex.generated.v2_all import (
    ThreadItem,
    AgentMessageThreadItem,
    CommandExecutionThreadItem,
    McpToolCallThreadItem,
)

from MessageCenter import AgentLogProducer

# 除 item/completed 外，其余已知事件统一在一个 elif 里处理
EVENT_LABELS = {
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


async def ChatAgentRun(question: str,topicChannel) -> str:
    WorkSpacePath = str(Path(__file__).resolve().parents[3])     # 仓库里的 AgentCenter 目录

    logging.basicConfig(level=logging.INFO)


    async with AsyncCodex() as codex:
        thread = await codex.thread_start(
            cwd=WorkSpacePath,
            sandbox=Sandbox.workspace_write,
            model="gpt-6.3-astra",
            config={
                "model_reasoning_effort": "medium"
            }
        )

        result = await thread.turn(question)

        async for event in result.stream():
            # print(event)
            event_type = event.method
            payload = event.payload

            topicChannel.PublishLog(f"Codex->Processing event:[{event_type}] {payload}")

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

            elif event_type in EVENT_LABELS:
                label = EVENT_LABELS[event_type]
                # if event_type in DELTA_EVENTS:
                #     # 增量事件不换行，连续输出
                #     print(f"[{label}] {event_type}", payload, end="", flush=True)
                # else:
                #     print(f"[{label}] {event_type}", payload)

            else:
                print("[未知事件]", event_type, payload)


if __name__ == "__main__":
    # 需要看命令输出和执行项详情时改成 logging.DEBUG
    question = "检查当前项目的 Python 代码，找出明显的问题"
    topicProducer = AgentLogProducer()
    try:
        asyncio.run(ChatAgentRun(question, topicProducer))
    finally:
        topicProducer.CloseConnection()
