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

from google.oauth2 import id_token as google_id_token
from google.auth.transport import requests as google_requests

from backend.config import settings
from backend.db import get_db
from backend.models import Tenant, User, Invite
from backend.auth.security import create_access_token
from backend.auth.deps import get_current_user, require_admin
from backend.email_util import send_email, email_configured

router = APIRouter(prefix="/auth")


def _verify_google(id_token_str: str) -> dict:
    """Verify a Google ID token and return the verified profile (email, name, ...).

    Raises if the token is invalid or the email is not verified by Google.
    """
    if not settings.google_client_id:
        raise HTTPException(status_code=500, detail="Google sign-in is not configured on the server")
    try:
        info = google_id_token.verify_oauth2_token(
            id_token_str, google_requests.Request(), settings.google_client_id
        )
    except Exception:
        raise HTTPException(status_code=401, detail="Google sign-in failed. Please try again.")
    if not info.get("email") or not info.get("email_verified"):
        raise HTTPException(status_code=401, detail="Your Google email could not be verified")
    return info


@router.get("/config")
def auth_config():
    """Public: lets the web UI know which Google client to use."""
    return {"google_client_id": settings.google_client_id}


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


# ---------- Register a company (you become admin) — via Google ----------
class GoogleRegister(BaseModel):
    id_token: str
    company_name: str
    company_info: str = ""


@router.post("/google/register-company")
def google_register_company(body: GoogleRegister, db: Session = Depends(get_db)):
    info = _verify_google(body.id_token)
    email = info["email"].strip().lower()
    if not body.company_name.strip():
        raise HTTPException(status_code=400, detail="Company name is required")
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=400, detail="That Google account is already registered")

    # Make a unique company id from the name.
    base = _slug(body.company_name)
    tenant_id, n = base, 1
    while db.get(Tenant, tenant_id):
        n += 1
        tenant_id = f"{base}-{n}"

    db.add(Tenant(id=tenant_id, name=body.company_name.strip(), info=body.company_info))
    db.flush()
    user = User(email=email, password_hash="", tenant_id=tenant_id, role="admin")
    db.add(user)
    db.commit()
    db.refresh(user)
    return {"token": create_access_token(user.id), "role": "admin",
            "tenant_id": tenant_id, "company_name": body.company_name.strip()}


# ---------- Log in — via Google ----------
class GoogleLogin(BaseModel):
    id_token: str


@router.post("/google/login")
def google_login(body: GoogleLogin, db: Session = Depends(get_db)):
    info = _verify_google(body.id_token)
    email = info["email"].strip().lower()
    user = db.query(User).filter(User.email == email).first()
    if not user:
        raise HTTPException(
            status_code=404,
            detail="No account for this Google email. Ask your admin for an invite, or register a company.",
        )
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

# Basic email shape check (we can't verify an inbox exists — providers don't allow it).
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class InviteReq(BaseModel):
    email: str
    role: str = "staff"


@router.post("/invite")
def invite(body: InviteReq, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    email = body.email.strip().lower()
    if not EMAIL_RE.match(email):
        raise HTTPException(status_code=400, detail="Please enter a valid email address")
    role = body.role if body.role in ASSIGNABLE_ROLES else "staff"
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=400, detail="That email is already a user")
    # Don't create a duplicate pending invite for the same email.
    existing = db.query(Invite).filter(
        Invite.tenant_id == admin.tenant_id, Invite.email == email, Invite.status == "pending"
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="There's already a pending invite for that email")

    token = secrets.token_urlsafe(24)
    db.add(Invite(email=email, tenant_id=admin.tenant_id, role=role, token=token, status="pending"))
    db.commit()

    # Build the accept / decline links and email the invitation.
    tenant = db.get(Tenant, admin.tenant_id)
    company_name = tenant.name if tenant else admin.tenant_id
    accept_url = f"{settings.app_base_url}/?invite={token}"
    decline_url = f"{settings.app_base_url}/auth/decline/{token}"
    html = _invite_email_html(company_name, role, admin.email, accept_url, decline_url, token)
    # send_email opens SMTP only for an allowed production recipient. Local and
    # test runs, and reserved test domains, get emailed=False and the link below.
    emailed = send_email(email, f"Invitation to join {company_name}", html, reply_to=admin.email)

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


