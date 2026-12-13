"""Observability endpoint: let an admin see recent questions for their company."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.db import get_db
from backend.models import QueryLog, User
from backend.auth.deps import require_admin

router = APIRouter()


@router.get("/logs")
def get_logs(limit: int = 20, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Recent questions asked in the admin's company, newest first."""
    rows = (
        db.query(QueryLog)
        .filter(QueryLog.tenant_id == admin.tenant_id)
        .order_by(QueryLog.created_at.desc())
        .limit(limit)
        .all()
    )
    return [
        {
            "question": r.question,
            "handled_by": r.handled_by,
            "blocked": r.blocked,
            "verified": r.verified,
            "redacted": r.redacted,
            "sources": r.num_sources,
            "latency_ms": r.latency_ms,
            "at": r.created_at.isoformat() if r.created_at else None,
        }
        for r in rows
    ]
