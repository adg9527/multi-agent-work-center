from fastapi import APIRouter,status

from FasApi.app.services.workMessageQueueService import WorkConsumerService
from FasApi.app.schemas.workMessageQueueModel import WorkConsumerRequest, WorkConsumerResponse

router = APIRouter()
workConsumerService = WorkConsumerService()

@router.post("/workconsumer",response_model=WorkConsumerResponse,status_code=status.HTTP_201_CREATED)
def work_consumer(request: WorkConsumerRequest):
    # return WorkConsumerResponse(answer="hello world")
    return workConsumerService.PushMessageToWorkQueue(request)
