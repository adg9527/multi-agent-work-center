from fastapi import FastAPI

from FasApi.app.api.v1.router import router

app = FastAPI()

app.include_router(router, prefix="/api/v1")

@app.get("/health")
def health():
    return {"status": "healthy"}