"""Direct messages between people in the same company."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import or_, and_
from sqlalchemy.orm import Session

from backend.db import get_db
from backend.models import Message, User
from backend.auth.deps import get_current_user

router = APIRouter(prefix="/messages")


@router.get("/contacts")
def contacts(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Everyone else in the company you can message."""
    rows = (db.query(User).filter(User.tenant_id == user.tenant_id, User.id != user.id)
            .order_by(User.role.desc(), User.email).all())
    return [{"id": u.id, "email": u.email, "role": u.role} for u in rows]


@router.get("/thread/{other_id}")
def thread(other_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Messages between me and another person, oldest first."""
    rows = (db.query(Message)
            .filter(Message.tenant_id == user.tenant_id,
                    or_(and_(Message.sender_id == user.id, Message.recipient_id == other_id),
                        and_(Message.sender_id == other_id, Message.recipient_id == user.id)))
            .order_by(Message.created_at.asc()).all())
    return [{"id": m.id, "from_me": m.sender_id == user.id, "body": m.body,
             "created_at": m.created_at.isoformat() if m.created_at else None} for m in rows]


@router.get("/inbound")
def inbound(after_id: int = 0, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Messages sent TO me with id greater than after_id (for live notifications)."""
    rows = (db.query(Message)
            .filter(Message.tenant_id == user.tenant_id, Message.recipient_id == user.id,
                    Message.id > after_id)
            .order_by(Message.id.asc()).all())
    return [{"id": m.id, "sender_id": m.sender_id, "sender_email": m.sender_email,
             "body": m.body, "created_at": m.created_at.isoformat() if m.created_at else None}
            for m in rows]


class SendMsg(BaseModel):
    to_user_id: int
    body: str


@router.post("")
def send_message(body: SendMsg, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if not body.body.strip():
        raise HTTPException(status_code=400, detail="Message is empty")
    other = db.get(User, body.to_user_id)
    if other is None or other.tenant_id != user.tenant_id:
        raise HTTPException(status_code=404, detail="Recipient not found in your company")
    m = Message(tenant_id=user.tenant_id, sender_id=user.id, sender_email=user.email,
                recipient_id=other.id, recipient_email=other.email, body=body.body.strip())
    db.add(m); db.commit(); db.refresh(m)
    return {"id": m.id, "from_me": True, "body": m.body,
            "created_at": m.created_at.isoformat() if m.created_at else None}
