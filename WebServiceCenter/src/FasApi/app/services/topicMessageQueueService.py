from FasApi.app.schemas.topicMessageQueueModel import (
    TopicMessageConsumeRequest,
    TopicMessageRequest,
    TopicMessageResponse,
)
from MessageCenter import AgentLogProducer,AgentLogConsumer
from CommonCenter import settings

def _http_topic_queue(routing_key: str) -> str:
    """HTTP 发布/消费共用的持久化队列名，避免先发布后消费时消息丢失。"""
    safe_key = routing_key.replace("*", "star").replace("#", "hash")
    return f"http.topic.{safe_key}"[:255]


class TopicModelMessageQueueService:

    def TopicModelProducer(self,request:TopicMessageRequest)->TopicMessageResponse:
        producer = AgentLogProducer(
            host=settings.RABBITMQ_HOST,
            port=settings.RABBITMQ_PORT,
            routing_key=request.routing_key,
            username=settings.RABBITMQ_USERNAME,
            password=settings.RABBITMQ_PASSWORD
        )
        try:
            producer.CreateConnection()
            producer.BindQueue(_http_topic_queue(request.routing_key), request.routing_key)
            producer.PublishLog(request.message)
            return TopicMessageResponse(answer=f"{request.message} pushed successfully")
        finally:
            producer.CloseConnection()

    def TopicModelConsumer(self,request:TopicMessageConsumeRequest)->TopicMessageResponse:
        consumer = AgentLogConsumer(
            host=settings.RABBITMQ_HOST,
            port=settings.RABBITMQ_PORT,
            routing_key=request.routing_key,
            username=settings.RABBITMQ_USERNAME,
            password=settings.RABBITMQ_PASSWORD,
            queue=_http_topic_queue(request.routing_key)
        )

        try:
            return TopicMessageResponse(answer=consumer.receive(timeout=request.timeout))
        finally:
            consumer.close()