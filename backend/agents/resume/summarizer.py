"""Summarizer agent: write a short, neutral verdict for the admin to read."""
from backend.llm.openai_client import chat

SYSTEM_PROMPT = (
    "You write a short, neutral hiring summary for a human reviewer. "
    "Base it ONLY on skills and experience. It is a suggestion, not a decision."
)


def summarize(job_description: str, score_info: dict, profile: dict) -> str:
    """Return a 2-3 sentence verdict with a suggested action."""
    user = (
        f"Job (short): {(job_description or '')[:800]}\n"
        f"Score: {score_info.get('score')}/100\n"
        f"Matched skills: {score_info.get('matched_skills')}\n"
        f"Missing skills: {score_info.get('missing_skills')}\n"
        f"Candidate skills: {profile.get('skills')}\n"
        f"Experience (years): {profile.get('experience_years')}\n\n"
        "Write 2-3 sentences: strengths, gaps, and a suggested action "
        "(Shortlist / Maybe / Reject)."
    )
    return chat([
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": user},
    ]).strip()
