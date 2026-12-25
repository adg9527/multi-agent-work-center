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

async def ClaudeAgentRun(question:str,TopicLogChannel):
    TopicLogChannel.CreateConnection()
    WorkSpacePath = r"D:\project\Automatic task processing platform\Multiagentworkcenter\AgentCenter"
    options = ClaudeAgentOptions(
        cwd=WorkSpacePath,
        allowed_tools=["Read", "Glob", "Grep", "Edit", "Write"],
        model="claude-sonnet-5-6",
    )

    async for message in query(prompt=question,options=options):
        if isinstance(message, AssistantMessage):
            for content in message.content:

                TopicLogChannel.PublishLog(f"ClaudeAgent->Processing content: {content}")

                if isinstance(content, TextBlock):
                    print(content.text, flush=True)
                elif isinstance(content, ToolUseBlock):
                    print("\n[执行项开始]", content.name)
                    print(content.input)
                    print("\n[执行项结束]")

if __name__ == "__main__":
    question = r"只检查AgentCenter\ClaudeCodeAgent\main目录下的代码，找出明显的问题并给出修复建议。"
    LogTopicProducer = AgentLogProducer('log_queue','log_queue')
    asyncio.run(ClaudeAgentRun(question, LogTopicProducer.CreateConnection()))