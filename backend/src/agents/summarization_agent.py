"""
Summarization agent node — uses Google ADK LlmAgent (no external tools)
to synthesize all gathered data into a final structured answer.

Output:
  - final_answer: markdown-formatted answer with inline citations [1], [2], …
  - sources: deduplicated list of Source objects
"""
import logging

from google.adk.agents import LlmAgent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai.types import Content, Part
from langchain_core.messages import AIMessage

from ..config import get_settings
from ..graph.state import AgentState, Source

logger = logging.getLogger(__name__)
settings = get_settings()

_SUMMARIZATION_INSTRUCTION = """You are an expert research synthesizer.
Given a query, web search results, and retrieved document content, produce:

1. A thorough, well-structured answer in Markdown.
   - Use headers (##) for main sections.
   - Cite sources inline as [1], [2], etc.
   - Be factual — only state what the sources support.
2. A "Sources" section at the end:
   [1] Title — URL
   [2] Title — URL

Quality standards:
- Comprehensive but concise (aim for 300–600 words).
- Neutral and objective tone.
- Structured for readability.
"""

_session_service = InMemorySessionService()


def _build_context(state: AgentState) -> str:
    parts = [f"## Research Query\n{state['query']}\n"]

    search_results = state.get("search_results", [])
    if search_results:
        parts.append("## Web Search Results")
        for i, r in enumerate(search_results, 1):
            parts.append(f"[{i}] **{r['title']}**\nURL: {r['url']}\n{r['content']}\n")

    retrieved_docs = state.get("retrieved_documents", [])
    if retrieved_docs:
        parts.append("## Retrieved Document Content")
        for i, d in enumerate(retrieved_docs, 1):
            truncated = d["full_content"][:3000]
            parts.append(f"### Document {i}: {d['title']}\nURL: {d['url']}\n{truncated}\n")

    return "\n".join(parts)


async def summarization_node(state: AgentState) -> dict:
    logger.info("[SummarizationAgent] synthesizing final answer")

    agent = LlmAgent(
        model=settings.model,
        name="summarization_agent",
        instruction=_SUMMARIZATION_INSTRUCTION,
        # No tools — pure reasoning over provided context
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

    context = _build_context(state)
    final_answer = ""

    async for event in runner.run_async(
        user_id="system",
        session_id=session.id,
        new_message=Content(
            role="user",
            parts=[Part(text=context)],
        ),
    ):
        if event.is_final_response() and event.content:
            for part in event.content.parts:
                if part.text:
                    final_answer += part.text

    # Build deduplicated source list from search + retrieved docs
    seen_urls: set[str] = set()
    sources: list[Source] = []

    for r in state.get("search_results", []):
        if r["url"] not in seen_urls:
            seen_urls.add(r["url"])
            sources.append(
                Source(
                    title=r["title"],
                    url=r["url"],
                    snippet=r["content"][:200],
                )
            )

    for d in state.get("retrieved_documents", []):
        if d["url"] not in seen_urls:
            seen_urls.add(d["url"])
            sources.append(
                Source(
                    title=d["title"],
                    url=d["url"],
                    snippet=d["full_content"][:200],
                )
            )

    logger.info(
        f"[SummarizationAgent] answer length={len(final_answer)}, sources={len(sources)}"
    )

    return {
        "final_answer": final_answer,
        "sources": sources,
        "messages": [AIMessage(content=final_answer)],
    }
