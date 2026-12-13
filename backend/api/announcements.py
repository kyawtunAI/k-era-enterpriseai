"""Company announcements / news.

- Admins can create, update, and delete posts (with an optional photo).
- Any signed-in member of the company can read them.

Images are saved on disk under data/announcements/<tenant>/ and served through an
authenticated endpoint, so only members of the company can load them.
"""
import secrets
from pathlib import Path

from fastapi import APIRouter, UploadFile, File, Form, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from backend.config import settings
from backend.db import get_db
from backend.models import Announcement, User
from backend.auth.deps import get_current_user, require_admin

router = APIRouter(prefix="/announcements")

IMG_TYPES = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
MAX_IMG_BYTES = 5 * 1024 * 1024  # 5 MB
_IMG_ROOT = Path(settings.raw_files_path).parent / "announcements"


def _dict(a: Announcement) -> dict:
    return {
        "id": a.id,
        "title": a.title,
        "body": a.body,
        "has_image": bool(a.image_filename),
        "created_at": a.created_at.isoformat() if a.created_at else None,
    }


def _save_image(file: UploadFile, tenant_id: str) -> str:
    """Validate + save an uploaded image; return the stored filename."""
    suffix = Path(file.filename).suffix.lower()
    if suffix not in IMG_TYPES:
        raise HTTPException(status_code=400, detail="Image must be PNG, JPG, WEBP, or GIF")
    contents = file.file.read()
    if len(contents) > MAX_IMG_BYTES:
        raise HTTPException(status_code=400, detail="Image is too large (max 5 MB)")
    folder = _IMG_ROOT / tenant_id
    folder.mkdir(parents=True, exist_ok=True)
    name = f"{secrets.token_hex(6)}{suffix}"
    (folder / name).write_bytes(contents)
    return name


def _remove_image(tenant_id: str, filename: str):
    if not filename:
        return
    try:
        p = _IMG_ROOT / tenant_id / filename
        if p.exists():
            p.unlink()
    except Exception:
        pass


@router.get("")
def list_announcements(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Everyone in the company can read announcements (newest first)."""
    rows = (db.query(Announcement).filter(Announcement.tenant_id == user.tenant_id)
            .order_by(Announcement.created_at.desc()).all())
    return [_dict(a) for a in rows]


@router.get("/{ann_id}/image")
def get_image(ann_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    a = db.get(Announcement, ann_id)
    if a is None or a.tenant_id != user.tenant_id or not a.image_filename:
        raise HTTPException(status_code=404, detail="Image not found")
    path = _IMG_ROOT / a.tenant_id / a.image_filename
    if not path.exists():
        raise HTTPException(status_code=404, detail="Image not found")
    return FileResponse(path)


@router.post("")
def create_announcement(
    title: str = Form(...),
    body: str = Form(""),
    image: UploadFile = File(None),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Admin only: create an announcement, optionally with a photo."""
    if not title.strip():
        raise HTTPException(status_code=400, detail="Title is required")
    image_name = _save_image(image, admin.tenant_id) if image else ""
    a = Announcement(tenant_id=admin.tenant_id, title=title.strip(), body=body, image_filename=image_name)
    db.add(a)
    db.commit()
    db.refresh(a)
    return _dict(a)


@router.post("/{ann_id}")
def update_announcement(
    ann_id: int,
    title: str = Form(...),
    body: str = Form(""),
    image: UploadFile = File(None),
    remove_image: str = Form(""),   # "1" to delete the existing photo
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db),
):
    """Admin only: edit an announcement (and optionally replace/remove its photo)."""
    a = db.get(Announcement, ann_id)
    if a is None or a.tenant_id != admin.tenant_id:
        raise HTTPException(status_code=404, detail="Announcement not found")

    a.title = title.strip()
    a.body = body
    if image:                                   # replace photo
        _remove_image(a.tenant_id, a.image_filename)
        a.image_filename = _save_image(image, a.tenant_id)
    elif remove_image == "1":                   # remove photo
        _remove_image(a.tenant_id, a.image_filename)
        a.image_filename = ""
    db.commit()
    db.refresh(a)
    return _dict(a)


@router.delete("/{ann_id}")
def delete_announcement(ann_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Admin only: delete an announcement and its photo."""
    a = db.get(Announcement, ann_id)
    if a is None or a.tenant_id != admin.tenant_id:
        raise HTTPException(status_code=404, detail="Announcement not found")
    _remove_image(a.tenant_id, a.image_filename)
    db.delete(a)
    db.commit()
    return {"status": "deleted", "id": ann_id}
