import asyncio
import json
import logging
from collections.abc import AsyncIterator

from fastapi.encoders import jsonable_encoder
from fastapi.sse import ServerSentEvent, format_sse_event

from AgentCenter import AgentSDKCenter, AgentWorkCenter
from MessageCenter import AgentLogProducer

from FasApi.app.schemas.agentModel import AgentRequest, AgentResponse, AgentStreamChunk
from CommonCenter import settings

logger = logging.getLogger(__name__)


class ClientDisconnected(Exception):
    """调用方已断开，用来中止还在运行的 Agent"""


def serialize_sse(event: ServerSentEvent) -> bytes:
    """把 ServerSentEvent 编码成 SSE 文本字节，供 StreamingResponse 输出。"""
    if event.raw_data is not None:
        data_str = event.raw_data
    elif event.data is not None:
        if hasattr(event.data, "model_dump_json"):
            data_str = event.data.model_dump_json()
        else:
            data_str = json.dumps(jsonable_encoder(event.data), ensure_ascii=False)
    else:
        data_str = None
    return format_sse_event(
        data_str=data_str,
        event=event.event,
        id=event.id,
        retry=event.retry,
        comment=event.comment,
    )


class AgentService:
    async def AgentWebService(self, agentRequest: AgentRequest) -> AsyncIterator[bytes]:
        """边运行边返回：若干个 text / reasoning / tool 事件，最后一个 result 事件"""
        loop = asyncio.get_running_loop()
        events: asyncio.Queue[ServerSentEvent | None] = asyncio.Queue()
        disconnected = False

        def send(event: ServerSentEvent | None):
            loop.call_soon_threadsafe(events.put_nowait, event)

        def on_event(event_type: str, content: str):
            if disconnected:
                raise ClientDisconnected()
            send(ServerSentEvent(event=event_type, data=AgentStreamChunk(content=content)))

        # Agent 放在单独线程里运行：uvicorn --reload 在 Windows 上的事件循环不能启动子进程，
        # 而三个 Agent 都要启动子进程；run_agent 会在线程里新建可用的事件循环
        def run():
            producer = AgentLogProducer(
                host=settings.RABBITMQ_HOST,
                port=settings.RABBITMQ_PORT,
                username=settings.RABBITMQ_USERNAME,
                password=settings.RABBITMQ_PASSWORD
            )       # 负责把 Agent 日志发到 RabbitMQ
            try:
                center = AgentWorkCenter(AgentSDKCenter(producer, on_event=on_event))
                result = center.run_agent(agentRequest.AgentName, agentRequest.question)
                response = AgentResponse.model_validate(result)
            except Exception as e:
                if disconnected:
                    return
                # 响应头已经发出，不能再改成 500，所以把错误放进 result 事件
                logger.exception("Agent 运行失败")
                response = AgentResponse(
                    agent=agentRequest.AgentName,
                    question=agentRequest.question,
                    success=False,
                    error=f"{type(e).__name__}: {e}",
                )
            finally:
                producer.CloseConnection()
            send(ServerSentEvent(event="result", data=response))
            send(None)

        loop.run_in_executor(None, run)
        try:
            while (event := await events.get()) is not None:
                yield serialize_sse(event)
        finally:
            disconnected = True
