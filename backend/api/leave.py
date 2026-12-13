"""Leave requests.

- Any member can submit a leave request and see their own requests + status.
- Admins see all requests for the company and can approve or deny them.
"""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.db import get_db
from backend.models import LeaveRequest, User
from backend.auth.deps import get_current_user, require_admin

router = APIRouter(prefix="/leave")


def _dict(r: LeaveRequest) -> dict:
    return {
        "id": r.id, "user_email": r.user_email, "leave_type": r.leave_type,
        "start_date": r.start_date, "end_date": r.end_date, "reason": r.reason,
        "status": r.status, "admin_note": r.admin_note,
        "created_at": r.created_at.isoformat() if r.created_at else None,
    }


class LeaveReq(BaseModel):
    leave_type: str = "Vacation"
    start_date: str
    end_date: str
    reason: str = ""


@router.post("")
def create_leave(body: LeaveReq, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not body.start_date or not body.end_date:
        raise HTTPException(status_code=400, detail="Start and end dates are required")
    r = LeaveRequest(tenant_id=user.tenant_id, user_id=user.id, user_email=user.email,
                     leave_type=body.leave_type, start_date=body.start_date,
                     end_date=body.end_date, reason=body.reason, status="pending")
    db.add(r); db.commit(); db.refresh(r)
    return _dict(r)


@router.get("/mine")
def my_leave(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = (db.query(LeaveRequest).filter(LeaveRequest.user_id == user.id)
            .order_by(LeaveRequest.created_at.desc()).all())
    return [_dict(r) for r in rows]


@router.get("")
def all_leave(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    rows = (db.query(LeaveRequest).filter(LeaveRequest.tenant_id == admin.tenant_id)
            .order_by(LeaveRequest.created_at.desc()).all())
    return [_dict(r) for r in rows]


class Decision(BaseModel):
    decision: str          # "approved" or "denied"
    note: str = ""


@router.post("/{req_id}/decision")
def decide_leave(req_id: int, body: Decision, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    if body.decision not in ("approved", "denied"):
        raise HTTPException(status_code=400, detail="decision must be 'approved' or 'denied'")
    r = db.get(LeaveRequest, req_id)
    if r is None or r.tenant_id != admin.tenant_id:
        raise HTTPException(status_code=404, detail="Request not found")
    r.status = body.decision
    r.admin_note = body.note
    db.commit(); db.refresh(r)
    return _dict(r)
