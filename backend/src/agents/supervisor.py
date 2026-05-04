"""
Supervisor node — stateless router using hard rules + LLM fallback.

Decision priority:
  1. Hard limits (iteration cap) → summarization
  2. No search results yet      → search
  3. No retrieved docs yet      → retrieval
  4. Enough data present        → LLM decides (summarization | end)
"""
import json
import logging

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_google_genai import ChatGoogleGenerativeAI

from ..config import get_settings
from ..graph.state import AgentState

logger = logging.getLogger(__name__)
settings = get_settings()

_SYSTEM_PROMPT = """You are a research supervisor.
Given the current state of a research task, decide which agent to invoke next.

Agents available:
- search        → gather raw web results (first step)
- retrieval     → fetch full document content from found URLs (second step)
- summarization → synthesize all gathered data into a final answer (last step)
- end           → abort if query is unanswerable

Respond ONLY with valid JSON:
{"next": "<agent>", "reason": "<one concise sentence>"}
"""

_llm: ChatGoogleGenerativeAI | None = None


def _get_llm() -> ChatGoogleGenerativeAI:
    global _llm
    if _llm is None:
        _llm = ChatGoogleGenerativeAI(
            model=settings.model,
            temperature=0,
            google_api_key=settings.google_api_key,
        )
    return _llm


async def supervisor_node(state: AgentState) -> dict:
    iteration = state.get("iteration", 0)
    search_results = state.get("search_results", [])
    retrieved_docs = state.get("retrieved_documents", [])

    # ── Hard rules (no LLM cost) ────────────────────────────────────────
    if iteration >= 5:
        logger.info("Supervisor: iteration cap reached → summarization")
        return {"next_agent": "summarization", "iteration": iteration + 1}

    if not search_results:
        logger.info("Supervisor: no search results → search")
        return {"next_agent": "search", "iteration": iteration + 1}

    if not retrieved_docs:
        logger.info("Supervisor: no retrieved docs → retrieval")
        return {"next_agent": "retrieval", "iteration": iteration + 1}

    # ── LLM routing for nuanced multi-hop decisions ─────────────────────
    context = (
        f"Query: {state['query']}\n"
        f"Search results: {len(search_results)} items\n"
        f"Retrieved documents: {len(retrieved_docs)} items\n"
        f"Iteration: {iteration}\n"
        "Based on this, what should happen next?"
    )

    try:
        llm = _get_llm()
        response = await llm.ainvoke(
            [
                SystemMessage(content=_SYSTEM_PROMPT),
                HumanMessage(content=context),
            ]
        )
        raw = response.content.strip()
        # Strip markdown code fences if present  (e.g. ```json ... ```)
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
            raw = raw.strip()
        decision = json.loads(raw)
        next_agent = decision.get("next", "summarization")
        reason = decision.get("reason", "")
        logger.info(f"Supervisor LLM decision: {next_agent} — {reason}")
    except Exception as exc:
        logger.warning(f"Supervisor LLM failed ({exc}), defaulting to summarization")
        next_agent = "summarization"

    return {
        "next_agent": next_agent,
        "iteration": iteration + 1,
        "messages": [AIMessage(content=f"[Supervisor] Routing to: {next_agent}")],
    }
