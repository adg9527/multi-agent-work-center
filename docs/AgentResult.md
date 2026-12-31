# AI 回复统一格式：整合与使用说明

Claude、Codex、OpenCode 三个 Agent 的执行结果都统一成 `AgentResult`。代码直接调用、HTTP 流式接口和任务队列拿到的是同一种格式。

## 数据流向

```
Claude / Codex / OpenCode 各自的事件
        ↓  AgentSDKCenter 的三个 XxxAgentRun 方法负责转换
   AgentResult
        ↓  run_agent() 返回
   ├── 代码直接调用：得到 AgentResult 对象
   ├── POST /api/v1/agent/run：整个响应就是这个 JSON
   ├── POST /api/v1/agent/agent：流里每个事件都是这个格式，外加 type 和 content
   ├── POST /api/v1/mess/workconsumer：响应里的 result 字段
   └── ApplicationBootstrap.py：打印到控制台
```

## 返回格式

```json
{
  "agent": "claude",
  "question": "检查 main.py",
  "status": "succeeded",
  "answer": "没有发现明显问题",
  "error": null,
  "session_id": "s1",
  "duration_ms": 8200,
  "usage": {"input_tokens": 5200, "output_tokens": 310, "cached_tokens": 4100},
  "success": true
}
```

| 字段 | 说明 |
|---|---|
| `status` | 最终状态，见下表 |
| `success` | 由 `status` 得出，只读 |
| `answer` | Agent 的最终回复 |
| `error` | 成功时为 `null`，否则为 `{"code", "message"}`：`code` 给程序判断，`message` 给人看 |
| `session_id` | Agent 自己的会话 ID，可能为 `null` |
| `duration_ms` | 总耗时（毫秒），可能为 `null` |
| `usage` | token 用量，输入含缓存、输出含推理；Agent 没上报时为 `null` |

| `status` | `error.code` | 含义 |
|---|---|---|
| `running` | 无 | 运行中，只出现在流式接口的中间事件里 |
| `succeeded` | 无 | 正常完成 |
| `failed` | `agent_error` | Agent 或模型报告失败 |
| `failed` | `no_result` | 没有收到任务结束事件 |
| `failed` | `timeout` | 超过最长执行时间（默认 25 分钟），已取消 |
| `failed` | `invalid_agent` | Agent 名称无效 |
| `failed` | `internal_error` | 运行时抛出异常（仅 `/agent/run` 和 `/agent/agent`） |
| `interrupted` | `interrupted` | 任务被中断 |
| `permission_required` | `permission_required` | 需要人工授权，无法继续 |

## 使用前准备

1. 在仓库根目录执行 `uv sync`。
2. 启动 RabbitMQ，并创建 `CommonCenter/src/CommonCenter/ConfigCenter/resources/.env`，内容见 README 的「RabbitMQ 连接」。
3. 要用的 Agent 已在本机安装并登录。

启动 HTTP 服务：

```powershell
cd WebServiceCenter/src
uv run uvicorn FasApi.main:app
```

## 用法一：代码直接调用

```python
from AgentCenter import AgentErrorCode, AgentSDKCenter
from CommonCenter import settings
from MessageCenter import AgentLogProducer

producer = AgentLogProducer(
    host=settings.RABBITMQ_HOST,
    port=settings.RABBITMQ_PORT,
    username=settings.RABBITMQ_USERNAME,
    password=settings.RABBITMQ_PASSWORD,
)
try:
    center = AgentSDKCenter(producer, WorkSpacePath=r"D:\your\project")
    result = center.run_agent("claude", "检查 main.py")
    if result.success:
        print(result.answer)
    elif result.error.code == AgentErrorCode.PERMISSION_REQUIRED:
        print("需要授权：", result.error.message)
    else:
        print("失败：", result.error.code, result.error.message)
finally:
    producer.CloseConnection()
```

- `run_agent` 是同步方法，在 `async` 函数里要写成 `await asyncio.to_thread(center.run_agent, "claude", "...")`。
- SDK 抛出的异常（如 Agent 没安装）会原样抛出，需要自己捕获。

## 用法二：HTTP 接口，返回 JSON

等任务结束后一次性返回统一格式，适合不需要实时显示的场景。

```python
import httpx

body = {"AgentName": "claude", "question": "检查 main.py"}
r = httpx.post("http://127.0.0.1:8000/api/v1/agent/run", json=body, timeout=None)
r.raise_for_status()
result = r.json()
print(result["status"], result["answer"], result["error"])
```

## 用法三：HTTP 流式接口

适合需要实时显示的场景。

