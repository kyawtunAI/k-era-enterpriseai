"""Marketing AI (Admins + Marketing role only).

- POST /marketing/plan : generate a professional campaign plan from a short brief.
- POST /marketing/ask  : a marketing research/advice chat (ask anything about marketing).

Both use the Groq LLM's own knowledge (no live web). Trends are the model's analysis.
"""
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.db import get_db
from backend.llm.openai_client import chat
from backend.models import User, Tenant
from backend.auth.deps import require_roles

router = APIRouter(prefix="/marketing")

require_marketer = require_roles("admin", "marketing")


def _company_name(db: Session, tenant_id: str) -> str:
    t = db.get(Tenant, tenant_id)
    return t.name if t else "the company"


class PlanReq(BaseModel):
    product: str                 # what we're promoting
    goal: str = ""               # e.g. awareness, launch, more signups
    audience: str = ""           # optional target audience
    budget: str = ""             # optional budget
    notes: str = ""              # any extra context


@router.post("/plan")
def plan(body: PlanReq, user: User = Depends(require_marketer), db: Session = Depends(get_db)):
    company = _company_name(db, user.tenant_id)
    brief = (
        f"Company: {company}\n"
        f"Product/service to promote: {body.product}\n"
        f"Campaign goal: {body.goal or 'not specified'}\n"
        f"Target audience: {body.audience or 'suggest the best fit'}\n"
        f"Budget: {body.budget or 'not specified'}\n"
        f"Extra notes: {body.notes or 'none'}\n"
    )
    system = (
        "You are a senior marketing strategist at a top agency. Produce a professional, "
        "actionable marketing campaign plan in clean Markdown. First do brief market research "
        "from your own knowledge (industry trends, audience behaviour, competitors' typical "
        "moves) and state clearly it is AI analysis, not live data. Then give the plan using "
        "these sections with ## headings: Executive Summary, Market Trends & Insights, "
        "Target Audience, Positioning & Key Message, Channels & Tactics, Content Ideas, "
        "Campaign Timeline (phases), Budget Allocation, KPIs & Success Metrics, Risks & "
        "Mitigations. Be concrete and specific. Prefer short paragraphs and bullet lists; use a "
        "Markdown table only for genuinely tabular data (keep it to 3-4 columns). Never use HTML "
        "tags like <br> — use normal Markdown line breaks and bullets instead."
    )
    answer = chat([
        {"role": "system", "content": system},
        {"role": "user", "content": "Create a marketing campaign plan.\n\n" + brief},
    ])
    return {"plan": answer}


class ChatTurn(BaseModel):
    role: str          # "user" or "assistant"
    content: str


class AskReq(BaseModel):
    question: str
    history: list[ChatTurn] = []   # prior turns, oldest first (for a multi-turn chat)


@router.post("/ask")
def ask(body: AskReq, user: User = Depends(require_marketer), db: Session = Depends(get_db)):
    company = _company_name(db, user.tenant_id)
    system = (
        f"You are an expert marketing advisor helping the team at {company}. You are in an "
        "ongoing chat, so use the earlier messages for context and answer follow-up questions "
        "naturally. Answer marketing questions (strategy, trends, channels, copywriting, "
        "branding, campaigns, metrics) clearly and practically in Markdown. If you reference "
        "trends, note it is your own analysis, not live web data. Keep answers focused and "
        "actionable. Prefer short paragraphs and bullet lists; use a Markdown table only for "
        "genuinely tabular data (3-4 columns max). Never use HTML tags like <br>."
    )
    messages = [{"role": "system", "content": system}]
    # keep the last ~10 turns so the model has context without blowing up tokens
    for turn in body.history[-10:]:
        role = "assistant" if turn.role == "assistant" else "user"
        messages.append({"role": role, "content": turn.content})
    messages.append({"role": "user", "content": body.question})
    answer = chat(messages)
    return {"answer": answer}