# ---------- Accept an invite (create your account) — via Google ----------
class GoogleAccept(BaseModel):
    id_token: str
    token: str   # the invite token


@router.post("/google/accept-invite")
def google_accept_invite(body: GoogleAccept, db: Session = Depends(get_db)):
    info = _verify_google(body.id_token)
    email = info["email"].strip().lower()

    inv = db.query(Invite).filter(Invite.token == body.token, Invite.status == "pending").first()
    if inv is None:
        raise HTTPException(status_code=400, detail="Invalid, used, or declined invite")

    # SECURITY: the signed-in Google email must match the invited email.
    if email != inv.email.strip().lower():
        raise HTTPException(
            status_code=403,
            detail=f"This invite is for {inv.email}. Please sign in with that Google account.",
        )
    if db.query(User).filter(User.email == email).first():
        raise HTTPException(status_code=400, detail="That Google account is already registered")

    user = User(email=email, password_hash="", tenant_id=inv.tenant_id, role=inv.role)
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


# ---------- Cancel a pending invite (admin only) ----------
class CancelInvite(BaseModel):
    email: str


@router.post("/cancel-invite")
def cancel_invite(body: CancelInvite, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    email = body.email.strip().lower()
    inv = db.query(Invite).filter(
        Invite.tenant_id == admin.tenant_id, Invite.email == email, Invite.status == "pending"
    ).first()
    if inv is None:
        raise HTTPException(status_code=404, detail="No pending invite found for that email")
    db.delete(inv)   # removes the row and invalidates its link
    db.commit()
    return {"email": email, "cancelled": True}


# ---------- Email diagnostics (admin only) ----------
class EmailTest(BaseModel):
    to: str


@router.post("/email-test")
def email_test(body: EmailTest, admin: User = Depends(require_admin)):
    """Admin-only: try a real send and return exactly what happened (for debugging)."""
    import json as _json
    import urllib.error as _urlerr
    import urllib.request as _urlreq
    import backend.email_util as eu

    to = body.to.strip().lower()
    info = {
        "to": to,
        "configured": eu.email_configured(),
        "smtp_host": settings.smtp_host,
        "smtp_from": settings.smtp_from,
        "smtp_user": settings.smtp_user,
        "smtp_password_set": bool(settings.smtp_password),
        "uses_resend_api": "resend.com" in (settings.smtp_host or "").lower(),
        "production_detected": eu._hosted_production(),
        "email_enabled": settings.email_enabled or "(unset)",
        "suppressed": eu.delivery_suppressed(to),
    }
    if not info["configured"]:
        info["result"] = "NOT CONFIGURED — SMTP_USER / SMTP_PASSWORD missing"
        return info
    if info["suppressed"]:
        info["result"] = f"SUPPRESSED — {info['suppressed']}"
        return info

    from_addr = settings.smtp_from or settings.smtp_user
    if info["uses_resend_api"]:
        payload = {"from": from_addr, "to": [to],
                   "subject": "K-Era EnterpriseAI — test email",
                   "html": "<p>Test email from K-Era EnterpriseAI. If you got this, email works! 🎉</p>"}
        req = _urlreq.Request("https://api.resend.com/emails",
                              data=_json.dumps(payload).encode("utf-8"),
                              headers={"Authorization": f"Bearer {settings.smtp_password}",
                                       "Content-Type": "application/json",
                                       "User-Agent": "K-Era-EnterpriseAI/1.0",
                                       "Accept": "application/json"}, method="POST")
        try:
            with _urlreq.urlopen(req, timeout=20) as r:
                info["result"] = f"SENT ✅ (HTTP {r.status})"
                info["response"] = r.read().decode("utf-8", "ignore")[:400]
        except _urlerr.HTTPError as e:
            info["result"] = f"FAILED — HTTP {e.code}"
            info["response"] = e.read().decode("utf-8", "ignore")[:400]
        except Exception as e:
            info["result"] = f"FAILED — {e.__class__.__name__}: {e}"
        return info

    ok = send_email(to, "K-Era EnterpriseAI — test email",
                    "<p>Test email from K-Era EnterpriseAI.</p>", reply_to=admin.email)
    info["result"] = "SENT ✅" if ok else "FAILED (see server logs)"
    return info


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