```python
import json
import httpx

body = {"AgentName": "claude", "question": "检查 main.py"}
with httpx.stream("POST", "http://127.0.0.1:8000/api/v1/agent/agent", json=body, timeout=None) as r:
    r.raise_for_status()
    event = None
    for line in r.iter_lines():
        if line.startswith("event: "):
            event = line[7:]
        elif line.startswith("data: "):
            data = json.loads(line[6:])
            if event == "text":
                print(data["content"], end="", flush=True)
            elif event == "result":
                print("\n状态：", data["status"], "错误：", data["error"])
```

每个事件都带统一格式的全部字段，另加 `type`（事件类型）和 `content`（本次片段）：

```
event: text
data: {"agent":"claude","question":"hello","status":"running","answer":"","error":null,"session_id":null,"duration_ms":null,"usage":null,"type":"text","content":"你好","success":false}

event: result
data: {"agent":"claude","question":"hello","status":"succeeded","answer":"你好","error":null,"session_id":"s1","duration_ms":8200,"usage":null,"type":"result","content":"","success":true}
```

- 运行中 `status` 为 `running`，`success` 为 `false` 只表示还没完成，不代表失败。
- `answer`、`usage` 等字段到最后的 `result` 事件才有值。
- HTTP 状态码 200 只表示流已开始，任务是否成功看 `result` 事件的 `status`。

## 用法四：任务队列

`workproducer` 提交任务，`workconsumer` 取出并执行一条任务。

```python
import httpx

base = "http://127.0.0.1:8000/api/v1/mess"
httpx.post(f"{base}/workproducer", json={"question": "检查 main.py", "AgentName": "claude"}).raise_for_status()

r = httpx.post(f"{base}/workconsumer", json={"AgentName": "codex"}, timeout=None)
r.raise_for_status()
data = r.json()
if data["result"] is None:
    print("队列为空")
else:
    print(data["result"]["status"], data["answer"])
```

- 取到的是队列里最早的一条任务，不一定是刚提交的那条，以 `result.question` 为准。
- 提交时的 `AgentName` 可不填。填了就由指定的 Agent 执行，否则用消费时指定的 Agent。
- Agent 报告失败的任务也会确认并移出队列，不会自动重试，需要重试时请重新提交。
- Agent 抛出异常时返回 500，任务会回到队列。
- `AgentName` 无效时返回 422，任务不会被取走。

持续消费用 `uv run python ApplicationBootstrap.py`，启动时输入默认的 Agent 名称，每条任务的结果会打印到控制台。

## 新增一个 Agent

1. 在 `AgentCenter/src/AgentCenter/AgentSDK/AgentSDKCenter.py` 的 `AgentSDKCenter` 里加方法：

   ```python
   async def XxxAgentRun(self, question: str) -> AgentResult:
       started = time.monotonic()
       agent_result = AgentResult(agent="xxx", question=question)

       # 运行 Agent；成功时：
       agent_result.status = AgentStatus.SUCCEEDED
       agent_result.answer = "最终回复"
       # 失败时：
       # agent_result.error = AgentError(code=AgentErrorCode.AGENT_ERROR, message="原因")

       return self._finish(agent_result, started)   # 补上耗时，以及没有结束事件时的错误
   ```

2. 在同一个类的 `self.agents` 里登记名称。
3. 在 `WebServiceCenter/src/FasApi/app/schemas/agentModel.py` 的 `AgentNameType` 里加上名称。
4. 在 `AgentCenter/Tests/TestAgentResult.py` 里补充用例。

## 从旧格式迁移

| 旧写法 | 新写法 |
|---|---|
| `AgentWorkCenter(AgentSDKCenter(producer))` | `AgentSDKCenter(producer)` |
| `result.error`（字符串） | `result.error.message` |
| `AgentResult(success=True)` | `AgentResult(status=AgentStatus.SUCCEEDED)` |
| 用 `/mess/workconsumer` 提交任务 | 用 `/mess/workproducer` 提交 |
| 用 `/mess/workproducer` 取出并执行任务，`answer` 是任务原文 | 用 `/mess/workconsumer`，`answer` 是 Agent 的回复，原文在 `result.question` |

## 已知限制

- 单个任务默认最长 25 分钟，可用 `AgentSDKCenter(..., timeout=秒数)` 调整。走队列的任务不要超过 30 分钟，这是 RabbitMQ 默认的确认超时，超过后任务会回到队列。
- `ApplicationBootstrap.py` 运行中如果 Agent 抛出异常，会记录错误并继续下一条，出错的任务不会自动重试。
- OpenCode 的 SDK 没有说明缓存和推理 token 是否单独计数，目前按单独计数相加，数值可能偏大。
