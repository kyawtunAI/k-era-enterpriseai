"""The resume-scanning pipeline, built as a LangGraph graph.

    START -> extract -> score -> summarize -> END

Each node is a small agent that updates a shared state. `scan_resume` runs the whole
pipeline for one CV and returns the score, matched/missing skills, and a summary.
"""
from typing import TypedDict

from langgraph.graph import StateGraph, START, END

from backend.agents.resume.extractor import extract_profile
from backend.agents.resume.scorer import score_candidate
from backend.agents.resume.summarizer import summarize


class ResumeState(TypedDict):
    cv_text: str
    job_description: str
    skills: list
    experience_years: object
    education: str
    score: int
    matched_skills: list
    missing_skills: list
    summary: str


def extract_node(state: ResumeState) -> dict:
    p = extract_profile(state["cv_text"])
    return {"skills": p["skills"], "experience_years": p["experience_years"], "education": p["education"]}


def score_node(state: ResumeState) -> dict:
    s = score_candidate(state["cv_text"], state["job_description"])
    return {"score": s["score"], "matched_skills": s["matched_skills"], "missing_skills": s["missing_skills"]}


def summarize_node(state: ResumeState) -> dict:
    summary = summarize(
        state["job_description"],
        {"score": state["score"], "matched_skills": state["matched_skills"], "missing_skills": state["missing_skills"]},
        {"skills": state["skills"], "experience_years": state["experience_years"]},
    )
    return {"summary": summary}


_builder = StateGraph(ResumeState)
_builder.add_node("extract", extract_node)
_builder.add_node("score", score_node)
_builder.add_node("summarize", summarize_node)
_builder.add_edge(START, "extract")
_builder.add_edge("extract", "score")
_builder.add_edge("score", "summarize")
_builder.add_edge("summarize", END)
_graph = _builder.compile()


def scan_resume(cv_text: str, job_description: str) -> dict:
    """Run the full scan for one CV and return the result."""
    final = _graph.invoke({"cv_text": cv_text, "job_description": job_description})
    return {
        "score": final["score"],
        "matched_skills": final["matched_skills"],
        "missing_skills": final["missing_skills"],
        "summary": final["summary"],
        "skills": final["skills"],
        "experience_years": final["experience_years"],
        "education": final["education"],
    }
