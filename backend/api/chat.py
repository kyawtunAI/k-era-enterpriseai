"""Chat endpoint: ask a question over the web and get an answer with sources.

The company and role come from the LOGGED-IN USER (their token), never from the request.
Every question is also logged (for observability) so admins can see what's happening.
"""
import asyncio
import json
import time

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from backend.agents.orchestrator import run_assistant
from backend.auth.deps import get_current_user
from backend.db import get_db
from backend.models import User, QueryLog

router = APIRouter()


class ChatRequest(BaseModel):
    question: str


def _log_query(db: Session, user: User, question: str, result: dict, latency_ms: int) -> None:
    db.add(QueryLog(
        tenant_id=user.tenant_id,
        role=user.role,
        question=question[:2000],
        handled_by=result.get("handled_by", ""),
        blocked=result.get("blocked", False),
        verified=result.get("verified", True),
        redacted=result.get("redacted", False),
        num_sources=len(result.get("sources") or []),
        latency_ms=latency_ms,
    ))
    db.commit()


@router.post("/chat")
def chat(request: ChatRequest, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Answer the question, and record a log line about how it was handled."""
    start = time.perf_counter()
    result = run_assistant(request.question, tenant_id=user.tenant_id, role=user.role)
    latency_ms = int((time.perf_counter() - start) * 1000)

    _log_query(db, user, request.question, result, latency_ms)
    return result


@router.post("/chat/stream")
async def chat_stream(request: ChatRequest, user: User = Depends(get_current_user),
                      db: Session = Depends(get_db)):
    """Same answer as /chat, but streamed word-by-word (ChatGPT-style typing).

    The full safety pipeline (guardrail -> route -> generate -> verify -> redact) runs
    FIRST on a worker thread, so what we stream is already the final, verified answer.
    """
    start = time.perf_counter()
    result = await run_in_threadpool(run_assistant, request.question, user.tenant_id, user.role)
    latency_ms = int((time.perf_counter() - start) * 1000)
    await run_in_threadpool(_log_query, db, user, request.question, result, latency_ms)

    async def event_gen():
        answer = result.get("answer", "")
        words = answer.split(" ")
        for i, w in enumerate(words):
            chunk = w if i == 0 else " " + w
            yield f"data: {json.dumps({'delta': chunk})}\n\n"
            await asyncio.sleep(0.018)
        meta = {
            "done": True,
            "handled_by": result.get("handled_by", ""),
            "sources": result.get("sources", []),
            "verified": result.get("verified", True),
            "redacted": result.get("redacted", False),
            "blocked": result.get("blocked", False),
        }
        yield f"data: {json.dumps(meta)}\n\n"

    return StreamingResponse(event_gen(), media_type="text/event-stream",
                             headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
