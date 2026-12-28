from pydantic import BaseModel, ConfigDict, Field


class TopicMessageRequest(BaseModel):
    """通过 HTTP 向 Topic 交换机（默认 amq.topic）发布一条消息（例如 Agent 日志）。"""

    # 去掉首尾空格，这样只填空格的 message 会被 min_length 拦下
    model_config = ConfigDict(str_strip_whitespace=True)

    routing_key: str = Field(
        default="agent.log",
        title="Routing Key",
        description="Topic 路由键，需与 AgentLogConsumer 订阅的 routing_key 匹配",
        min_length=1,
        examples=["agent.log", "agent.*.log"],
    )
    message: str = Field(
        title="Message",
        description="要发布到 Topic 交换机的消息内容",
        min_length=1,
        examples=["Codex->Processing event:[text] ..."],
    )


class TopicMessageResponse(BaseModel):
    """发布 Topic 消息的结果。"""

    answer: str = Field(
        title="Answer",
        default="",
        description="发布结果说明，成功时为 Message pushed successfully",
        examples=["Message pushed successfully"],
    )
