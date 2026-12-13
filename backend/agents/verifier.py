"""The verifier agent — the safety net against made-up answers.

After an answer is written, the verifier re-reads the company's sources and asks:
"Is every fact in this answer actually supported by the sources?" If not, the app
declines instead of risking a wrong answer.
"""
from backend.retrieval.search import search
from backend.llm.openai_client import chat
from backend.agents.general_agent import DONT_KNOW

# Shown when the verifier is not confident the answer is supported.
UNVERIFIED_MSG = (
    "I'm not fully confident this is supported by the company documents, so I'd rather "
    "not answer."
)


def verify(question: str, answer: str, tenant_id: str, k: int = 5, role: str = "employee") -> dict:
    """Return {'ok': bool, 'reason': str}: is the answer supported by the sources?"""
    # A "don't know" answer makes no claims, so there's nothing to check.
    if DONT_KNOW.lower() in answer.lower():
        return {"ok": True, "reason": "No claims to verify."}

    hits = search(question, tenant_id, k=k, role=role)
    context = "\n\n".join(f"[Source: {h['source']}]\n{h['text']}" for h in hits)

    user = (
        f"SOURCES:\n{context}\n\n"
        f"ANSWER:\n{answer}\n\n"
        "Is every fact in the ANSWER supported by the SOURCES? "
        'Reply "YES" if fully supported, otherwise reply "NO" and a short reason.'
    )
    reply = chat([
        {"role": "system", "content": "You check whether an answer is supported by sources."},
        {"role": "user", "content": user},
    ]).strip()

    ok = reply.upper().startswith("YES")
    return {"ok": ok, "reason": reply}
