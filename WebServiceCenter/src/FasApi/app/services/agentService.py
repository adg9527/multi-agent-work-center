import asyncio
import json
import logging
from collections.abc import AsyncIterator

from fastapi.encoders import jsonable_encoder
from fastapi.sse import ServerSentEvent, format_sse_event

from AgentCenter import AgentError, AgentErrorCode, AgentSDKCenter, AgentStatus
from MessageCenter import AgentLogProducer

from FasApi.app.schemas.agentModel import AgentRequest, AgentResponse, AgentStreamResponse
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
    def RunAgent(self, agentRequest: AgentRequest, on_event=None) -> AgentResponse:
        """运行 Agent 直到结束，返回统一格式的结果；运行出错也返回结果，不抛异常"""
        producer = AgentLogProducer(
            host=settings.RABBITMQ_HOST,
            port=settings.RABBITMQ_PORT,
            username=settings.RABBITMQ_USERNAME,
            password=settings.RABBITMQ_PASSWORD
        )       # 负责把 Agent 日志发到 RabbitMQ
        try:
            center = AgentSDKCenter(producer, on_event=on_event)
            result = center.run_agent(agentRequest.AgentName, agentRequest.question)
            return AgentResponse.model_validate(result)
        except ClientDisconnected:
            raise
        except Exception as e:
            logger.exception("Agent 运行失败")
            return AgentResponse(
                agent=agentRequest.AgentName,
                question=agentRequest.question,
                error=AgentError(code=AgentErrorCode.INTERNAL_ERROR, message=f"{type(e).__name__}: {e}"),
            )
        finally:
            try:
                producer.CloseConnection()
            except Exception:       # 关闭日志连接失败不能影响已经得到的结果
                logger.warning("关闭日志连接失败", exc_info=True)

    async def AgentWebService(self, agentRequest: AgentRequest) -> AsyncIterator[bytes]:
        """边运行边返回：若干个 text / reasoning / tool 事件，最后一个 result 事件；每个事件都是统一格式"""
        loop = asyncio.get_running_loop()
        events: asyncio.Queue[ServerSentEvent | None] = asyncio.Queue()
        disconnected = False

        def send(event: ServerSentEvent | None):
            loop.call_soon_threadsafe(events.put_nowait, event)

        def on_event(event_type: str, content: str):
            if disconnected:
                raise ClientDisconnected()
            send(ServerSentEvent(event=event_type, data=AgentStreamResponse(
                type=event_type,
                content=content,
                agent=agentRequest.AgentName,
                question=agentRequest.question,
                status=AgentStatus.RUNNING,
            )))

        # Agent 放在单独线程里运行：uvicorn --reload 在 Windows 上的事件循环不能启动子进程，
        # 而三个 Agent 都要启动子进程；run_agent 会在线程里新建可用的事件循环
        def run():
            try:
                response = self.RunAgent(agentRequest, on_event)
                # success 由 status 得出，不能作为参数传入
                send(ServerSentEvent(event="result", data=AgentStreamResponse(
                    type="result", **response.model_dump(exclude={"success"})
                )))
            except ClientDisconnected:
                pass
            finally:
                send(None)      # 无论如何都要结束流，否则调用方会一直等

        loop.run_in_executor(None, run)
        try:
            while (event := await events.get()) is not None:
                yield serialize_sse(event)
        finally:
            disconnected = True
