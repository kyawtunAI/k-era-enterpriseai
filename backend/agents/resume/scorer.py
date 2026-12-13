"""Scorer agent: compare a CV to the job and give a 0-100 score + reasons.

Responsible AI: score ONLY on job-relevant skills, experience, and education. Never use
name, gender, age, nationality, or photo. This is a suggestion; a human decides.
"""
from backend.llm.openai_client import chat
from backend.agents.resume._util import parse_json

SYSTEM_PROMPT = (
    "You score how well a candidate's CV matches a job.\n"
    "Score ONLY on job-relevant skills, experience, and education.\n"
    "NEVER consider name, gender, age, nationality, address, or photo.\n"
    "You provide a suggestion; a human makes the final decision."
)


def score_candidate(cv_text: str, job_description: str) -> dict:
    """Return {'score': 0-100, 'matched_skills': [...], 'missing_skills': [...]}"""
    user = (
        "JOB DESCRIPTION:\n" + (job_description or "") + "\n\n"
        "CANDIDATE CV:\n" + (cv_text or "")[:6000] + "\n\n"
        "Return ONLY JSON with keys:\n"
        '  "score" (integer 0-100 — how well they match THIS job),\n'
        '  "matched_skills" (list of required things the candidate HAS),\n'
        '  "missing_skills" (list of required things the candidate LACKS).'
    )
    data = parse_json(chat([
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user},
    ]))
    try:
        score = max(0, min(100, int(data.get("score", 0))))
    except (TypeError, ValueError):
        score = 0
    return {
        "score": score,
        "matched_skills": data.get("matched_skills", []) or [],
        "missing_skills": data.get("missing_skills", []) or [],
    }
