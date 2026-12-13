"""Small helper to pull a JSON object out of an LLM reply."""
import json
import re


def parse_json(text: str) -> dict:
    match = re.search(r"\{.*\}", text or "", re.S)
    if match:
        try:
            return json.loads(match.group(0))
        except Exception:
            pass
    return {}
