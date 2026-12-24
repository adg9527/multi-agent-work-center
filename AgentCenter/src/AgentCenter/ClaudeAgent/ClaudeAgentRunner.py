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

from MessageCenter.RabbitMQ.Producers import AgentLogProducer

async def ClaudeAgentRun(question:str):
    producer = AgentLogProducer()
    producer.CreateConnection()
    WorkSpacePath = r"D:\project\Automatic task processing platform\Multiagentworkcenter\AgentCenter"
    options = ClaudeAgentOptions(
        cwd=WorkSpacePath,
        allowed_tools=["Read", "Glob", "Grep", "Edit", "Write"],
        model="claude-sonnet-5-6",
    )

    async for message in query(prompt=question,options=options):
        # print()
        # print(message)
        # print()
        if isinstance(message, AssistantMessage):
            for content in message.content:

                producer.PublishLog(f"ClaudeAgent->Processing content: {content}")

                if isinstance(content, TextBlock):
                    print(content.text, flush=True)
                elif isinstance(content, ToolUseBlock):
                    print("\n[执行项开始]", content.name)
                    print(content.input)
                    print("\n[执行项结束]")
                # else:
                #     print("Unknown content type:", content)
        # if isinstance(message, AssistantMessage):
        #     print()
        #     print("AssistantMessage--->", message)
        #     print()
        # elif isinstance(message, ResultMessage):
        #     print()
        #     print("ResultMessage--->", message)
        #     print()
        # elif isinstance(message, TextBlock):
        #     print()
        #     print("TextBlock--->", message)
        #     print()
        # elif isinstance(message, ToolUseBlock):
        #     print()
        #     print("ToolUseBlock--->", message)
        #     print()
        #     print("ToolUseBlock--->", message)
        # elif isinstance(message, UserMessage):
        #     print()
        #     print("UserMessage--->", message)
        #     print()
        # elif isinstance(message, SystemMessage):  
        #     print()
        #     print("SystemMessage--->", message)
        #     print()
        # elif isinstance(message, RateLimitEvent):
        #     print()
        #     print("RateLimitEvent--->", message)
        #     print()
        # elif isinstance(message, HookEventMessage):
        #     print()
        #     print("HookEventMessage--->", message)
        #     print()
        # else:
        #     print()
        #     print("Unknown message type:", message)
        #     print()
        # if isinstance(message, AssistantMessage):
        #     for block in message.content:
        #         if isinstance(block, TextBlock):
        #             print(block.text, flush=True)

        #         elif isinstance(block, ToolUseBlock):
        #             print("\n[执行项开始]", block.name)
        #             print(block.input)

        # elif isinstance(message, ResultMessage):
        #     print("\n[任务结束]")
        #     print("状态：", "错误" if message.is_error else "完成")
        #     print("结果：", message.result)

if __name__ == "__main__":
    question = r"只检查AgentCenter\ClaudeCodeAgent\main目录下的代码，找出明显的问题并给出修复建议。"
    asyncio.run(ClaudeAgentRun(question))