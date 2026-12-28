from collections.abc import AsyncIterable

from fastapi import APIRouter
from fastapi.sse import EventSourceResponse, ServerSentEvent

from FasApi.app.schemas.agentModel import AgentRequest
from FasApi.app.services.agentService import AgentService

agent_router = APIRouter()
agent_service = AgentService()

@agent_router.post("/agent", response_class=EventSourceResponse)
async def agent_endpoint(agent_request: AgentRequest) -> AsyncIterable[ServerSentEvent]:
    async for event in agent_service.AgentWebService(agent_request):
        yield event
