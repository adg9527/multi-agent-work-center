from fastapi import APIRouter
from fastapi.sse import EventSourceResponse, ServerSentEvent
from fastapi.responses import StreamingResponse

from FasApi.app.schemas.agentModel import AgentRequest, AgentResponse
from FasApi.app.services.agentService import AgentService

agent_router = APIRouter()
agent_service = AgentService()


# @agent_router.post("/agent", response_class=EventSourceResponse)
# async def agent_endpoint(agent_request: AgentRequest) -> AsyncIterable[ServerSentEvent]:
#     async for event in agent_service.AgentWebService(agent_request):
#         yield event


# 用普通 def：FastAPI 会放到线程里执行，Agent 运行期间不会卡住其他请求
@agent_router.post("/run", response_model=AgentResponse, summary="运行 Agent，结束后返回 JSON")
def agent_run_endpoint(agent_request: AgentRequest) -> AgentResponse:
    """等 Agent 运行结束后，一次性返回统一格式的结果。任务是否成功看 `status`。"""
    return agent_service.RunAgent(agent_request)


STREAM_EXAMPLE = """event: text
data: {"agent":"claude","question":"hello","status":"running","answer":"","error":null,"session_id":null,"duration_ms":null,"usage":null,"type":"text","content":"你好","success":false}

event: result
data: {"agent":"claude","question":"hello","status":"succeeded","answer":"你好","error":null,"session_id":"s1","duration_ms":8200,"usage":null,"type":"result","content":"","success":true}

"""


@agent_router.post(
    "/agent",
    summary="运行 Agent，边运行边返回（SSE）",
    response_class=StreamingResponse,
    responses={200: {
        "description": "SSE 事件流，每个事件都是统一格式：若干 text / reasoning / tool 事件（status 为 running），最后一个 result 事件是完整结果",
        "content": {"text/event-stream": {"schema": {"type": "string"}, "example": STREAM_EXAMPLE}},
    }},
)
async def agent_endpoint(agent_request: AgentRequest):
    return StreamingResponse(
        agent_service.AgentWebService(agent_request),
        media_type="text/event-stream"
    )
    # async for event in agent_service.AgentWebService(agent_request):
    #     yield event
