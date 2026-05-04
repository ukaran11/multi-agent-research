from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from ..agents.retrieval_agent import retrieval_node
from ..agents.search_agent import search_node
from ..agents.summarization_agent import summarization_node
from ..agents.supervisor import supervisor_node
from .state import AgentState


def _route_from_supervisor(state: AgentState) -> str:
    """Conditional edge: reads next_agent set by the supervisor node."""
    return state.get("next_agent", "end")


def build_graph() -> StateGraph:
    builder = StateGraph(AgentState)

    # ── Nodes ───────────────────────────────────────────────────────────
    builder.add_node("supervisor", supervisor_node)
    builder.add_node("search", search_node)
    builder.add_node("retrieval", retrieval_node)
    builder.add_node("summarization", summarization_node)

    # ── Edges ───────────────────────────────────────────────────────────
    # Always start with supervisor
    builder.add_edge(START, "supervisor")

    # Supervisor routes conditionally to any agent, or terminates
    builder.add_conditional_edges(
        "supervisor",
        _route_from_supervisor,
        {
            "search": "search",
            "retrieval": "retrieval",
            "summarization": "summarization",
            "end": END,
        },
    )

    # Sub-agents always report back to supervisor (except summarization)
    builder.add_edge("search", "supervisor")
    builder.add_edge("retrieval", "supervisor")

    # Summarization is always the terminal node
    builder.add_edge("summarization", END)

    checkpointer = MemorySaver()
    return builder.compile(checkpointer=checkpointer)


# Singleton — compiled once at import time
graph = build_graph()
