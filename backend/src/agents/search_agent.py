"""
Search agent node — uses Google ADK LlmAgent backed by an MCP search tool server.

Flow:
  1.  Spawn the search MCP server as a subprocess (stdio transport).
  2.  Build an ADK LlmAgent with the MCPToolset.
  3.  Run the agent; it will call `web_search` as needed.
  4.  Parse structured results from the tool responses.
  5.  Return updated state with search_results.
"""
import json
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
from ..graph.state import AgentState, SearchResult

logger = logging.getLogger(__name__)
settings = get_settings()

_SEARCH_INSTRUCTION = """You are a research search agent.
Your sole job: search the web for the most relevant, authoritative information
for the given query using the `web_search` tool.

Requirements:
- Perform 1–2 targeted searches.
- Return results as a JSON array under the key "results", each item having:
  title, url, content, score (0–1).
- Prefer recent, primary sources.
- Do NOT summarize — just gather raw data.
"""

_session_service = InMemorySessionService()


def _mcp_server_env() -> dict[str, str]:
    env = os.environ.copy()
    env["TAVILY_API_KEY"] = settings.tavily_api_key
    return env


def _resolve_server_path() -> str:
    """Return absolute path to the search MCP server script."""
    here = os.path.dirname(__file__)
    return os.path.normpath(os.path.join(here, "..", "mcp_servers", "search_server.py"))


async def search_node(state: AgentState) -> dict:
    query = state["query"]
    logger.info(f"[SearchAgent] query='{query}'")

    server_path = _resolve_server_path()

    toolset = McpToolset(
        connection_params=StdioServerParameters(
            command=sys.executable,
            args=[server_path],
            env=_mcp_server_env(),
        )
    )

    agent = LlmAgent(
        model=settings.model,
        name="search_agent",
        instruction=_SEARCH_INSTRUCTION,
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

    search_results: list[SearchResult] = []
    agent_summary = ""

    try:
        async for event in runner.run_async(
            user_id="system",
            session_id=session.id,
            new_message=Content(
                role="user",
                parts=[Part(text=f"Search for information about: {query}")],
            ),
        ):
            if event.is_final_response() and event.content:
                for part in event.content.parts:
                    if part.text:
                        agent_summary = part.text
                        # Agent is instructed to embed JSON in its final response
                        try:
                            start = part.text.find("[")
                            end = part.text.rfind("]") + 1
                            if start != -1 and end > start:
                                raw = json.loads(part.text[start:end])
                                search_results = [
                                    SearchResult(
                                        title=r.get("title", ""),
                                        url=r.get("url", ""),
                                        content=r.get("content", ""),
                                        score=float(r.get("score", 0.8)),
                                    )
                                    for r in raw
                                    if r.get("url")
                                ]
                        except (json.JSONDecodeError, KeyError, ValueError):
                            logger.debug("Could not parse JSON from agent response")
    finally:
        await toolset.close()

    if not search_results:
        logger.warning("[SearchAgent] No structured results; returning empty list")

    logger.info(f"[SearchAgent] found {len(search_results)} results")

    return {
        "search_results": search_results,
        "messages": [
            AIMessage(
                content=f"[SearchAgent] Found {len(search_results)} results.\n{agent_summary}"
            )
        ],
    }
