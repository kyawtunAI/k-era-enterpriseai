"""Status endpoints: check an upload, and list the signed-in user's company uploads."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.db import get_db
from backend.models import Upload, User
from backend.auth.deps import get_current_user

router = APIRouter()


def _to_dict(record: Upload) -> dict:
    return {
        "id": record.id,
        "filename": record.filename,
        "status": record.status,   # processing | ready | failed
        "chunks": record.chunks,
    }


@router.get("/status/{upload_id}")
def get_status(upload_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Is this upload ready yet? (Only for the user's own company.)"""
    record = db.get(Upload, upload_id)
    if record is None or record.tenant_id != user.tenant_id:
        raise HTTPException(status_code=404, detail="Upload not found")
    return _to_dict(record)


@router.get("/uploads")
def list_uploads(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """List all uploads for the signed-in user's company, newest first."""
    rows = (
        db.query(Upload)
        .filter(Upload.tenant_id == user.tenant_id)
        .order_by(Upload.created_at.desc())
        .all()
    )
    return [_to_dict(r) for r in rows]
