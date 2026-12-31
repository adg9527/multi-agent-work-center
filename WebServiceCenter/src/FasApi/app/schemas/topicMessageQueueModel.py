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
        max_length=200,
        examples=["agent.log", "agent.*.log"],
    )
    message: str = Field(
        title="Message",
        description="要发布到 Topic 交换机的消息内容",
        min_length=1,
        examples=["Codex->Processing event:[text] ..."],
    )


class TopicMessageConsumeRequest(BaseModel):
    """从 Topic 交换机消费一条消息；未收到时等待 timeout 秒后返回空字符串。"""

    # 与发布接口一致，否则带空格的 routing_key 会对应到不同的队列
    model_config = ConfigDict(str_strip_whitespace=True)

    routing_key: str = Field(
        default="agent.log",
        title="Routing Key",
        description="Topic 路由键，需与发布者使用的 routing_key 匹配",
        min_length=1,
        max_length=200,
        examples=["agent.log"],
    )
    timeout: float = Field(
        default=2.0,
        title="Timeout",
        description="最长等待秒数",
        ge=0,
        le=30,
    )


class TopicMessageResponse(BaseModel):
    """发布 Topic 消息的结果。"""

    answer: str = Field(
        title="Answer",
        default="",
        description="发布或消费结果说明；发布成功时为消息原文 + pushed successfully，消费成功时为收到的消息，超时为空字符串",
        examples=["hello pushed successfully"],
    )
