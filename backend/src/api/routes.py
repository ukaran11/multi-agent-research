"""
FastAPI routes — single POST /research endpoint that streams SSE events.

Event types emitted:
  agent_update  {"agent": "<name>", "status": "running"|"done"}
  result        {"answer": "…", "sources": […]}
  error         {"message": "…"}
  done          (empty — signals stream end)
"""
import json
import logging
import uuid

from fastapi import APIRouter
from sse_starlette.sse import EventSourceResponse

from ..graph.builder import graph
from .schemas import ResearchRequest

logger = logging.getLogger(__name__)
router = APIRouter()

# Node names that map to user-visible pipeline steps
_AGENT_NODES = {"supervisor", "search", "retrieval", "summarization"}


@router.post("/research")
async def research(request: ResearchRequest) -> EventSourceResponse:
    """
    Stream the multi-agent research pipeline as Server-Sent Events.
    Uses astream_events (LangGraph v2) to emit both 'running' and 'done'
    status for each agent node as the pipeline executes.
    """
    thread_id = str(uuid.uuid4())
    config = {"configurable": {"thread_id": thread_id}}

    initial_state = {
        "query": request.query,
        "messages": [],
        "search_results": [],
        "retrieved_documents": [],
        "final_answer": "",
        "sources": [],
        "next_agent": "search",
        "iteration": 0,
        "thread_id": thread_id,
    }

    async def event_stream():
        try:
            async for event in graph.astream_events(
                initial_state,
                config=config,
                version="v2",
            ):
                ev_type = event["event"]
                node_name = event.get("metadata", {}).get("langgraph_node", "")

                if not node_name or node_name not in _AGENT_NODES:
                    continue

                # Node started
                if ev_type == "on_chain_start":
                    yield {
                        "event": "agent_update",
                        "data": json.dumps(
                            {"agent": node_name, "status": "running"}
                        ),
                    }

                # Node finished
                elif ev_type == "on_chain_end":
                    yield {
                        "event": "agent_update",
                        "data": json.dumps(
                            {"agent": node_name, "status": "done"}
                        ),
                    }

                    # Emit final result when summarization node completes
                    if node_name == "summarization":
                        output: dict = event.get("data", {}).get("output", {})
                        answer = output.get("final_answer", "")
                        sources = output.get("sources", [])
                        yield {
                            "event": "result",
                            "data": json.dumps(
                                {
                                    "answer": answer,
                                    "sources": [
                                        {
                                            "title": s.get("title", ""),
                                            "url": s.get("url", ""),
                                            "snippet": s.get("snippet", ""),
                                        }
                                        for s in sources
                                    ],
                                }
                            ),
                        }

        except Exception as exc:
            logger.exception(f"Pipeline error for query='{request.query}'")
            yield {
                "event": "error",
                "data": json.dumps({"message": str(exc)}),
            }

        finally:
            yield {"event": "done", "data": ""}

    return EventSourceResponse(event_stream())
