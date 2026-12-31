from enum import StrEnum

from pydantic import BaseModel, computed_field


class AgentStatus(StrEnum):
    """任务状态"""
    RUNNING = "running"                             # 运行中，只出现在流式接口的中间事件里
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    INTERRUPTED = "interrupted"                     # 被中断
    PERMISSION_REQUIRED = "permission_required"     # 需要授权，无法继续


class AgentErrorCode(StrEnum):
    """错误码，供程序判断；具体原因看 AgentError.message"""
    INVALID_AGENT = "invalid_agent"                 # Agent 名称无效
    AGENT_ERROR = "agent_error"                     # Agent 或模型报告失败
    INTERRUPTED = "interrupted"
    PERMISSION_REQUIRED = "permission_required"
    NO_RESULT = "no_result"                         # 没有收到任务结束事件
    TIMEOUT = "timeout"                             # 超过最长执行时间，已取消
    INTERNAL_ERROR = "internal_error"               # 运行 Agent 时抛出异常


class AgentError(BaseModel):
    code: AgentErrorCode
    message: str


class AgentUsage(BaseModel):
    """本次任务的 token 用量，三个 Agent 已换算成同一口径"""
    input_tokens: int = 0       # 含缓存部分
    output_tokens: int = 0      # 含推理部分
    cached_tokens: int = 0      # 输入中命中缓存的部分


class AgentResult(BaseModel):
    """三个 Agent 统一的返回值；转 JSON 用 result.model_dump_json()"""
    agent: str                                  # codex / claude / opencode
    question: str
    status: AgentStatus = AgentStatus.FAILED    # 没有收到正常结束的事件时保持 FAILED
    answer: str = ""                            # Agent 的最终回复
    error: AgentError | None = None             # 失败原因，成功时为 None
    session_id: str | None = None               # Agent 自己的会话 ID
    duration_ms: int | None = None              # 总耗时，含启动 Agent 的时间
    usage: AgentUsage | None = None             # Agent 没有上报时为 None

    @computed_field
    @property
    def success(self) -> bool:
        """由 status 得出，不能单独赋值"""
        return self.status == AgentStatus.SUCCEEDED
