from fastapi import APIRouter,status

from FasApi.app.services.workMessageQueueService import WorkMessagesQueueService
from FasApi.app.schemas.workMessageQueueModel import WorkConsumerRequest, WorkConsumerResponse

router = APIRouter()
workConsumerService = WorkMessagesQueueService()

@router.post("/workconsumer",response_model=WorkConsumerResponse,status_code=status.HTTP_200_OK)
def work_consumer(request: WorkConsumerRequest):
    # return WorkConsumerResponse(answer="hello world")
    return workConsumerService.PushMessageToWorkQueue(request)
