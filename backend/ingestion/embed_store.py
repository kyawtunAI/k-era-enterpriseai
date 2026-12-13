"""Embed chunks and store them in Chroma — this builds the searchable knowledge base.

Every chunk is saved with metadata `{"tenant_id", "source", "chunk"}`. The tenant_id is
what keeps each company's data separate: every search later filters by it.

Embeddings run locally and free (see `backend/llm/openai_client.py`).
"""
import chromadb

from backend.config import settings
from backend.llm.openai_client import embed

# One shared, on-disk Chroma database + collection for all documents.
_db = chromadb.PersistentClient(path=settings.chroma_path)
_collection = _db.get_or_create_collection("docs")


def get_collection():
    """Let other modules (e.g. search) use the same collection."""
    return _collection


def store_chunks(chunks: list[str], tenant_id: str, source_name: str,
                 access_level: str = "public") -> int:
    """Embed the chunks and save them to Chroma, tagged with tenant + access level."""
    if not chunks:
        return 0

    embeddings = embed(chunks)
    ids = [f"{tenant_id}::{source_name}::{i}" for i in range(len(chunks))]
    metadatas = [
        {"tenant_id": tenant_id, "source": source_name, "chunk": i, "access_level": access_level}
        for i in range(len(chunks))
    ]

    # upsert = add or replace, so re-uploading the same file doesn't error or duplicate.
    _collection.upsert(
        ids=ids,
        documents=chunks,
        embeddings=embeddings,
        metadatas=metadatas,
    )
    return len(chunks)
