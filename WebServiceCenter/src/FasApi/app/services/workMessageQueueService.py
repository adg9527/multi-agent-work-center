from FasApi.app.schemas.workMessageQueueModel import WorkConsumerRequest, WorkConsumerResponse
from MessageCenter import WorkModelQueues

class WorkConsumerService:
    def PushMessageToWorkQueue(self, request: WorkConsumerRequest) -> WorkConsumerResponse:
        producer = WorkModelQueues("task_queue", "task_queue")
        try:
            producer.send_message(request.question)
            return WorkConsumerResponse(answer="Message pushed successfully")
        finally:
            producer.close()
