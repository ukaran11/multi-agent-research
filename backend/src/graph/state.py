from typing import Annotated, Literal

from langchain_core.messages import BaseMessage
from langgraph.graph.message import add_messages
from typing_extensions import TypedDict


class Source(TypedDict):
    title: str
    url: str
    snippet: str


class SearchResult(TypedDict):
    title: str
    url: str
    content: str
    score: float


class RetrievedDocument(TypedDict):
    url: str
    title: str
    full_content: str


class AgentState(TypedDict):
    # Append-only message log shared across all agents
    messages: Annotated[list[BaseMessage], add_messages]

    # Core query
    query: str

    # Accumulated data
    search_results: list[SearchResult]
    retrieved_documents: list[RetrievedDocument]

    # Final outputs
    final_answer: str
    sources: list[Source]

    # Routing
    next_agent: Literal["search", "retrieval", "summarization", "end"]
    iteration: int

    # Session tracking
    thread_id: str
