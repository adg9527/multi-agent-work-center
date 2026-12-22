# 多 Agent 任务处理中心（multi-agent-work-center）

用 RabbitMQ 排队任务，由消费者取出后交给指定的编码 Agent（Codex / Claude Code / OpenCode）执行，执行过程实时打印在消费者终端里。

> 项目处于早期开发阶段，使用前请先看[已知限制](#已知限制)。

## 工作流程

```text
WorkProducer（输入任务）
      │  持久化消息
      ▼
RabbitMQ 队列 task_queue（quorum）
      │  每次只取 1 条，执行完才 ack
      ▼
ConsumerWorker（启动时选定一个 Agent）
      │
      ▼
AgentWorkCenter ──┬── codex     → ChatAgentRun
                  ├── claude    → ClaudeAgentRun
                  └── opencode  → OpenAgentRun
```

## 目录结构

```text
├── AgentCenter/
│   ├── AgentWorkCenter/AgentWorkCenter.py      # 按名称分发到对应 Agent
│   ├── ChatGPTAgent/main/ChatAgentRun.py       # Codex
│   ├── ClaudeCodeAgent/main/ClaudeAgentoRun.py # Claude Code
│   ├── OpenCodeAgent/main/OpenAgentRun.py      # OpenCode
│   ├── */test/test_run.py                      # 各 Agent 的早期试验脚本
│   └── main.py                                 # 不经过队列，直接运行试验脚本
├── MessageQueueCenter/RabbitMQCenter/
│   ├── main/producer/WorkModel/WorkProducer.py   # 生产者
│   ├── main/consumer/WorkModel/ConsumerWorker.py # 消费者
│   └── test/                                     # 早期试验脚本
├── main.py                                     # uv 生成的占位入口，未使用
├── pyproject.toml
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

| Agent | 文件（位于 `AgentCenter/`） | 当前模型 |
|---|---|---|
| `codex` | `ChatGPTAgent/main/ChatAgentRun.py` | `gpt-6.3-astra`，推理强度 medium |
| `claude` | `ClaudeCodeAgent/main/ClaudeAgentoRun.py` | `claude-sonnet-5-6` |
| `opencode` | `OpenCodeAgent/main/OpenAgentRun.py` | OpenCode 自身的默认设置（见已知限制） |

> **注意：** Agent 可以修改工作目录里的文件。Codex 使用 `workspace_write` 沙箱，Claude 允许 `Edit` 和 `Write`。建议指向有 Git 管理的目录，方便检查和回退。

## 使用

所有命令都在**仓库根目录**执行，并使用 `-m` 方式启动。直接运行 `ConsumerWorker.py` 会报 `No module named 'AgentCenter'`。

**1. 启动消费者**，按提示输入 `codex`、`claude` 或 `opencode`：

```powershell
uv run python -m MessageQueueCenter.RabbitMQCenter.main.consumer.WorkModel.ConsumerWorker
```

**2. 另开一个终端启动生产者**，逐条输入任务内容：

```powershell
uv run python -m MessageQueueCenter.RabbitMQCenter.main.producer.WorkModel.WorkProducer
```

任务会依次执行，两边都用 `Ctrl+C` 退出。

**在代码中直接调用（不经过队列）：**

```python
from AgentCenter.AgentWorkCenter.AgentWorkCenter import AgentWorkCenter

AgentWorkCenter().run_agent("claude", "检查当前项目的 Python 代码，找出明显的问题")
```

## 新增 Agent

1. 在 `AgentCenter/` 下新建目录，实现 `async def XxxAgentRun(question: str)`。
2. 在 `AgentWorkCenter.py` 中导入，并加到 `self.agents` 字典。

## 已知限制

- **工作目录写死**：换电脑或换目录都要改代码。
- **OpenCode 的模型配置未生效**：`OpenAgentRun.py` 定义了 `config`，但没有传给 OpenCode。
- **输错 Agent 名称会丢任务**：消费者只打印“无效参数”，消息仍会被确认。
- **没有异常处理**：Agent 抛出异常时消费者会退出，未确认的消息回到队列，重启后会再次执行。
- **每个消费者只对应一个 Agent**：不能在消息里指定由谁执行。
- **没有结果回传**：执行结果只打印在消费者终端，不会保存。
- **RabbitMQ 连接**：地址默认 `localhost`，账号密码暂不支持配置。
- **试验脚本**：各 `test/` 目录不是自动化测试，其中 `test/consumer/WorkModel/worker.py` 调用了不存在的 `run` 函数，收到消息会报错。
