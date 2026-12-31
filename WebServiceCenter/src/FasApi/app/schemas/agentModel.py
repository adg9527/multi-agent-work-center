from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from AgentCenter import AgentResult

# 和 AgentSDKCenter.agents 里注册的名字保持一致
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

class AgentResponse(AgentResult):
    """统一格式的执行结果
    字段直接继承 AgentCenter 的 AgentResult，可用 AgentResponse.model_validate(result) 转换"""
    model_config = ConfigDict(from_attributes=True)

    agent: AgentNameType = Field(title="Agent Name", description="实际运行的代理")

class AgentStreamResponse(AgentResponse):
    """流里每个事件的数据：统一格式的全部字段，加上本事件的类型和片段。
    运行中 status 为 running，其余结果字段为空；最后一个 result 事件才是完整结果"""
    type: Literal["text", "reasoning", "tool", "result"] = Field(title="Type", description="事件类型，与 SSE 的 event 相同")
    content: str = Field(default="", title="Content", description="本次的文字片段；tool 事件时为工具名或命令；result 事件时为空")
