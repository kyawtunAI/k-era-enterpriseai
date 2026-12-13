"""The General agent — the default brain that answers a question from the documents.

It finds the best chunks (search), then asks the LLM to answer using ONLY those chunks,
with citations. If the answer isn't in the documents, it says so instead of guessing.
This one agent is enough for a small company with no departments.
"""
from backend.retrieval.search import search
from backend.llm.openai_client import chat

DONT_KNOW = "I don't know based on the company documents."

SYSTEM_PROMPT = (
    "You are a helpful company assistant.\n"
    "Answer the user's question using ONLY the sources provided below.\n"
    "Rules:\n"
    f"- If the answer is not in the sources, reply exactly: \"{DONT_KNOW}\"\n"
    "- Never make up facts, numbers, or names.\n"
    "- Keep the answer short and clear.\n"
    "- At the end, add a line 'Source: <file name>' for the file(s) you used."
)


def answer(question: str, tenant_id: str, k: int = 5, role: str = "employee") -> dict:
    """Return {'answer': ..., 'sources': [...]} for a question, grounded in the docs."""
    hits = search(question, tenant_id, k=k, role=role)

    # No documents for this tenant (or nothing found) -> don't guess.
    if not hits:
        return {"answer": DONT_KNOW, "sources": []}

    # Build the context block the LLM will read.
    context = "\n\n".join(f"[Source: {h['source']}]\n{h['text']}" for h in hits)
    user_message = f"Sources:\n{context}\n\nQuestion: {question}"

    reply = chat([
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_message},
    ]).strip()

    # If the model couldn't answer from the docs, show a clean "don't know" with no sources.
    if DONT_KNOW.lower() in reply.lower():
        return {"answer": DONT_KNOW, "sources": []}

    # Unique source names we retrieved (kept in order).
    sources = list(dict.fromkeys(h["source"] for h in hits))
    return {"answer": reply, "sources": sources}
