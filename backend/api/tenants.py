"""Tenant endpoints: create a company and list all companies."""
from fastapi import APIRouter
from pydantic import BaseModel

from backend.tenancy.tenant import get_or_create_tenant, list_tenants

router = APIRouter()


class TenantRequest(BaseModel):
    id: str
    name: str | None = None


@router.post("/tenants")
def create_tenant(request: TenantRequest):
    """Create a company (or return it if it already exists)."""
    return get_or_create_tenant(request.id, request.name)


@router.get("/tenants")
def get_tenants():
    """List all companies."""
    return list_tenants()
