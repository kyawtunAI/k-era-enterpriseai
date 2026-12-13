"""Extractor agent: pull structured facts out of a CV.

It only extracts what's in the CV — it does not judge or score.
"""
from backend.llm.openai_client import chat
from backend.agents.resume._util import parse_json

SYSTEM_PROMPT = "You extract structured facts from a CV/resume. Do not judge or score — just extract."


def extract_profile(cv_text: str) -> dict:
    """Return {'skills': [...], 'experience_years': n, 'education': '...'} from a CV."""
    user = (
        "From this CV, extract JSON with keys:\n"
        '  "skills" (list of short skill names),\n'
        '  "experience_years" (a number, your best estimate),\n'
        '  "education" (a short string).\n'
        "Use only what is written in the CV. Return ONLY JSON.\n\n"
        "CV:\n" + (cv_text or "")[:6000]
    )
    data = parse_json(chat([
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user},
    ]))
    return {
        "skills": data.get("skills", []) or [],
        "experience_years": data.get("experience_years", 0) or 0,
        "education": data.get("education", "") or "",
    }
