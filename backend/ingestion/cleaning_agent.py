"""The cleaning agent.

Turns messy extracted text into clean, readable Markdown using the LLM (Groq).

The single most important rule: it REFORMATS only. It must never change, add, or remove
any fact, number, name, date, or amount. We also keep the original text so we can always
compare.
"""
from backend.llm.openai_client import chat

SYSTEM_PROMPT = (
    "You clean up messy document text so it is easy to read.\n"
    "- Reformat it into clean, well-structured Markdown.\n"
    "- Fix broken tables, spacing, and line breaks.\n"
    "- Remove page numbers, repeated headers/footers, and navigation junk.\n"
    "\n"
    "CRITICAL RULES:\n"
    "- Do NOT change, add, or remove any fact, number, name, date, or amount.\n"
    "- Do NOT summarize or shorten. Keep ALL information.\n"
    "- Return ONLY the cleaned text — no comments, no explanations."
)


def looks_clean(text: str) -> bool:
    """Cheap check: if the text is already short and neat, skip the LLM (saves quota)."""
    return len(text) < 400 and "  " not in text and "\n\n\n" not in text


def _strip_code_fence(text: str) -> str:
    """Some models wrap output in ```markdown ... ``` — remove that if present."""
    t = text.strip()
    if t.startswith("```"):
        t = t.split("\n", 1)[1] if "\n" in t else t[3:]
        if t.rstrip().endswith("```"):
            t = t.rstrip()[:-3]
    return t.strip()


def clean(text: str, force: bool = False) -> str:
    """Return a cleaned Markdown version of the text (facts unchanged)."""
    if not force and looks_clean(text):
        return text  # already tidy — no need to spend an LLM call

    reply = chat([
        {"role": "system", "content": SYSTEM_PROMPT},
        {"role": "user", "content": text},
    ])
    return _strip_code_fence(reply)


def clean_document(text: str, force: bool = False) -> dict:
    """Clean the text but also keep the original, so you can compare later."""
    return {"clean": clean(text, force=force), "original": text}
