from pydantic import BaseModel, Field


class AgentQuestion(BaseModel):
    question: str = Field(min_length=3, max_length=500)


class RequestMessage(BaseModel):
    question: str = Field(min_length=1, max_length=500)  # short enough for "y" or "no"
