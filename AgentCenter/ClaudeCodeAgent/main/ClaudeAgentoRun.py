from claude_agent_sdk import (
    query, ClaudeAgentOptions,
    AssistantMessage, ResultMessage, TextBlock, ToolUseBlock,
)
from functools import partial
import asyncio

async def ClaudeAgentRun(question:str):
    WorkSpacePath = r"D:\project\Automatic task processing platform\Multiagentworkcenter\AgentCenter"
    options = ClaudeAgentOptions(cwd=WorkSpacePath,allowed_tools=["Read", "Glob", "Grep", "Edit", "Write"],model="claude-sonnet-5-6")

    async for message in query(prompt=question,options=options):

        if isinstance(message, AssistantMessage):
            for block in message.content:
                if isinstance(block, TextBlock):
                    print(block.text, flush=True)

                elif isinstance(block, ToolUseBlock):
                    print("\n[执行项开始]", block.name)
                    print(block.input)

        elif isinstance(message, ResultMessage):
            print("\n[任务结束]")
            print("状态：", "错误" if message.is_error else "完成")
            print("结果：", message.result)

if __name__ == "__main__":
    question = "检查当前项目的 Python 代码，找出明显的问题并给出修复建议。"
    asyncio.run(ClaudeAgentRun(question))