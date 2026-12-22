from openai_codex import AsyncCodex, Sandbox
import asyncio
async def ChatAgentRun(question:str):
    WorkSpacePath = r"D:\project\Automatic task processing platform\Multiagentworkcenter\AgentCenter"

    async with AsyncCodex() as codex:
        thread = await codex.thread_start(
            cwd=WorkSpacePath,
            sandbox=Sandbox.workspace_write,
            model="gpt-6.3-astra",
            config={
                "model_reasoning_effort": "medium"
            }
        )

        result = await thread.turn(
            question
        )

        
        async for event in result.stream():

            event_type = event.method
            payload = event.payload

            if event_type == "turn/started":
                print("[任务开始]")

            elif event_type == "item/agentMessage/delta":
                print(payload.delta, end="", flush=True)

            elif event_type == "item/started":
                item = payload.item.root
                print("\n[执行项开始]", item.type)

            elif event_type == "item/commandExecution/outputDelta":
                print(payload.delta, end="", flush=True)

            elif event_type == "item/completed":
                item = payload.item.root
                print("\n[执行项完成]", item.type)
                print(item)

            elif event_type == "turn/completed":
                print("\n[任务结束]")
                print("状态：", payload.turn.status)
                print("错误：", payload.turn.error)

                # print(result.final_response)

if __name__ == "__main__":
    question = "检查当前项目的 Python 代码，找出明显的问题"
    asyncio.run(ChatAgentRun(question))