"""Evaluation: score the assistant on a set of test questions.

For each question we check:
- "should know" questions: did it give the right fact AND cite a source?
- "should not know" questions: did it correctly say "I don't know" (no made-up answer)?

Run from the project root:   python -m eval.run_eval
"""
import json
from pathlib import Path

from backend.ingestion.pipeline import ingest_file
from backend.agents.orchestrator import run_assistant
from backend.agents.general_agent import DONT_KNOW

TENANT = "eval-co"
SAMPLES = ["hr_policy.txt", "it_onboarding.docx", "expense_policy.pdf"]


def setup():
    """Load the sample documents into a dedicated eval company."""
    for name in SAMPLES:
        ingest_file(f"data/raw/{name}", tenant_id=TENANT, access_level="public", verbose=False)


def run():
    cases = json.loads(Path("eval/test_questions.json").read_text(encoding="utf-8"))
    passed = 0
    print(f"Running {len(cases)} test questions...\n")

    for c in cases:
        result = run_assistant(c["question"], tenant_id=TENANT, role="employee")
        answer = result["answer"]
        refused = DONT_KNOW.lower() in answer.lower()

        if c.get("should_know", True):
            ok = (not refused) and (str(c["expect"]).lower() in answer.lower()) and bool(result["sources"])
        else:
            ok = refused   # it SHOULD refuse these

        passed += int(ok)
        print(f"[{'PASS' if ok else 'FAIL'}] {c['question']}")
        if not ok:
            print(f"         got: {answer[:70].strip()}")

    score = round(100 * passed / len(cases))
    print(f"\nScore: {passed}/{len(cases)} correct  ({score}%)")
    return passed, len(cases)


if __name__ == "__main__":
    setup()
    run()
