from FasApi.app.schemas.workMessageQueueModel import WorkConsumerRequest, WorkConsumerResponse
from MessageCenter import WorkModelQueues
from CommonCenter import settings

class WorkMessagesQueueService:
    def PushMessageToWorkQueue(self, request: WorkConsumerRequest) -> WorkConsumerResponse:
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
            return WorkConsumerResponse(answer="Message pushed successfully")
        finally:
            producer.close()
