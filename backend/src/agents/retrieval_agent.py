"""
Retrieval agent node — fetches full page content for the top URLs found
by the search agent, via an MCP retrieval tool server.

Strategy:
  - Take the top 3 search results by score.
  - Call `fetch_url` on each via the retrieval MCP server.
  - Store cleaned text as RetrievedDocument entries.
"""
import logging
import os
import sys

from mcp import StdioServerParameters

from google.adk.agents import LlmAgent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.tools.mcp_tool.mcp_toolset import McpToolset
from google.genai.types import Content, Part
from langchain_core.messages import AIMessage

from ..config import get_settings
from ..graph.state import AgentState, RetrievedDocument

logger = logging.getLogger(__name__)
settings = get_settings()

_RETRIEVAL_INSTRUCTION = """You are a document retrieval agent.
Given a list of URLs, fetch the full text content of each URL using the
`fetch_url` tool, then return all retrieved content verbatim.

Do NOT summarize. Return a JSON array under the key "documents", each item:
  {"url": "...", "title": "...", "full_content": "..."}
"""

_session_service = InMemorySessionService()


def _resolve_server_path() -> str:
    here = os.path.dirname(__file__)
    return os.path.normpath(
        os.path.join(here, "..", "mcp_servers", "retrieval_server.py")
    )


async def retrieval_node(state: AgentState) -> dict:
    search_results = state.get("search_results", [])
    if not search_results:
        logger.warning("[RetrievalAgent] No search results to retrieve from")
        return {"retrieved_documents": []}

    # Top 3 by score
    top = sorted(search_results, key=lambda r: r.get("score", 0), reverse=True)[:3]
    urls = [r["url"] for r in top if r.get("url")]

    logger.info(f"[RetrievalAgent] Fetching {len(urls)} URLs")

    server_path = _resolve_server_path()

    toolset = McpToolset(
        connection_params=StdioServerParameters(
            command=sys.executable,
            args=[server_path],
        )
    )

    agent = LlmAgent(
        model=settings.model,
        name="retrieval_agent",
        instruction=_RETRIEVAL_INSTRUCTION,
        tools=[toolset],
    )

    runner = Runner(
        agent=agent,
        app_name="research_assistant",
        session_service=_session_service,
    )

    session = await _session_service.create_session(
        app_name="research_assistant",
        user_id="system",
    )

    url_list = "\n".join(f"- {u}" for u in urls)
    retrieved_documents: list[RetrievedDocument] = []

    try:
        async for event in runner.run_async(
            user_id="system",
            session_id=session.id,
            new_message=Content(
                role="user",
                parts=[
                    Part(
                        text=(
                            f"Fetch the full content of these URLs:\n{url_list}\n"
                            "Return results as a JSON array of documents."
                        )
                    )
                ],
            ),
        ):
            if event.is_final_response() and event.content:
                for part in event.content.parts:
                    if part.text:
                        try:
                            import json

                            start = part.text.find("[")
                            end = part.text.rfind("]") + 1
                            if start != -1 and end > start:
                                raw = json.loads(part.text[start:end])
                                retrieved_documents = [
                                    RetrievedDocument(
                                        url=d.get("url", ""),
                                        title=d.get("title", ""),
                                        full_content=d.get("full_content", ""),
                                    )
                                    for d in raw
                                    if d.get("full_content")
                                ]
                        except (json.JSONDecodeError, KeyError):
                            logger.debug("Could not parse retrieval JSON")
    finally:
        await toolset.close()

    logger.info(f"[RetrievalAgent] retrieved {len(retrieved_documents)} documents")

    return {
        "retrieved_documents": retrieved_documents,
        "messages": [
            AIMessage(
                content=f"[RetrievalAgent] Retrieved {len(retrieved_documents)} documents."
            )
        ],
    }
