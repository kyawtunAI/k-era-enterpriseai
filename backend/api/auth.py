"""Auth endpoints: register a company, log in, invite people, accept invites, set roles.

The security model:
- Registering a company makes you its first ADMIN (owner).
- Admins invite people by email; those people join as EMPLOYEE (or admin if invited so).
- A user's role lives in the database and is read from their token on every request —
  the user can never choose or change their own role.
"""
import re
import secrets

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from backend.config import settings
from backend.db import get_db
from backend.models import Tenant, User, Invite
from backend.auth.security import hash_password, verify_password, create_access_token
from backend.auth.deps import get_current_user, require_admin
from backend.email_util import send_email, email_configured

router = APIRouter(prefix="/auth")


def _invite_email_html(company_name, role, inviter, accept_url, decline_url, code):
    return f"""
    <div style="font-family:Inter,Arial,sans-serif;max-width:520px;margin:auto;color:#111322">
      <h2 style="color:#111322">You're invited to join {company_name}</h2>
      <p>{inviter} has invited you to join <b>{company_name}</b> on
      K-Era EnterpriseAI as <b>{role}</b>.</p>
      <p style="margin:24px 0">
        <a href="{accept_url}" style="background:#F59E0B;color:#422006;text-decoration:none;
           font-weight:600;padding:11px 20px;border-radius:9px;margin-right:10px">Accept invitation</a>
        <a href="{decline_url}" style="background:#f3f4f6;color:#374151;text-decoration:none;
           font-weight:600;padding:11px 20px;border-radius:9px">Decline</a>
      </p>
      <p>Or enter this invite code on the login page (the "Invite" tab):</p>
      <p style="font-family:monospace;font-size:16px;background:#f3f4f6;padding:10px 12px;
         border-radius:8px;word-break:break-all">{code}</p>
      <p style="color:#6B7280;font-size:12px">If you didn't expect this, you can ignore this email.</p>
    </div>"""


def _slug(name: str) -> str:
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return s or "company"


# ---------- Register a company (you become admin) ----------
class RegisterCompany(BaseModel):
    company_name: str
    company_info: str = ""
    email: str
    password: str


@router.post("/register-company")
def register_company(body: RegisterCompany, db: Session = Depends(get_db)):
    email = body.email.strip().lower()
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=400, detail="That email is already registered")

    # Make a unique company id from the name.
    base = _slug(body.company_name)
    tenant_id, n = base, 1
    while db.get(Tenant, tenant_id):
        n += 1
        tenant_id = f"{base}-{n}"

    db.add(Tenant(id=tenant_id, name=body.company_name, info=body.company_info))
    db.flush()
    user = User(email=email, password_hash=hash_password(body.password),
                tenant_id=tenant_id, role="admin")
    db.add(user)
    db.commit()
    db.refresh(user)
    return {"token": create_access_token(user.id), "role": "admin",
            "tenant_id": tenant_id, "company_name": body.company_name}


# ---------- Log in ----------
class Login(BaseModel):
    email: str
    password: str


