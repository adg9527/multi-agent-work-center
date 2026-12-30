from FasApi.app.schemas.workMessageQueueModel import WorkModelMessageQueueRequest,WorkModelMessageQueueResponse
from AgentCenter import AgentWorkCenter,AgentSDKCenter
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
            producer.send_message(request.question)
            return WorkModelMessageQueueResponse(answer=f"{request.question} pushed successfully")
        finally:
            producer.close()

    def ReceivedMessagesFromWorkQueue(self,request:WorkModelMessageQueueRequest)->WorkModelMessageQueueResponse:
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
            agent_work_center = AgentWorkCenter(agent_sdk_center)
            message = consumer.ConsumeOne(request.AgentName,agent_work_center)
            return WorkModelMessageQueueResponse(answer=message)
        finally:
            consumer.close()
            producer.CloseConnection()