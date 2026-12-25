from fastapi import APIRouter
from FasApi.app.api.v1.endpoints import messRouter

router = APIRouter()
router.include_router(
    messRouter.router,
    prefix="/mess",
    tags=["work队列消费者"]
)