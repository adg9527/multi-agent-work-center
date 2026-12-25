from pydantic import BaseModel, Field

class WorkConsumerRequest(BaseModel):
    AgentName: str = Field(
        default="codex",
        title="Agent Name",
    )
    question: str = Field(
        title="Question",
        default="只检查当前目录的main.py文件",
    )

class WorkConsumerResponse(BaseModel):
    answer: str = Field(
        title="Answer",
        default="",
    )