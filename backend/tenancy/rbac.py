"""Role-based access control (RBAC).

Inside a company, documents have an access level and users have a role:
- access levels: "public" (anyone in the company) or "restricted" (admins only)
- roles:         "employee" (default) or "admin"

`visible_where` builds the database filter so a search only returns what the role may see.
It always includes the tenant filter, so company separation still applies on top.
"""

VALID_ROLES = {"employee", "admin"}
VALID_LEVELS = {"public", "restricted"}


def visible_where(tenant_id: str, role: str) -> dict:
    """Return the Chroma 'where' filter for this company + role."""
    if role == "admin":
        # Admins see everything in their company.
        return {"tenant_id": tenant_id}
    # Everyone else sees only public documents in their company.
    return {"$and": [{"tenant_id": tenant_id}, {"access_level": "public"}]}
