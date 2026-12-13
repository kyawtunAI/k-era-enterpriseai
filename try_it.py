"""Try the whole thing end to end.

This ingests every document in data/raw for a demo company, then asks some questions.
It proves the full pipeline works: read -> clean -> chunk -> store -> search -> answer.

Run:  python try_it.py
"""
from pathlib import Path

from backend.ingestion.pipeline import ingest_file
from backend.agents.general_agent import answer

TENANT = "demo"
RAW = Path("data/raw")
FILE_TYPES = {".pdf", ".docx", ".txt", ".md"}


def main():
    print("=== Step 1: Ingest all documents ===")
    for f in sorted(RAW.glob("*")):
        if f.suffix.lower() in FILE_TYPES:
            ingest_file(str(f), tenant_id=TENANT)

    print("\n=== Step 2: Ask questions ===")
    questions = [
        "How many vacation days do I get, and can I carry them over?",
        "How do I reset my password?",
        "What is the meal limit when travelling for work?",
        "What is the office dress code?",  # not in the docs -> should say 'I don't know'
    ]
    for q in questions:
        result = answer(q, tenant_id=TENANT)
        print(f"\nQ: {q}")
        print(f"A: {result['answer']}")
        if result["sources"]:
            print(f"   (sources: {', '.join(result['sources'])})")


if __name__ == "__main__":
    main()
