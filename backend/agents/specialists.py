"""A specialist agent answers a question as the expert for one topic.

It works like the General agent, but takes on a focused persona (e.g. "the HR specialist")
so answers are sharper for bigger companies that have clear topics.
"""
from backend.retrieval.search import search
from backend.llm.openai_client import chat
from backend.agents.general_agent import DONT_KNOW


def specialist_answer(question: str, tenant_id: str, topic: str, k: int = 5,
                      role: str = "employee") -> dict:
    """Answer a question as the '<topic>' specialist, grounded in the company's docs."""
    hits = search(question, tenant_id, k=k, role=role)
    if not hits:
        return {"answer": DONT_KNOW, "sources": []}

    context = "\n\n".join(f"[Source: {h['source']}]\n{h['text']}" for h in hits)
    system_prompt = (
        f"You are the {topic} specialist for this company.\n"
        "Answer the user's question using ONLY the sources below.\n"
        f"- If the answer is not in the sources, reply exactly: \"{DONT_KNOW}\"\n"
        "- Never make up facts, numbers, or names.\n"
        "- Keep the answer short and clear.\n"
        "- End with a line 'Source: <file name>' for the file(s) you used."
    )

    reply = chat([
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": f"Sources:\n{context}\n\nQuestion: {question}"},
    ]).strip()

    if DONT_KNOW.lower() in reply.lower():
        return {"answer": DONT_KNOW, "sources": []}

    sources = list(dict.fromkeys(h["source"] for h in hits))
    return {"answer": reply, "sources": sources}
