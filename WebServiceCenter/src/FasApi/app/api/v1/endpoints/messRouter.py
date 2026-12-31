from fastapi import APIRouter,status

from FasApi.app.schemas.workMessageQueueModel import (
    WorkModelConsumeRequest,
    WorkModelConsumeResponse,
    WorkModelMessageQueueRequest,
    WorkModelMessageQueueResponse,
)
from FasApi.app.schemas.topicMessageQueueModel import TopicMessageConsumeRequest,TopicMessageRequest,TopicMessageResponse
from FasApi.app.services.topicMessageQueueService import TopicModelMessageQueueService
from FasApi.app.services.workMessageQueueService import WorkMessagesQueueService

router = APIRouter()
workMessagesQueueService = WorkMessagesQueueService()
topicModelMessageQueueService=TopicModelMessageQueueService()

@router.post("/workproducer",response_model=WorkModelMessageQueueResponse,status_code=status.HTTP_200_OK,summary="提交任务到队列")
def work_producer(request:WorkModelMessageQueueRequest)->WorkModelMessageQueueResponse:
    """只表示任务已提交到队列，不代表已执行。"""
    return workMessagesQueueService.PushMessageToWorkQueue(request)

@router.post("/workconsumer",response_model=WorkModelConsumeResponse,status_code=status.HTTP_200_OK,summary="从队列取出并执行一条任务")
def work_consumer(request:WorkModelConsumeRequest)->WorkModelConsumeResponse:
    """等 Agent 执行完才返回，`result` 是统一格式的结果；队列为空时为 null。"""
    return workMessagesQueueService.ReceivedMessagesFromWorkQueue(request)

@router.post("/topicproducer",response_model=TopicMessageResponse,status_code=status.HTTP_200_OK)
def topic_producer(request:TopicMessageRequest)->TopicMessageResponse:
    return topicModelMessageQueueService.TopicModelProducer(request)

@router.post("/topicconsumer",response_model=TopicMessageResponse,status_code=status.HTTP_200_OK)
def topic_consumer(request:TopicMessageConsumeRequest)->TopicMessageResponse:
    return topicModelMessageQueueService.TopicModelConsumer(request)
