"""Tenant (company) handling.

Each company is a real row in the `tenants` table. A company is registered automatically
the first time it uploads a file, and can also be created/listed directly.
"""
from backend.db import SessionLocal
from backend.models import Tenant


def get_or_create_tenant(tenant_id: str, name: str | None = None) -> dict:
    """Return the company, creating it if it doesn't exist yet."""
    db = SessionLocal()
    try:
        tenant = db.get(Tenant, tenant_id)
        if tenant is None:
            tenant = Tenant(id=tenant_id, name=name or tenant_id)
            db.add(tenant)
            db.commit()
            db.refresh(tenant)
        return {"id": tenant.id, "name": tenant.name}
    finally:
        db.close()


def tenant_exists(tenant_id: str) -> bool:
    db = SessionLocal()
    try:
        return db.get(Tenant, tenant_id) is not None
    finally:
        db.close()


def list_tenants() -> list[dict]:
    db = SessionLocal()
    try:
        rows = db.query(Tenant).order_by(Tenant.created_at).all()
        return [{"id": t.id, "name": t.name} for t in rows]
    finally:
        db.close()
