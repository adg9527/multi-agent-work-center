from pydantic import BaseModel, Field

class WorkModelMessageQueueRequest(BaseModel):
    AgentName: str = Field(
        default="codex",
        title="Agent Name",
    )
    question: str = Field(
        title="Question",
        default="只检查当前目录的main.py文件",
    )

class WorkModelMessageQueueResponse(BaseModel):
    answer: str = Field(
        title="Answer",
        default="",
    )