from fastapi import APIRouter,status

from FasApi.app.schemas.workMessageQueueModel import WorkModelMessageQueueRequest,WorkModelMessageQueueResponse
from FasApi.app.schemas.topicMessageQueueModel import TopicMessageConsumeRequest,TopicMessageRequest,TopicMessageResponse
from FasApi.app.services.topicMessageQueueService import TopicModelMessageQueueService
from FasApi.app.services.workMessageQueueService import WorkMessagesQueueService

router = APIRouter()
workConsumerService = WorkMessagesQueueService()
topicModelMessageQueueService=TopicModelMessageQueueService()

@router.post("/workconsumer",response_model=WorkModelMessageQueueResponse,status_code=status.HTTP_200_OK)
def work_consumer(request: WorkModelMessageQueueRequest)->WorkModelMessageQueueResponse:
    # return WorkConsumerResponse(answer="hello world")
    return workConsumerService.PushMessageToWorkQueue(request)

@router.post("/workproducer",response_model=WorkModelMessageQueueResponse,status_code=status.HTTP_200_OK)
def work_producer(request:WorkModelMessageQueueRequest)->WorkModelMessageQueueResponse:
    return workConsumerService.ReceivedMessagesFromWorkQueue(request)

@router.post("/topicproducer",response_model=TopicMessageResponse,status_code=status.HTTP_200_OK)
def topic_producer(request:TopicMessageRequest)->TopicMessageResponse:
    return topicModelMessageQueueService.TopicModelProducer(request)

@router.post("/topicconsumer",response_model=TopicMessageResponse,status_code=status.HTTP_200_OK)
def topic_consumer(request:TopicMessageConsumeRequest)->TopicMessageResponse:
    return topicModelMessageQueueService.TopicModelConsumer(request)
