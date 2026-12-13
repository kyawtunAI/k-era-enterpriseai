"""Public apply endpoints (NO login) — candidates submit a CV to a job.

Because these are public, we guard them carefully:
- the apply code must belong to a real, OPEN job,
- only PDF / Word / text files, up to 5 MB.

A candidate row is created with status "processing"; the AI scan runs later (Step K5).
"""
import secrets
import time
from pathlib import Path

from fastapi import APIRouter, UploadFile, File, Form, Depends, BackgroundTasks, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from backend.config import settings
from backend.db import get_db, SessionLocal
from backend.models import JobPosting, Candidate, QueryLog
from backend.ingestion.extract import extract_text
from backend.agents.resume.pipeline import scan_resume

router = APIRouter()

ALLOWED_TYPES = {".pdf", ".docx", ".txt", ".md"}
MAX_BYTES = 5 * 1024 * 1024  # 5 MB
APPLY_PAGE = Path(__file__).resolve().parent.parent.parent / "frontend" / "apply.html"


def _job_by_code(apply_code: str, db: Session) -> JobPosting:
    job = db.query(JobPosting).filter(JobPosting.apply_code == apply_code).first()
    if job is None:
        raise HTTPException(status_code=404, detail="This application link is not valid")
    return job


def _scan_candidate(candidate_id: int, cv_path: str, job_description: str):
    """Background: read the CV, run the scanning agents, and save the result."""
    db = SessionLocal()
    start = time.perf_counter()
    try:
        candidate = db.get(Candidate, candidate_id)
        if candidate is None:
            return
        try:
            cv_text = extract_text(cv_path)
            result = scan_resume(cv_text, job_description)
            candidate.score = result["score"]
            candidate.matched_skills = result["matched_skills"]
            candidate.missing_skills = result["missing_skills"]
            candidate.summary = result["summary"]
            candidate.status = "scored"
        except Exception:
            candidate.status = "failed"
        db.commit()

        # Observability: log each scan so it shows up in admin "Recent activity".
        latency_ms = int((time.perf_counter() - start) * 1000)
        db.add(QueryLog(
            tenant_id=candidate.tenant_id, role="system",
            question=f"Resume scan: {candidate.name} (score {candidate.score})"[:2000],
            handled_by="Resume scan", blocked=False, verified=True, redacted=False,
            num_sources=0, latency_ms=latency_ms,
        ))
        db.commit()
    finally:
        db.close()


@router.get("/apply/{apply_code}")
def apply_page(apply_code: str):
    """Serve the public apply page (the page reads the code from its own URL)."""
    return FileResponse(APPLY_PAGE, headers={"Cache-Control": "no-store"})


@router.get("/apply/{apply_code}/info")
def apply_info(apply_code: str, db: Session = Depends(get_db)):
    """Job details shown on the apply page."""
    job = _job_by_code(apply_code, db)
    return {"title": job.title, "description": job.description, "is_open": job.is_open}


@router.post("/apply/{apply_code}")
async def apply_submit(
    apply_code: str,
    background_tasks: BackgroundTasks,
    name: str = Form(...),
    email: str = Form(...),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    """Receive a candidate's CV for a job."""
    job = _job_by_code(apply_code, db)
    if not job.is_open:
        raise HTTPException(status_code=400, detail="This job is no longer accepting applications")

    suffix = Path(file.filename).suffix.lower()
    if suffix not in ALLOWED_TYPES:
        raise HTTPException(status_code=400, detail=f"Please upload a PDF or Word file (got '{suffix}')")

    contents = await file.read()
    if len(contents) > MAX_BYTES:
        raise HTTPException(status_code=400, detail="File is too large (max 5 MB)")
    if not name.strip() or not email.strip():
        raise HTTPException(status_code=400, detail="Name and email are required")

    # Save the CV under the company's folder.
    cv_dir = Path(settings.raw_files_path) / job.tenant_id / "cv"
    cv_dir.mkdir(parents=True, exist_ok=True)
    cv_name = f"{secrets.token_hex(4)}_{file.filename}"
    cv_path = cv_dir / cv_name
    cv_path.write_bytes(contents)

    candidate = Candidate(
        tenant_id=job.tenant_id, job_id=job.id,
        name=name.strip()[:200], email=email.strip()[:255],
        cv_filename=cv_name, status="processing",
    )
    db.add(candidate)
    db.commit()
    db.refresh(candidate)

    # Scan the CV in the background, then return right away.
    background_tasks.add_task(_scan_candidate, candidate.id, str(cv_path), job.description)

    return {"status": "received", "candidate_id": candidate.id}
