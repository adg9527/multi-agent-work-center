from fastapi import APIRouter
from .endpoints import messRouter
from .endpoints import agentRouter

router = APIRouter()
router.include_router(
    messRouter.router,
    prefix="/mess",
    tags=["work队列消费者"]
)
router.include_router(
    agentRouter.agent_router,
    prefix="/agent",
    tags=["agent服务"]
)