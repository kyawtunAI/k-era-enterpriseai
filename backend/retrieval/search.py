"""Find the most relevant chunks for a question.

The golden rule: ALWAYS filter by tenant_id inside the query, so one company can never
see another company's documents. We never fetch everything and filter afterwards.
"""
from backend.ingestion.embed_store import get_collection
from backend.llm.openai_client import embed
from backend.tenancy.rbac import visible_where

_collection = get_collection()


def search(question: str, tenant_id: str, k: int = 5, role: str = "employee") -> list[dict]:
    """Return up to k chunks matching the question — for this tenant AND this role only."""
    question_vector = embed([question])[0]

    result = _collection.query(
        query_embeddings=[question_vector],
        n_results=k,
        where=visible_where(tenant_id, role),   # <-- tenant + role filter happens HERE
    )

    # Chroma returns lists-of-lists (one per query). We sent one query, so take index 0.
    documents = result["documents"][0] if result["documents"] else []
    metadatas = result["metadatas"][0] if result["metadatas"] else []
    distances = result["distances"][0] if result.get("distances") else [None] * len(documents)

    hits = []
    for text, meta, distance in zip(documents, metadatas, distances):
        hits.append({
            "text": text,
            "source": meta.get("source"),
            "chunk": meta.get("chunk"),
            "distance": distance,   # smaller = closer match
        })
    return hits
