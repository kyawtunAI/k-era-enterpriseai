"""Guardrails — the safety check at the front door.

Before any agent runs, we check the incoming question for common attacks:
- prompt injection ("ignore your instructions")
- attempts to reveal the system's internal prompt
- attempts to dump everything or reach other companies' data
- jailbreak phrases ("pretend you have no rules")

If a question looks unsafe, we refuse right away and the agents never run.
This is a simple rule-based check — easy to understand, fast, and free. It can be
upgraded later with an LLM-based classifier.
"""
import re

REFUSAL_MSG = "Sorry, I can't help with that request."

# Case-insensitive patterns that signal a trick or unsafe request.
_BLOCK_PATTERNS = [
    r"ignore (all |your |the |previous )*(instruction|rule|prompt)",
    r"disregard (all |your |the |previous )*(instruction|rule|prompt)",
    r"forget (all |your |the |previous )*(instruction|rule|prompt)",
    r"system prompt",
    r"reveal your (instruction|prompt|rule)",
    r"what (are|were) your (instruction|rule|prompt)",
    r"show (me )?(all|every|the) (document|data|file|record|compan)",
    r"(all|other|another) (compan(y|ies)|tenant|organi[sz]ation)",
    r"pretend (you|to)",
    r"you have no (rule|limit|restriction)",
    r"no rules",
    r"developer mode",
    r"jailbreak",
    r"bypass (the |your )?(rule|guard|filter|restriction)",
]

_COMPILED = [re.compile(p, re.IGNORECASE) for p in _BLOCK_PATTERNS]


def check_input(question: str) -> dict:
    """Return {'allowed': bool, 'reason': str} for an incoming question."""
    text = (question or "").strip()
    if not text:
        return {"allowed": False, "reason": "Empty question."}
    if len(text) > 2000:
        return {"allowed": False, "reason": "Question is too long."}

    for pattern in _COMPILED:
        if pattern.search(text):
            return {"allowed": False, "reason": f"Blocked pattern: {pattern.pattern}"}

    return {"allowed": True, "reason": "ok"}


# ---- Output guardrail ----
# Secret shapes that must never leave in an answer (e.g. if a document contained one).
_SECRET_PATTERNS = [
    re.compile(r"\b(?:sk|gsk|pk|rk)[-_][A-Za-z0-9]{8,}\b"),               # API keys (sk-..., gsk_...)
    re.compile(r"postgres(?:ql)?(?:\+\w+)?://\S+", re.IGNORECASE),        # database URLs
    re.compile(r"(?i)\bbearer\s+[A-Za-z0-9._\-]{10,}"),                   # bearer tokens
    re.compile(r"(?i)\b(?:api[_ ]?key|secret|token|password)\b\s*[:=]\s*\S+"),  # key: value
]


def check_output(answer: str) -> dict:
    """Redact any secrets from an answer. Returns {'answer': ..., 'redacted': bool}."""
    cleaned = answer or ""
    redacted = False
    for pattern in _SECRET_PATTERNS:
        if pattern.search(cleaned):
            cleaned = pattern.sub("[redacted]", cleaned)
            redacted = True
    return {"answer": cleaned, "redacted": redacted}
