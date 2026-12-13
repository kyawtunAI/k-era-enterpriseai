"""Company events with voting (admins create; everyone votes)."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.db import get_db
from backend.models import Event, EventVote, User
from backend.auth.deps import get_current_user, require_admin

router = APIRouter(prefix="/events")
CHOICES = {"yes", "maybe", "no"}


@router.get("")
def list_events(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Events for the company with vote tallies and the current user's vote."""
    events = (db.query(Event).filter(Event.tenant_id == user.tenant_id)
              .order_by(Event.created_at.desc()).all())
    out = []
    for e in events:
        votes = db.query(EventVote).filter(EventVote.event_id == e.id).all()
        tally = {"yes": 0, "maybe": 0, "no": 0}
        my = ""
        for v in votes:
            tally[v.choice] = tally.get(v.choice, 0) + 1
            if v.user_id == user.id:
                my = v.choice
        out.append({"id": e.id, "title": e.title, "description": e.description,
                    "event_date": e.event_date, "tally": tally, "my_vote": my})
    return out


class EventReq(BaseModel):
    title: str
    description: str = ""
    event_date: str = ""


@router.post("")
def create_event(body: EventReq, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    if not body.title.strip():
        raise HTTPException(status_code=400, detail="Title is required")
    e = Event(tenant_id=admin.tenant_id, title=body.title.strip(),
              description=body.description, event_date=body.event_date)
    db.add(e); db.commit(); db.refresh(e)
    return {"id": e.id, "title": e.title}


class VoteReq(BaseModel):
    choice: str   # yes | maybe | no


@router.post("/{event_id}/vote")
def vote(event_id: int, body: VoteReq, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    if body.choice not in CHOICES:
        raise HTTPException(status_code=400, detail="choice must be yes, maybe, or no")
    e = db.get(Event, event_id)
    if e is None or e.tenant_id != user.tenant_id:
        raise HTTPException(status_code=404, detail="Event not found")
    existing = (db.query(EventVote)
                .filter(EventVote.event_id == event_id, EventVote.user_id == user.id).first())
    if existing:
        existing.choice = body.choice
    else:
        db.add(EventVote(event_id=event_id, user_id=user.id, choice=body.choice))
    db.commit()
    return {"status": "ok", "choice": body.choice}


@router.delete("/{event_id}")
def delete_event(event_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    e = db.get(Event, event_id)
    if e is None or e.tenant_id != admin.tenant_id:
        raise HTTPException(status_code=404, detail="Event not found")
    db.query(EventVote).filter(EventVote.event_id == event_id).delete()
    db.delete(e); db.commit()
    return {"status": "deleted", "id": event_id}
