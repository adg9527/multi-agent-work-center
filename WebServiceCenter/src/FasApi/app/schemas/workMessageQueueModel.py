from pydantic import BaseModel, ConfigDict, Field

from FasApi.app.schemas.agentModel import AgentNameType, AgentResponse

class WorkModelMessageQueueRequest(BaseModel):
    # 去掉首尾空格，这样只填空格的任务也会被 min_length 拦下
    model_config = ConfigDict(str_strip_whitespace=True)

    AgentName: AgentNameType | None = Field(
        default=None,
        title="Agent Name",
        description="指定执行任务的代理；不填则由消费者决定",
    )
    question: str = Field(
        title="Question",
        default="只检查当前目录的main.py文件",
        min_length=1,
    )

class WorkModelMessageQueueResponse(BaseModel):
    answer: str = Field(
        title="Answer",
        default="",
    )

class WorkModelConsumeRequest(BaseModel):
    # 两个接口曾经对调过：旧调用方带着 question 来提交任务时返回 422，避免误触发执行
    model_config = ConfigDict(extra="forbid")

    # 限定名称，写错时直接返回 422，不会把任务从队列里取走
    AgentName: AgentNameType = Field(
        default="codex",
        title="Agent Name",
        description="执行任务的代理；任务提交时已指定代理的，以任务指定的为准",
    )

class WorkModelConsumeResponse(BaseModel):
    answer: str = Field(
        title="Answer",
        default="",
        description="代理的最终回复，同 result.answer；队列为空时为空字符串",
    )
    result: AgentResponse | None = Field(
        title="Result",
        default=None,
        description="统一格式的执行结果；队列为空时为 null",
    )
