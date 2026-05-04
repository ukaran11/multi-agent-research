from pydantic import BaseModel, Field


class ResearchRequest(BaseModel):
    query: str = Field(..., min_length=3, max_length=500)


class Source(BaseModel):
    title: str
    url: str
    snippet: str


class AgentUpdateEvent(BaseModel):
    type: str = "agent_update"
    agent: str
    status: str  # "running" | "done"


class ResultEvent(BaseModel):
    type: str = "result"
    answer: str
    sources: list[Source]


class ErrorEvent(BaseModel):
    type: str = "error"
    message: str
