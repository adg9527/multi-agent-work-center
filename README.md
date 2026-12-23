# 多 Agent 任务处理中心（multi-agent-work-center）

用 RabbitMQ 排队任务，由消费者取出后交给指定的编码 Agent（Codex / Claude Code / OpenCode）执行，执行过程实时打印在消费者终端里。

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
```

## 目录结构

```text
├── AgentCenter/                              # 包 AgentCenter
│   ├── pyproject.toml
│   ├── src/AgentCenter/
│   │   ├── AgentDispatcher.py                # 按名称分发到对应 Agent（类 AgentWorkCenter）
│   │   ├── CodexAgent/CodexAgentRunner.py    # Codex（函数 ChatAgentRun）
│   │   ├── ClaudeAgent/ClaudeAgentRunner.py  # Claude Code（函数 ClaudeAgentRun）
│   │   └── OpenCodeAgent/OpenCodeAgentRunner.py  # OpenCode（函数 OpenAgentRun）
│   └── Tests/                                # 早期试验脚本（不是自动化测试）
│       ├── TestCodexAgent.py / TestClaudeAgent.py / TestOpenCodeAgent.py
│       └── TestAgentDispatcher.py            # 不经过队列，直接运行上面三个脚本
├── MessageCenter/                            # 包 MessageCenter
│   ├── pyproject.toml
│   ├── src/MessageCenter/RabbitMQ/
│   │   ├── RabbitMQConnection.py             # 连接管理（待实现）
│   │   ├── Producers/
│   │   │   ├── RabbitMQWorkProducer.py       # 工作队列：生产者
│   │   │   └── RabbitMQTopicProducer.py      # Topic：日志生产者
│   │   └── Consumers/
│   │       ├── RabbitMQWorkConsumer.py       # 工作队列：消费者
│   │       └── RabbitMQTopicConsumer.py      # Topic：日志消费者
│   └── Tests/                                # 测试（待实现）
├── RegistryCenter/                           # 包 RegistryCenter
│   ├── pyproject.toml
│   ├── src/RegistryCenter/ServiceRegistry.py # 服务注册（待实现）
│   └── Tests/
├── ApplicationBootstrap.py                   # 启动装配（待实现）
├── Main.py                                   # uv 生成的占位入口
├── pyproject.toml                            # uv workspace 根：统一 .venv 和 uv.lock
└── uv.lock
```

## 环境要求

- Python 3.12 及以上
- [uv](https://docs.astral.sh/uv/)
- RabbitMQ：监听 `localhost:5672`，使用默认账号，并支持 quorum 队列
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

**运行前必须修改工作目录。** 目前写死在三个文件的 `WorkSpacePath` 变量里，要改成 Agent 实际处理的项目路径：

| Agent | 文件（位于 `AgentCenter/src/AgentCenter/`） | 当前模型 |
|---|---|---|
| `codex` | `CodexAgent/CodexAgentRunner.py` | `gpt-6.3-astra`，推理强度 medium |
| `claude` | `ClaudeAgent/ClaudeAgentRunner.py` | `claude-sonnet-5-6` |
| `opencode` | `OpenCodeAgent/OpenCodeAgentRunner.py` | OpenCode 自身的默认设置（见已知限制） |

> **注意：** Agent 可以修改工作目录里的文件。Codex 使用 `workspace_write` 沙箱，Claude 允许 `Edit` 和 `Write`。建议指向有 Git 管理的目录，方便检查和回退。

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

Topic 模式的日志收发同理：`MessageCenter.RabbitMQ.Consumers.RabbitMQTopicConsumer` / `MessageCenter.RabbitMQ.Producers.RabbitMQTopicProducer`。

任务会依次执行，两边都用 `Ctrl+C` 退出。

**在代码中直接调用（不经过队列）：**

```python
from AgentCenter.AgentDispatcher import AgentWorkCenter

AgentWorkCenter().run_agent("claude", "检查当前项目的 Python 代码，找出明显的问题")
```

## 新增 Agent

1. 在 `AgentCenter/src/AgentCenter/` 下新建 `XxxAgent/`（含 `__init__.py` 和 `XxxAgentRunner.py`），实现 `async def XxxAgentRun(question: str)`。
2. 在 `AgentDispatcher.py` 中导入，并加到 `self.agents` 字典。

## 已知限制

- **工作目录写死**：换电脑或换目录都要改代码。
- **OpenCode 的模型配置未生效**：`OpenCodeAgentRunner.py` 定义了 `config`，但没有传给 OpenCode。
- **输错 Agent 名称会丢任务**：消费者只打印“无效参数”，消息仍会被确认。
- **没有异常处理**：Agent 抛出异常时消费者会退出，未确认的消息回到队列，重启后会再次执行。
- **每个消费者只对应一个 Agent**：不能在消息里指定由谁执行。
- **没有结果回传**：执行结果只打印在消费者终端，不会保存。
- **RabbitMQ 连接**：地址默认 `localhost`，账号密码暂不支持配置。
- **试验脚本**：`AgentCenter/Tests/` 下是早期试验脚本，不是自动化测试；用 pytest 跑会因为 `test_run(question)` 缺参数而报错。
