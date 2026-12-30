from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

# 和 AgentWorkCenter.agents 里注册的名字保持一致
AgentNameType = Literal["codex", "claude", "opencode"]

class AgentRequest(BaseModel):
    # 去掉首尾空格，这样只填空格的问题也会被 min_length 拦下
    model_config = ConfigDict(str_strip_whitespace=True)

    AgentName: AgentNameType = Field(
        default="opencode",
        title="Agent Name",
        description="要运行的代理",
    )
    question: str = Field(
        title="Question",
        description="交给代理的任务",
        min_length=1,
        examples=["只检查当前目录的main.py文件"],
    )

class AgentStreamChunk(BaseModel):
    """流里 text / reasoning / tool 事件的数据"""
    content: str = Field(title="Content", description="文字片段；tool 事件时为工具名或命令")

class AgentResponse(BaseModel):
    """流里最后一个 result 事件的数据
字段和 AgentCenter 的 AgentResult 一致，可用 AgentResponse.model_validate(result) 直接转换"""
    model_config = ConfigDict(from_attributes=True)

    agent: AgentNameType = Field(title="Agent Name", description="实际运行的代理")
    question: str = Field(title="Question", description="交给代理的任务")
    success: bool = Field(title="Success", description="任务是否正常完成")
    answer: str = Field(default="", title="Answer", description="代理的最终回复")
    error: str | None = Field(default=None, title="Error", description="失败原因，成功时为 null")
