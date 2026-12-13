"""Find the main topics in a company's documents.

This lets the assistant create specialists that match each company's real content
(e.g. "Product, Onboarding, Legal") instead of a fixed HR/IT/Finance list. The topics
are saved per company in the database.
"""
import json
import re

from backend.llm.openai_client import chat
from backend.ingestion.embed_store import get_collection
from backend.db import SessionLocal
from backend.models import TenantProfile

SYSTEM_PROMPT = "You read samples from a company's documents and list their main topics."


def _gather_text(tenant_id: str, max_chars: int = 4000) -> str:
    """Collect a sample of this company's document text from Chroma."""
    data = get_collection().get(where={"tenant_id": tenant_id})
    docs = data.get("documents") or []
    metas = data.get("metadatas") or []

    text = ""
    for meta, doc in zip(metas, docs):
        text += f"\n[File: {meta.get('source')}]\n{doc}\n"
        if len(text) >= max_chars:
            break
    return text[:max_chars]


def _parse_topics(reply: str) -> list[str]:
    """Pull a clean list of topic strings out of the model's reply."""
    match = re.search(r"\[.*\]", reply, re.S)
    if match:
        try:
            return [str(t).strip() for t in json.loads(match.group(0)) if str(t).strip()]
        except Exception:
            pass
    # fallback: split on commas / new lines
    parts = re.split(r"[\n,]", reply)
    return [p.strip("-*• ").strip() for p in parts if p.strip()][:6]


def detect_topics(tenant_id: str) -> list[str]:
    """Detect the main topics for a company, save them, and return the list."""
    sample = _gather_text(tenant_id)
    if not sample.strip():
        return []

    user_message = (
        "Here are samples from a company's documents:\n"
        f"{sample}\n\n"
        "List the 3 to 6 main topics these documents cover. Each topic is 1-3 words.\n"
        'Return ONLY a JSON array of strings, e.g. ["HR", "IT", "Finance"].'
    )
    reply = chat([
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user_message},
    ])
    topics = _parse_topics(reply)

    # Save (or update) this company's topics in the database.
    db = SessionLocal()
    try:
        profile = db.query(TenantProfile).filter(TenantProfile.tenant_id == tenant_id).first()
        if profile is None:
            db.add(TenantProfile(tenant_id=tenant_id, topics=topics))
        else:
            profile.topics = topics
        db.commit()
    finally:
        db.close()

    return topics


def get_topics(tenant_id: str) -> list[str]:
    """Read a company's saved topics from the database (empty list if none yet)."""
    db = SessionLocal()
    try:
        profile = db.query(TenantProfile).filter(TenantProfile.tenant_id == tenant_id).first()
        return list(profile.topics) if profile and profile.topics else []
    finally:
        db.close()
