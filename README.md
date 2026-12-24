# 多 Agent 任务处理中心（multi-agent-work-center）

用 RabbitMQ 排队任务，由消费者取出后交给指定的编码 Agent（Codex / Claude Code / OpenCode）执行，执行过程打印在消费者终端里，同时把 Agent 事件作为日志发到 RabbitMQ 的 Topic 交换机。另有基于 Nacos 的服务注册与发现（目前独立运行，尚未接入任务分发）。

> 项目处于早期开发阶段，使用前请先看[已知限制](#已知限制)。

## 工作流程

```text
RabbitMQWorkProducer（输入任务）
      │  持久化消息
      ▼
RabbitMQ 队列 task_queue（quorum）
      │  每次只取 1 条，执行完才 ack
      ▼
RabbitMQWorkConsumer（启动时选定一个 Agent）
      │
      ▼
AgentDispatcher ──┬── codex     → ChatAgentRun
                  ├── claude    → ClaudeAgentRun
                  └── opencode  → OpenAgentRun
                          │  每个事件调用 AgentLogProducer.PublishLog
                          ▼
              交换机 amq.topic（routing key: agent.log）
                          │
                          ▼
                  AgentLogConsumer（打印日志）
```

## 目录结构

```text
├── AgentCenter/                              # 包 AgentCenter
│   ├── pyproject.toml
│   ├── src/AgentCenter/
│   │   ├── AgentDispatcher.py                # 按名称分发到对应 Agent（类 AgentWorkCenter）；直接运行则向 Nacos 注册服务
│   │   ├── CodexAgent/CodexAgentRunner.py    # Codex（函数 ChatAgentRun）
│   │   ├── ClaudeAgent/ClaudeAgentRunner.py  # Claude Code（函数 ClaudeAgentRun）
│   │   └── OpenCodeAgent/OpenCodeAgentRunner.py  # OpenCode（函数 OpenAgentRun）
│   └── Tests/
│       ├── TestAgentDispatcher.py            # 分发逻辑单元测试
│       └── TestCodexAgent.py / TestClaudeAgent.py / TestOpenCodeAgent.py  # 手动脚本，会调用真实 Agent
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
├── ApplicationBootstrap.py                   # 启动装配（待实现）
├── Main.py                                   # uv 生成的占位入口
├── conftest.py                               # 让 pytest 跳过会调用真实 Agent 的手动脚本
├── pyproject.toml                            # uv workspace 根：统一 .venv 和 uv.lock，含 pytest 配置
└── uv.lock
```

## 环境要求

- Python 3.12 及以上
- [uv](https://docs.astral.sh/uv/)
- RabbitMQ：监听 `127.0.0.1:5672`，使用默认账号，并支持 quorum 队列
- Nacos（仅服务注册与发现需要）：默认地址 `127.0.0.1:8848`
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

管理页面为 <http://localhost:15672>。

## 配置

### Agent 工作目录

**运行前必须修改工作目录。** 目前写死在三个文件的 `WorkSpacePath` 变量里，要改成 Agent 实际处理的项目路径：

| Agent | 文件（位于 `AgentCenter/src/AgentCenter/`） | 当前模型 |
|---|---|---|
| `codex` | `CodexAgent/CodexAgentRunner.py` | `gpt-6.3-astra`，推理强度 medium |
| `claude` | `ClaudeAgent/ClaudeAgentRunner.py` | `claude-sonnet-5-6` |
| `opencode` | `OpenCodeAgent/OpenCodeAgentRunner.py` | OpenCode 自身的默认设置（见已知限制） |

> **注意：** Agent 可以修改工作目录里的文件。Codex 使用 `workspace_write` 沙箱，Claude 允许 `Edit` 和 `Write`。建议指向有 Git 管理的目录，方便检查和回退。

### Nacos

使用服务注册与发现时，新建 `RegistryCenter/.env`（已被 `.gitignore` 忽略）：

```dotenv
NACOS_USERNAME=你的账号
NACOS_PASSWORD=你的密码
# 以下可省略，括号内为默认值
# NACOS_SERVER_ADDRESS（127.0.0.1:8848）
# NACOS_NAMESPACE_ID（public）
```

缺少账号或密码时，连接 Nacos 会报 `RuntimeError`；不使用 Nacos 则无需配置。

## 使用

先在仓库根目录执行一次 `uv sync`，三个包（`AgentCenter`、`MessageCenter`、`RegistryCenter`）会以可编辑方式装进同一个 `.venv`，之后在任何目录都能导入，改代码也不用重新安装。

**1. 启动消费者**，按提示输入 `codex`、`claude` 或 `opencode`：

```powershell
uv run python -m MessageCenter.RabbitMQ.Consumers.RabbitMQWorkConsumer
```

**2. 另开一个终端启动生产者**，逐条输入任务内容：

```powershell
uv run python -m MessageCenter.RabbitMQ.Producers.RabbitMQWorkProducer
```

**3. 查看 Agent 日志（可选）**，再开一个终端：

```powershell
uv run python -m MessageCenter.RabbitMQ.Consumers.RabbitMQTopicConsumer
```

日志队列是临时的，只能收到启动之后的日志，请在提交任务前启动。手动发测试日志可运行 `MessageCenter.RabbitMQ.Producers.RabbitMQTopicProducer`。

任务会依次执行，各终端都用 `Ctrl+C` 退出。

**在代码中直接调用**（不经过任务队列，但 Agent 要写日志，仍需 RabbitMQ 在运行）：

```python
from AgentCenter.AgentDispatcher import AgentWorkCenter

AgentWorkCenter().run_agent("claude", "检查当前项目的 Python 代码，找出明显的问题")
```

### 服务注册与发现

先按[配置](#nacos)准备好 `.env` 并启动 Nacos，再运行：

```powershell
# 把 agent-worker（127.0.0.1:8080）注册到 Nacos，并保持运行
uv run python -m AgentCenter.AgentDispatcher

# 另开终端，查询 agent-worker 的健康实例
uv run python RegistryCenter/Tests/test_NacosRegistration.py
```

## 测试

```powershell
uv run pytest
```

单元测试不连接真实的 RabbitMQ，也不调用真实的 Agent。两个标记为 `xfail` 的用例对应[已知限制](#已知限制)里的“没有异常处理”和“长任务会断线”，修复后需去掉标记。RegistryCenter 目前没有自动化测试。

## 新增 Agent

1. 在 `AgentCenter/src/AgentCenter/` 下新建 `XxxAgent/`（含 `__init__.py` 和 `XxxAgentRunner.py`），实现 `async def XxxAgentRun(question: str)`。
2. 在 `XxxAgent/__init__.py` 和 `AgentCenter/__init__.py` 中导出；后者须放在导入 `AgentDispatcher` 之前。
3. 在 `AgentDispatcher.py` 中导入，并加到 `self.agents` 字典。
4. 需要日志时，用 `AgentLogProducer` 的 `PublishLog` 发布事件。

## 已知限制

- **工作目录写死**：换电脑或换目录都要改代码。
- **OpenCode 的模型配置未生效**：`OpenCodeAgentRunner.py` 定义了 `config`，但没有传给 OpenCode。
- **输错 Agent 名称会丢任务**：消费者只打印“无效参数”，消息仍会被确认。
- **没有异常处理**：Agent 抛出异常时消费者会退出，未确认的消息回到队列，重启后会再次执行。
- **长任务会断线**：没有设置 heartbeat，任务执行时间过长（约 60 秒以上）时 RabbitMQ 可能断开连接，导致消息无法确认、任务重复执行。
- **执行任务依赖 RabbitMQ 日志**：连不上 RabbitMQ 时，Agent 会直接报错；每次任务新建的日志连接也没有主动关闭。
- **服务注册尚未接入分发**：注册的 `127.0.0.1:8080` 是写死的示例地址，该端口没有实际服务。
- **每个消费者只对应一个 Agent**：不能在消息里指定由谁执行。
- **没有结果回传**：执行过程只打印在终端并发到日志交换机，不会保存。
- **RabbitMQ 连接**：启动脚本固定使用 `127.0.0.1`，账号密码暂不支持配置。
- **手动脚本**：`TestCodexAgent.py`、`TestClaudeAgent.py`、`TestOpenCodeAgent.py` 会调用真实 Agent，已在 `conftest.py` 中排除，不会被 pytest 收集。
