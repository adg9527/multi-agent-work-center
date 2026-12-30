# 多 Agent 任务处理中心（multi-agent-work-center）

用 RabbitMQ 排队任务（可通过 HTTP 接口或命令行提交），由消费者取出后交给指定的编码 Agent（Codex / Claude Code / OpenCode）执行，同时把 Agent 事件作为日志发到 RabbitMQ 的 Topic 交换机。也可以通过流式 HTTP 接口直接运行 Agent，实时查看输出。另有基于 Nacos 的服务注册与发现（目前独立运行，尚未接入任务分发）。

> 项目处于早期开发阶段，使用前请先看[已知限制](#已知限制)。

## 工作流程

```text
HTTP 接口 POST /api/v1/mess/workconsumer，或命令行 RabbitMQWorkProducer
      │  持久化消息
      ▼
RabbitMQ 队列 task_queue（quorum）
      │  每次只取 1 条，执行完才 ack
      ▼
ApplicationBootstrap → RabbitMQWorkConsumer（启动时选定一个 Agent）
      │
      ▼
AgentWorkCenter ──┬── codex     → AgentSDKCenter.ChatAgentRun
                  ├── claude    → AgentSDKCenter.ClaudeAgentRun
                  └── opencode  → AgentSDKCenter.OpenAgentRun
                          │  每个事件调用 AgentLogProducer.PublishLog（共用一个连接）
                          ▼
              交换机 amq.topic（routing key: agent.log）
                          │
                          ▼
                  AgentLogConsumer（打印日志）
```

流式接口 `POST /api/v1/agent/agent` 不经过任务队列，直接调用 AgentWorkCenter，日志同样发到 `amq.topic`。

## 目录结构

```text
├── AgentCenter/                              # 包 AgentCenter
│   ├── pyproject.toml
│   ├── src/AgentCenter/
│   │   ├── AgentDispatcher.py                # 按名称分发到对应 Agent（类 AgentWorkCenter）；直接运行则向 Nacos 注册服务
│   │   ├── AgentSDK/AgentSDKCenter.py        # 三个 Agent 的统一实现（类 AgentSDKCenter），分发时使用
│   │   └── CodexAgent/、ClaudeAgent/、OpenCodeAgent/  # 旧的独立 Runner，已不参与分发
│   └── Tests/
│       ├── TestAgentDispatcher.py            # 分发逻辑单元测试
│       └── TestCodexAgent.py / TestClaudeAgent.py / TestOpenCodeAgent.py  # 手动脚本，会调用真实 Agent
├── CommonCenter/                             # 包 CommonCenter，集中读取 RabbitMQ 配置
│   ├── pyproject.toml
│   └── src/CommonCenter/
│       └── ConfigCenter/
│           ├── Settings.py                   # 基于 pydantic-settings 的配置（类 Settings），导出 settings
│           └── resources/.env                # RabbitMQ 连接配置，需自行创建，不提交
├── MessageCenter/                            # 包 MessageCenter
│   ├── pyproject.toml
│   ├── src/MessageCenter/RabbitMQ/
│   │   ├── Producers/
│   │   │   ├── RabbitMQWorkProducer.py       # 工作队列：生产者（类 WorkModelQueues）
│   │   │   └── RabbitMQTopicProducer.py      # Topic：日志生产者（类 AgentLogProducer）
│   │   └── Consumers/
│   │       ├── RabbitMQWorkConsumer.py       # 工作队列：消费者（类 WorkModelConsumer）
│   │       └── RabbitMQTopicConsumer.py      # Topic：日志消费者（类 AgentLogConsumer）
│   └── Tests/                                # 四个生产者 / 消费者的单元测试
├── RegistryCenter/                           # 发行包 registrycenter，导入名为 Nacos
│   ├── pyproject.toml
│   ├── .env                                  # Nacos 账号配置，需自行创建，不提交
│   ├── src/Nacos/
│   │   ├── Config/nacosClientConfig.py       # 读取 .env，生成客户端配置
│   │   └── ServerRegistration/nacosNamingService.py  # 注册、注销、发现、订阅（类 NacosRegistrClient）
│   └── Tests/test_NacosRegistration.py       # 手动脚本，查询 agent-worker 的实例
├── WebServiceCenter/                         # HTTP 接口（FastAPI），尚未做成 workspace 包
│   ├── src/FasApi/
│   │   ├── main.py                           # FastAPI 应用入口
│   │   └── app/
│   │       ├── api/v1/router.py              # v1 路由汇总
│   │       ├── api/v1/endpoints/             # messRouter 消息队列接口，agentRouter 流式运行 Agent；taskRouter 为空占位
│   │       ├── schemas/                      # 请求 / 响应模型
│   │       └── services/                     # 推送任务到工作队列；运行 Agent 并转成事件流
│   └── Tests/                                # 两个接口的单元测试
├── ApplicationBootstrap.py                   # 消费者启动入口：装配日志生产者、Agent 和消费者
├── Main.py                                   # uv 生成的占位入口
├── conftest.py                               # 让 pytest 跳过会调用真实 Agent 的手动脚本
├── pyproject.toml                            # uv workspace 根：统一 .venv 和 uv.lock，含 pytest 配置
└── uv.lock
```

## 环境要求

- Python 3.12 及以上
- [uv](https://docs.astral.sh/uv/)
- RabbitMQ：默认监听 `192.168.79.100:5672`（studio 虚拟机），账号在 `CommonCenter` 的 `.env` 中配置，并支持 quorum 队列
- Nacos（仅服务注册与发现需要）：默认地址 `192.168.79.100:8848`
- 要使用的 Agent 需已在本机安装并登录：Codex、Claude Code 或 OpenCode

## 安装

```powershell
git clone https://github.com/adg9527/multi-agent-work-center.git
cd multi-agent-work-center
uv sync
```

本机没有 RabbitMQ 时，可以用 Docker 启动一个：

```powershell
docker run -d --name rabbitmq -p 5672:5672 -p 15672:15672 rabbitmq:4-management
```

管理页面为 <http://192.168.79.100:15672>。

## 配置

### RabbitMQ 连接

RabbitMQ 地址和账号从 `CommonCenter/src/CommonCenter/ConfigCenter/resources/.env` 读取（已被 `.gitignore` 忽略，不提交）。该文件不存在或缺少字段时，导入 `CommonCenter` 会直接报错，使用 HTTP 接口、流式 Agent 或启动脚本前必须先创建：

```dotenv
# 键名不区分大小写
RABBITMQ_HOST=192.168.79.100
RABBITMQ_PORT=5672
RABBITMQ_USERNAME=guest
RABBITMQ_PASSWORD=guest
```

`ApplicationBootstrap.py`、`AgentDispatcher.py`、HTTP 接口和流式接口都从 `CommonCenter.settings` 读取上述配置。直接实例化 `AgentLogProducer`、`WorkModelQueues`、`WorkModelConsumer`、`AgentLogConsumer` 而不传参数时，默认连接 `192.168.79.100:5672`，账号为 `guest` / `guest`。

### Agent 工作目录

工作目录是 Agent 实际处理的项目路径，三个 Agent 共用 `AgentSDKCenter` 的 `WorkSpacePath` 参数，默认是本仓库的 `AgentCenter` 目录。要处理其他项目，在创建时传入（队列消费者在 `ApplicationBootstrap.py`，流式接口在 `agentService.py`）：

```python
center = AgentWorkCenter(AgentSDKCenter(producer, WorkSpacePath=r"D:\your\project"))
```

各 Agent 的模型在 `AgentSDKCenter.py` 对应的方法里设置：

| Agent | 方法 | 当前模型 |
|---|---|---|
| `codex` | `ChatAgentRun` | `gpt-6-luna`，推理强度 medium |
| `claude` | `ClaudeAgentRun` | 不指定，使用 Claude Code 默认模型 |
| `opencode` | `OpenAgentRun` | `opencode-go/deepseek-v4.1-flash`，推理强度 max |

> **注意：** Agent 可以修改工作目录里的文件。Codex 使用 `workspace_write` 沙箱，Claude 允许 `Edit` 和 `Write`。建议指向有 Git 管理的目录，方便检查和回退。

### Nacos

使用服务注册与发现时，新建 `RegistryCenter/.env`（已被 `.gitignore` 忽略）：

```dotenv
NACOS_USERNAME=你的账号
NACOS_PASSWORD=你的密码
# 以下可省略，括号内为默认值
# NACOS_SERVER_ADDRESS（192.168.79.100:8848）
# NACOS_NAMESPACE_ID（public）
```

缺少账号或密码时，连接 Nacos 会报 `RuntimeError`；不使用 Nacos 则无需配置。

## 使用

先在仓库根目录执行一次 `uv sync`，四个包（`AgentCenter`、`CommonCenter`、`MessageCenter`、`RegistryCenter`）会以可编辑方式装进同一个 `.venv`，之后在任何目录都能导入，改代码也不用重新安装。`WebServiceCenter` 还不是 workspace 包，启动时要用 `--app-dir` 指定源码目录。以下命令都在仓库根目录执行。

**1. 启动消费者**，按提示输入 `codex`、`claude` 或 `opencode`：

```powershell
uv run python ApplicationBootstrap.py
```

**2. 另开一个终端提交任务**，以下两种方式任选其一。

方式一：命令行，逐条输入任务内容：

```powershell
uv run python -m MessageCenter.RabbitMQ.Producers.RabbitMQWorkProducer
```

方式二：HTTP 接口，先启动服务：

```powershell
uv run python -m uvicorn FasApi.main:app --app-dir WebServiceCenter/src --host 0.0.0.0 --port 8000
```

再打开 <http://192.168.79.100:8000/docs> 在线调试，或用[下面的接口](#http-接口)提交。

**3. 查看 Agent 日志（可选）**，再开一个终端：

```powershell
uv run python -m MessageCenter.RabbitMQ.Consumers.RabbitMQTopicConsumer
```

日志队列是临时的，只能收到启动之后的日志，请在提交任务前启动。手动发测试日志可运行 `MessageCenter.RabbitMQ.Producers.RabbitMQTopicProducer`。

任务会依次执行，各终端都用 `Ctrl+C` 退出。

**在代码中直接调用**（不经过任务队列，但 Agent 要写日志，仍需 RabbitMQ 在运行）：

```python
from AgentCenter import AgentSDKCenter, AgentWorkCenter
from MessageCenter import AgentLogProducer

producer = AgentLogProducer()
try:
    center = AgentWorkCenter(AgentSDKCenter(producer, WorkSpacePath=r"D:\your\project"))
    result = center.run_agent("claude", "检查当前项目的 Python 代码，找出明显的问题")
    print(result.model_dump_json())  # agent、question、success、answer、error
finally:
    producer.CloseConnection()
```

### HTTP 接口

#### 提交任务到队列

`POST /api/v1/mess/workconsumer`：把任务推送到 `task_queue`。

| 字段 | 类型 | 默认值 | 说明 |
|---|---|---|---|
| `question` | string | `只检查当前目录的main.py文件` | 任务内容 |
| `AgentName` | string | `codex` | 目前不生效，由消费者启动时选定的 Agent 执行 |

```powershell
$body = @{ question = "检查代码" } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://192.168.79.100:8000/api/v1/mess/workconsumer `
  -ContentType "application/json; charset=utf-8" -Body ([Text.Encoding]::UTF8.GetBytes($body))
```

成功返回 `200` 和 `{"answer": "检查代码 pushed successfully"}`（`question` 原文 + ` pushed successfully`），只表示已提交到队列，不代表任务已执行；字段类型错误返回 `422`，推送失败（如连不上 RabbitMQ）返回 `500`。

#### 从队列取出并执行一条任务

`POST /api/v1/mess/workproducer`：从 `task_queue` 取出一条任务交给指定 Agent 同步执行，执行成功后 ack。

| 字段 | 类型 | 默认值 | 说明 |
|---|---|---|---|
| `AgentName` | string | `codex` | `codex`、`claude` 或 `opencode` |
| `question` | string | `只检查当前目录的main.py文件` | 该接口不使用，任务内容取自队列 |

```powershell
$body = @{ AgentName = "claude" } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://192.168.79.100:8000/api/v1/mess/workproducer `
  -ContentType "application/json; charset=utf-8" -Body ([Text.Encoding]::UTF8.GetBytes($body))
```

- 队列为空时直接返回 `200` 和 `{"answer": ""}`
- 取到消息时返回 `{"answer": "取到的任务内容"}`
- Agent 执行异常返回 `500`，消息未 ack，连接关闭后会重新回到队列

#### 发布 Topic 消息

`POST /api/v1/mess/topicproducer`：向 Topic 交换机（默认 `amq.topic`）发布一条消息。

| 字段 | 类型 | 默认值 | 说明 |
|---|---|---|---|
| `routing_key` | string | `agent.log` | 路由键，不能为空 |
| `message` | string | 必填 | 消息内容，不能为空 |

```powershell
$body = @{ routing_key = "agent.log"; message = "hello" } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://192.168.79.100:8000/api/v1/mess/topicproducer `
  -ContentType "application/json; charset=utf-8" -Body ([Text.Encoding]::UTF8.GetBytes($body))
```

成功返回 `200` 和 `{"answer": "hello pushed successfully"}`。发布前会声明并绑定持久化队列 `http.topic.<routing_key>`（默认 `http.topic.agent.log`），所以即使消费者尚未启动，消息也会保留到被消费。

#### 消费一条 Topic 消息

`POST /api/v1/mess/topicconsumer`：从 `http.topic.<routing_key>` 持久化队列取出一条消息。

| 字段 | 类型 | 默认值 | 说明 |
|---|---|---|---|
| `routing_key` | string | `agent.log` | 需与发布时使用的路由键一致 |
| `timeout` | number | `2.0` | 最长等待秒数，范围 0 到 30 |

- 取到消息返回 `200` 和 `{"answer": "消息内容"}`
- 超时未取到返回 `200` 和 `{"answer": ""}`
- 需要先通过 `/topicproducer` 以相同 `routing_key` 发布消息；旧的临时队列日志消费者不会写入这个持久化队列

命令行日志消费者 `AgentLogConsumer` 仍使用临时独占队列，只接收启动之后发布的日志。

#### 流式运行 Agent

`POST /api/v1/agent/agent`：立即运行指定的 Agent，以 SSE（`text/event-stream`）边运行边返回。

| 字段 | 类型 | 默认值 | 说明 |
|---|---|---|---|
| `question` | string | 必填 | 任务内容，不能为空 |
| `AgentName` | string | `codex` | `codex`、`claude` 或 `opencode` |

在 Git Bash 里调用（`-N` 表示不缓冲，收到就显示）：

```bash
curl -N -X POST http://192.168.79.100:8000/api/v1/agent/agent \
  -H "Content-Type: application/json" \
  -d '{"AgentName":"codex","question":"hello"}'
```

| 事件 | 数据 |
|---|---|
| `text` | `{"content": "..."}`，回复片段 |
| `reasoning` | `{"content": "..."}`，思考过程片段 |
| `tool` | `{"content": "..."}`，工具名或命令 |
| `result` | `{"agent", "question", "success", "answer", "error"}`，最后一个事件 |

- 参数错误返回 `422`。流开始后状态码固定为 `200`，运行是否成功看 `result` 里的 `success` 和 `error`。
- 调用方断开后，Agent 会在下一次输出时停止。
- 浏览器自带的 `EventSource` 不支持 POST，前端请用 `fetch` 读取流。

`GET /health`：健康检查，返回 `{"status": "healthy"}`。

### 服务注册与发现

先按[配置](#nacos)准备好 `.env`，并启动 Nacos 和 RabbitMQ（注册脚本启动时也会连接 RabbitMQ），再运行：

```powershell
# 把 agent-worker（192.168.79.100:8080）注册到 Nacos，并保持运行
uv run python -m AgentCenter.AgentDispatcher

# 另开终端，查询 agent-worker 的健康实例
uv run python RegistryCenter/Tests/test_NacosRegistration.py
```

## 测试

```powershell
uv run pytest
```

单元测试不连接真实的 RabbitMQ，也不调用真实的 Agent；但导入 HTTP 接口服务时会加载 `CommonCenter` 的 `.env`，所以跑测试前也要按[RabbitMQ 连接](#rabbitmq-连接)准备好该文件。两个标记为 `xfail` 的用例对应[已知限制](#已知限制)里的“没有异常处理”和“长任务会断线”，修复后需去掉标记。RegistryCenter 目前没有自动化测试。

## 新增 Agent

1. 在 `AgentSDK/AgentSDKCenter.py` 的 `AgentSDKCenter` 类中实现 `async def XxxAgentRun(self, question: str) -> AgentResult`，工作目录用 `self.WorkSpacePath`，用 `self._emit` 发送流式接口的实时输出。
2. 在 `AgentDispatcher.py` 的 `self.agents` 字典中加上名称和对应方法。
3. 需要日志时，调用 `self.channel.PublishLog` 发布事件（`channel` 是传入的 `AgentLogProducer`）。
4. 在 `WebServiceCenter/src/FasApi/app/schemas/agentModel.py` 的 `AgentNameType` 中加上名称，流式接口才会接受。
5. 在 `AgentCenter/Tests/TestAgentDispatcher.py` 中补充用例。

## 已知限制

- **工作目录没有配置项**：没有配置文件或环境变量，处理其他项目时要改代码传入 `WorkSpacePath`。
- **输错 Agent 名称会丢任务**：消费者只打印“无效参数”，消息仍会被确认。
- **没有异常处理**：Agent 抛出异常时消费者会退出，未确认的消息回到队列，重启后会再次执行。
- **长任务会断线**：没有设置 heartbeat，任务执行时间过长（约 60 秒以上）时 RabbitMQ 可能断开连接，导致消息无法确认、任务重复执行。
- **执行任务依赖 RabbitMQ 日志**：连不上 RabbitMQ 时，Agent 会直接报错。
- **服务注册尚未接入分发**：注册的 `192.168.79.100:8080` 是写死的示例地址，该端口没有实际服务。
- **每个消费者只对应一个 Agent**：不能在消息里指定由谁执行，`/mess/workconsumer` 的 `AgentName` 也不会写入消息。
- **HTTP 接口没有鉴权**：任何能访问该端口的人都能提交任务或直接运行 Agent（可修改工作目录里的文件），请只在本机或可信网络使用。
- **旧的独立 Runner 不能直接运行**：`CodexAgentRunner.py` 等三个文件的启动代码传入的是 RabbitMQ channel，而函数需要 `AgentLogProducer`，写日志时会报错。
- **队列任务没有结果回传**：消费者没有使用 `run_agent` 的返回值，执行过程只发到日志交换机，不会保存。需要结果时请用流式接口。
- **RabbitMQ 连接**：地址和账号从 `CommonCenter` 的 `.env` 读取，修改后需重启相关进程；手动脚本中直接实例化且不传参数的类仍使用默认值 `192.168.79.100:5672` 和 `guest` / `guest`。
- **手动脚本**：`TestCodexAgent.py`、`TestClaudeAgent.py`、`TestOpenCodeAgent.py` 会调用真实 Agent，已在 `conftest.py` 中排除，不会被 pytest 收集。