@router.post("/login")
def login(body: Login, db: Session = Depends(get_db)):
    email = body.email.strip().lower()
    user = db.query(User).filter(User.email == email).first()
    if not user or not verify_password(body.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Wrong email or password")
    return {"token": create_access_token(user.id), "role": user.role,
            "tenant_id": user.tenant_id}


# ---------- Who am I ----------
@router.get("/me")
def me(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    tenant = db.get(Tenant, user.tenant_id)
    return {"email": user.email, "role": user.role, "tenant_id": user.tenant_id,
            "company_name": tenant.name if tenant else user.tenant_id}


# ---------- Invite someone (admin only) ----------
# Roles a person can hold. "employee" is kept for backward compatibility (= staff).
ASSIGNABLE_ROLES = ("admin", "hr", "marketing", "staff", "employee")


class InviteReq(BaseModel):
    email: str
    role: str = "staff"


@router.post("/invite")
def invite(body: InviteReq, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    email = body.email.strip().lower()
    role = body.role if body.role in ASSIGNABLE_ROLES else "staff"
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=400, detail="That email is already a user")

    token = secrets.token_urlsafe(24)
    db.add(Invite(email=email, tenant_id=admin.tenant_id, role=role, token=token, status="pending"))
    db.commit()

    # Build the accept / decline links and email the invitation.
    tenant = db.get(Tenant, admin.tenant_id)
    company_name = tenant.name if tenant else admin.tenant_id
    accept_url = f"{settings.app_base_url}/?invite={token}"
    decline_url = f"{settings.app_base_url}/auth/decline/{token}"
    html = _invite_email_html(company_name, role, admin.email, accept_url, decline_url, token)
    emailed = send_email(email, f"Invitation to join {company_name}", html)

    return {"email": email, "role": role, "invite_token": token,
            "emailed": emailed, "accept_url": accept_url}


@router.get("/invite/{token}")
def invite_info(token: str, db: Session = Depends(get_db)):
    inv = db.query(Invite).filter(Invite.token == token, Invite.status == "pending").first()
    if inv is None:
        raise HTTPException(status_code=404, detail="Invalid, used, or declined invite")
    tenant = db.get(Tenant, inv.tenant_id)
    return {"email": inv.email, "role": inv.role,
            "company_name": tenant.name if tenant else inv.tenant_id}


# ---------- Accept an invite (create your account) ----------
class AcceptReq(BaseModel):
    token: str
    password: str


@router.post("/accept-invite")
def accept_invite(body: AcceptReq, db: Session = Depends(get_db)):
    inv = db.query(Invite).filter(Invite.token == body.token, Invite.status == "pending").first()
    if inv is None:
        raise HTTPException(status_code=400, detail="Invalid, used, or declined invite")
    if db.query(User).filter(User.email == inv.email).first():
        raise HTTPException(status_code=400, detail="Email already registered")

    user = User(email=inv.email, password_hash=hash_password(body.password),
                tenant_id=inv.tenant_id, role=inv.role)
    db.add(user)
    inv.accepted = True
    inv.status = "accepted"
    db.commit()
    db.refresh(user)
    return {"token": create_access_token(user.id), "role": user.role,
            "tenant_id": user.tenant_id}


@router.get("/decline/{token}", response_class=HTMLResponse)
def decline_invite(token: str, db: Session = Depends(get_db)):
    """A public link the invitee clicks to decline. Records the decline for the admin."""
    inv = db.query(Invite).filter(Invite.token == token).first()
    tenant = db.get(Tenant, inv.tenant_id) if inv else None
    company = tenant.name if tenant else "the company"

    if inv is None or inv.status == "accepted":
        message = "This invitation is no longer valid."
    else:
        inv.status = "declined"
        db.commit()
        message = f"You have declined the invitation to join {company}. Thank you — the admin has been notified."

    return HTMLResponse(f"""
      <div style="font-family:system-ui,Arial,sans-serif;max-width:480px;margin:80px auto;text-align:center;color:#111322">
        <h2>Invitation declined</h2>
        <p style="color:#4B5563">{message}</p>
      </div>""")


# ---------- List company users (admin only) ----------
@router.get("/users")
def list_users(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    rows = db.query(User).filter(User.tenant_id == admin.tenant_id).order_by(User.created_at).all()
    return [{"email": u.email, "role": u.role} for u in rows]


# ---------- List invitations + their status (admin only) ----------
@router.get("/invites")
def list_invites(admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    rows = (db.query(Invite).filter(Invite.tenant_id == admin.tenant_id)
            .order_by(Invite.created_at.desc()).all())
    return [{"email": i.email, "role": i.role, "status": i.status} for i in rows]


# ---------- Promote / demote (admin only) ----------
class SetRole(BaseModel):
    email: str
    role: str


@router.post("/set-role")
def set_role(body: SetRole, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    if body.role not in ASSIGNABLE_ROLES:
        raise HTTPException(status_code=400, detail="Invalid role")
    target = db.query(User).filter(
        User.email == body.email.strip().lower(), User.tenant_id == admin.tenant_id
    ).first()
    if target is None:
        raise HTTPException(status_code=404, detail="User is not in your company")

    # Never leave a company without an admin.
    if target.role == "admin" and body.role != "admin":
        admin_count = db.query(User).filter(
            User.tenant_id == admin.tenant_id, User.role == "admin"
        ).count()
        if admin_count <= 1:
            raise HTTPException(status_code=400, detail="A company must keep at least one admin")

    target.role = body.role
    db.commit()
    return {"email": target.email, "role": target.role}
