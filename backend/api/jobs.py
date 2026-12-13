"""Job endpoints (admin only): create a job, list jobs, open/close a job.

Creating a job generates a unique public `apply_code`. The public apply link is
`/apply/<apply_code>` — candidates use it to submit a CV (built in Step K3).
"""
import secrets

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.db import get_db
from backend.models import JobPosting, Candidate, User
from backend.auth.deps import require_roles

router = APIRouter(prefix="/jobs")

# Recruitment is available to Admins and HR.
require_recruiter = require_roles("admin", "hr")


class JobReq(BaseModel):
    title: str
    description: str


def _job_dict(job: JobPosting, db: Session) -> dict:
    # pull candidate scores once; derive an AI-match summary + a pipeline funnel from them
    scores = [
        r[0] for r in db.query(Candidate.score).filter(Candidate.job_id == job.id).all()
        if r[0] is not None
    ]
    count = db.query(Candidate).filter(Candidate.job_id == job.id).count()
    top = max(scores) if scores else 0
    avg = round(sum(scores) / len(scores)) if scores else 0
    funnel = {
        "applied": count,
        "screen": sum(1 for s in scores if s >= 40),
        "interview": sum(1 for s in scores if s >= 70),
        "offer": sum(1 for s in scores if s >= 85),
    }
    return {
        "id": job.id,
        "title": job.title,
        "description": job.description,
        "apply_code": job.apply_code,
        "apply_path": f"/apply/{job.apply_code}",   # full link = site origin + this
        "is_open": job.is_open,
        "candidates": count,
        "top_score": top,       # best AI match % for this role
        "avg_score": avg,       # average AI match %
        "funnel": funnel,       # applied / screen / interview / offer (derived from scores)
        "created_at": job.created_at.isoformat() if job.created_at else None,
    }


def _get_owned(job_id: int, user: User, db: Session) -> JobPosting:
    job = db.get(JobPosting, job_id)
    if job is None or job.tenant_id != user.tenant_id:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@router.post("")
def create_job(body: JobReq, user: User = Depends(require_recruiter), db: Session = Depends(get_db)):
    """Create a job and generate its public apply code."""
    code = secrets.token_urlsafe(8)
    while db.query(JobPosting).filter(JobPosting.apply_code == code).first():
        code = secrets.token_urlsafe(8)

    job = JobPosting(tenant_id=user.tenant_id, title=body.title,
                     description=body.description, apply_code=code)
    db.add(job)
    db.commit()
    db.refresh(job)
    return _job_dict(job, db)


@router.get("")
def list_jobs(user: User = Depends(require_recruiter), db: Session = Depends(get_db)):
    """List the company's jobs, newest first. Any employee can view; only admins manage."""
    jobs = (
        db.query(JobPosting)
        .filter(JobPosting.tenant_id == user.tenant_id)
        .order_by(JobPosting.created_at.desc())
        .all()
    )
    return [_job_dict(j, db) for j in jobs]


@router.post("/{job_id}/open")
def open_job(job_id: int, user: User = Depends(require_recruiter), db: Session = Depends(get_db)):
    job = _get_owned(job_id, user, db)
    job.is_open = True
    db.commit()
    db.refresh(job)
    return _job_dict(job, db)


@router.post("/{job_id}/close")
def close_job(job_id: int, user: User = Depends(require_recruiter), db: Session = Depends(get_db)):
    job = _get_owned(job_id, user, db)
    job.is_open = False
    db.commit()
    db.refresh(job)
    return _job_dict(job, db)


@router.delete("/{job_id}")
def delete_job(job_id: int, user: User = Depends(require_recruiter), db: Session = Depends(get_db)):
    """Admin/HR only: permanently delete a job and all of its candidates."""
    job = _get_owned(job_id, user, db)
    db.query(Candidate).filter(Candidate.job_id == job.id).delete(synchronize_session=False)
    db.delete(job)
    db.commit()
    return {"status": "deleted", "id": job_id}


@router.get("/{job_id}/candidates")
def job_candidates(job_id: int, user: User = Depends(require_recruiter), db: Session = Depends(get_db)):
    """Candidates for a job, ranked best-first (highest score)."""
    job = _get_owned(job_id, user, db)
    rows = (
        db.query(Candidate)
        .filter(Candidate.job_id == job.id)
        .order_by(Candidate.score.desc(), Candidate.created_at.desc())
        .all()
    )
    return {
        "job": _job_dict(job, db),
        "candidates": [
            {
                "id": c.id,
                "name": c.name,
                "email": c.email,
                "score": c.score,
                "matched_skills": c.matched_skills,
                "missing_skills": c.missing_skills,
                "summary": c.summary,
                "status": c.status,
            }
            for c in rows
        ],
    }
