"""The orchestrator — built as a LangGraph graph.

The flow is a small graph of agents:

    START -> orchestrator -> (specialist OR general) -> END

- orchestrator: looks at the company's topics and decides who should answer.
- specialist:   a topic expert answers (only when a topic clearly matches).
- general:      the default agent answers (fallback, and for companies with no topics).

Each node is a plain Python function that reads/updates a shared "state" dictionary.
That is the core LangGraph idea: agents pass state along a graph.
"""
from typing import TypedDict

from langgraph.graph import StateGraph, START, END

from backend.llm.openai_client import chat
from backend.agents.general_agent import answer as general_answer
from backend.agents.specialists import specialist_answer
from backend.agents.topic_detect import get_topics
from backend.agents.verifier import verify, UNVERIFIED_MSG
from backend.guardrails.guards import check_input, check_output, REFUSAL_MSG


class AssistantState(TypedDict):
    question: str
    tenant_id: str
    role: str         # "employee" or "admin"
    route: str        # "specialist" or "general"
    topic: str        # the chosen topic (empty for general)
    answer: str
    sources: list
    verified: bool
    blocked: bool
    redacted: bool


def _choose_topic(question: str, topics: list[str]) -> str:
    """Ask the LLM to pick the best matching topic, or 'general' if none fit."""
    user = (
        f"Topics: {', '.join(topics)}\n\n"
        f"Question: {question}\n\n"
        "Reply with the single best matching topic from the list, exactly as written. "
        "If none fit, reply 'general'."
    )
    reply = chat([
        {"role": "system", "content": "You route a question to the best topic."},
        {"role": "user", "content": user},
    ]).strip()

    for topic in topics:
        if topic.lower() in reply.lower():
            return topic
    return "general"


# ---- Graph nodes ----

def guardrail_node(state: AssistantState) -> dict:
    """Front-door safety check. If the question is unsafe, refuse and stop."""
    result = check_input(state["question"])
    if result["allowed"]:
        return {"blocked": False}
    return {"answer": REFUSAL_MSG, "sources": [], "blocked": True, "verified": True}


def orchestrator_node(state: AssistantState) -> dict:
    topics = get_topics(state["tenant_id"])
    if not topics:
        return {"route": "general", "topic": ""}       # no topics -> General agent
    choice = _choose_topic(state["question"], topics)
    if choice == "general":
        return {"route": "general", "topic": ""}
    return {"route": "specialist", "topic": choice}


def general_node(state: AssistantState) -> dict:
    result = general_answer(state["question"], state["tenant_id"], role=state["role"])
    return {"answer": result["answer"], "sources": result["sources"]}


def specialist_node(state: AssistantState) -> dict:
    result = specialist_answer(state["question"], state["tenant_id"], state["topic"],
                               role=state["role"])
    return {"answer": result["answer"], "sources": result["sources"]}


def verifier_node(state: AssistantState) -> dict:
    """Check the answer is supported by the sources; if not, decline safely."""
    check = verify(state["question"], state["answer"], state["tenant_id"], role=state["role"])
    if check["ok"]:
        return {"verified": True}
    return {"answer": UNVERIFIED_MSG, "sources": [], "verified": False}


def output_guard_node(state: AssistantState) -> dict:
    """Final check before the answer leaves: redact any secrets."""
    result = check_output(state["answer"])
    return {"answer": result["answer"], "redacted": result["redacted"]}


def _guard_decider(state: AssistantState) -> str:
    return "blocked" if state.get("blocked") else "ok"


def _which_way(state: AssistantState) -> str:
    return state["route"]   # decides the next node


# ---- Build & compile the graph (once) ----

_builder = StateGraph(AssistantState)
_builder.add_node("guardrail", guardrail_node)
_builder.add_node("orchestrator", orchestrator_node)
_builder.add_node("general", general_node)
_builder.add_node("specialist", specialist_node)
_builder.add_node("verifier", verifier_node)
_builder.add_node("output_guard", output_guard_node)

# Guardrail runs first; unsafe questions stop here.
_builder.add_edge(START, "guardrail")
_builder.add_conditional_edges("guardrail", _guard_decider,
                               {"blocked": END, "ok": "orchestrator"})
_builder.add_conditional_edges("orchestrator", _which_way,
                               {"specialist": "specialist", "general": "general"})
# Both answering agents pass through the verifier, then the output guardrail.
_builder.add_edge("general", "verifier")
_builder.add_edge("specialist", "verifier")
_builder.add_edge("verifier", "output_guard")
_builder.add_edge("output_guard", END)

_graph = _builder.compile()


def run_assistant(question: str, tenant_id: str, role: str = "employee") -> dict:
    """Run the full agent graph and return the answer, sources, and who handled it."""
    final = _graph.invoke({"question": question, "tenant_id": tenant_id, "role": role})
    if final.get("blocked"):
        handled_by = "Guardrail (blocked)"
    else:
        handled_by = final.get("topic") or "General agent"
    return {
        "answer": final["answer"],
        "sources": final["sources"],
        "handled_by": handled_by,
        "verified": final.get("verified", True),
        "redacted": final.get("redacted", False),
        "blocked": bool(final.get("blocked", False)),
    }
