from pydantic import BaseModel, Field


class SearchIn(BaseModel):
    question: str = Field(min_length=3, max_length=500)


class PassageOut(BaseModel):
    title: str
    document_code: str
    version: str
    section: str
    page: int
    filename: str
    text: str
    score: float


class SearchOut(BaseModel):
    found: bool
    message: str
    passages: list[PassageOut]


class AnswerOut(BaseModel):
    answered: bool
    answer: str
    sources: list[PassageOut]


class IngestOut(BaseModel):
    documents: int
    passages: int
