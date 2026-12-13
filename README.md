# Enterprise Knowledge Assistant

A self-serve, multi-agent AI assistant. A company uploads its documents, the system
cleans and indexes them, and employees get trustworthy answers backed by real sources,
with each company data kept fully separate.

**Stack:** OpenAI SDK (GPT + embeddings) - Chroma - FastAPI - Celery - Next.js - Langfuse.

See [PROJECT_OUTLINE.md](PROJECT_OUTLINE.md) for the full design, features, and phase
plan.

## Quick start (backend)

```bash
python -m venv .venv
.venv\Scripts\activate         # Windows
pip install -r requirements.txt
copy .env.example .env         # then add your OpenAI key
uvicorn backend.main:app --reload
```

Open http://localhost:8000/health to check it runs.

## Build order

Follow the phases in the outline: Phase 0 (upload + clean + store) first.