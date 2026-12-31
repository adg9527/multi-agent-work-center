from FasApi.app.schemas.agentModel import AgentResponse
from FasApi.app.schemas.workMessageQueueModel import (
    WorkModelConsumeRequest,
    WorkModelConsumeResponse,
    WorkModelMessageQueueRequest,
    WorkModelMessageQueueResponse,
)
from AgentCenter import AgentSDKCenter
from MessageCenter import AgentLogProducer,WorkModelQueues,WorkModelConsumer
from CommonCenter import settings

class WorkMessagesQueueService:
    def PushMessageToWorkQueue(self, request: WorkModelMessageQueueRequest) -> WorkModelMessageQueueResponse:
        # producer = WorkModelQueues("task_queue", "task_queue")
        producer = WorkModelQueues(
            host=settings.RABBITMQ_HOST,
            port=settings.RABBITMQ_PORT,
            queue="task_queue",
            routing_key="task_queue",
            username=settings.RABBITMQ_USERNAME,
            password=settings.RABBITMQ_PASSWORD
            )
        try:
            producer.send_message(request.question, request.AgentName)
            return WorkModelMessageQueueResponse(answer=f"{request.question} pushed successfully")
        finally:
            producer.close()

    def ReceivedMessagesFromWorkQueue(self,request:WorkModelConsumeRequest)->WorkModelConsumeResponse:
        consumer = WorkModelConsumer(
            host=settings.RABBITMQ_HOST,
            port=settings.RABBITMQ_PORT,
            queue="task_queue",
            routing_key="task_queue",
            username=settings.RABBITMQ_USERNAME,
            password=settings.RABBITMQ_PASSWORD
        )
        producer = AgentLogProducer(
            host=settings.RABBITMQ_HOST,
            port=settings.RABBITMQ_PORT,
            username=settings.RABBITMQ_USERNAME,
            password=settings.RABBITMQ_PASSWORD
        )
        try:
            agent_sdk_center = AgentSDKCenter(producer)
            result = consumer.ConsumeOne(request.AgentName,agent_sdk_center)
            if result is None:      # 队列为空
                return WorkModelConsumeResponse()
            return WorkModelConsumeResponse(answer=result.answer, result=AgentResponse.model_validate(result))
        finally:
            consumer.close()
            producer.CloseConnection()