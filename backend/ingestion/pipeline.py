"""The ingestion pipeline: turn one uploaded file into searchable knowledge.

One call does the whole journey:
    extract text -> clean it -> split into chunks -> embed & store (tagged with tenant).

The upload endpoint and the background worker will both just call `ingest_file(...)`.
"""
from pathlib import Path

from backend.ingestion.extract import extract_text
from backend.ingestion.cleaning_agent import clean
from backend.ingestion.chunk import chunk_text
from backend.ingestion.embed_store import store_chunks


def ingest_file(file_path, tenant_id: str, access_level: str = "public",
                verbose: bool = True) -> dict:
    """Process one file end to end and store it under the given tenant."""
    name = Path(file_path).name

    def log(msg: str):
        if verbose:
            print(f"[{name}] {msg}")

    log("extracting text...")
    text = extract_text(file_path)

    log("cleaning...")
    text = clean(text)  # short/tidy files skip the LLM automatically

    log("chunking...")
    chunks = chunk_text(text)

    log(f"storing {len(chunks)} chunk(s)...")
    count = store_chunks(chunks, tenant_id=tenant_id, source_name=name, access_level=access_level)

    log(f"done — {count} chunk(s) stored for tenant '{tenant_id}'.")
    return {"source": name, "tenant_id": tenant_id, "chunks": count}
