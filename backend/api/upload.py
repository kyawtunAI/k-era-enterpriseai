"""Upload endpoint: receive a file, save it, record it, and ingest it in the background.

The company comes from the LOGGED-IN USER. Only admins may upload "restricted" documents.
The upload returns instantly; ingestion runs in the background and the /status endpoint
reports progress.
"""
from pathlib import Path

from fastapi import APIRouter, UploadFile, File, Form, Depends, BackgroundTasks, HTTPException
from sqlalchemy.orm import Session

from backend.config import settings
from backend.db import get_db, SessionLocal
from backend.models import Upload, User
from backend.ingestion.pipeline import ingest_file
from backend.ingestion.embed_store import get_collection
from backend.auth.deps import get_current_user, require_admin

router = APIRouter()

ALLOWED_TYPES = {".pdf", ".docx", ".txt", ".md"}


def _process_upload(upload_id: int, file_path: str, tenant_id: str, access_level: str):
    """Runs in the background: ingest the file, then update its record."""
    db = SessionLocal()
    try:
        record = db.get(Upload, upload_id)
        if record is None:
            return
        try:
            result = ingest_file(file_path, tenant_id=tenant_id,
                                 access_level=access_level, verbose=False)
            record.status = "ready"
            record.chunks = result["chunks"]
        except Exception:
            record.status = "failed"
        db.commit()
    finally:
        db.close()


@router.post("/upload")
async def upload(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),
    access_level: str = Form("public"),   # "public" (everyone) or "restricted" (admins only)
    admin: User = Depends(require_admin),   # only admins can add documents
    db: Session = Depends(get_db),
):
    """Accept one document for the company and process it in the background. Admins only."""
    suffix = Path(file.filename).suffix.lower()
    if suffix not in ALLOWED_TYPES:
        raise HTTPException(status_code=400, detail=f"Unsupported file type: '{suffix}'")

    tenant_id = admin.tenant_id

    # 1) Save the raw file under this company's folder.
    tenant_dir = Path(settings.raw_files_path) / tenant_id
    tenant_dir.mkdir(parents=True, exist_ok=True)
    dest = tenant_dir / file.filename
    dest.write_bytes(await file.read())

    # 2) Record the upload as 'processing'.
    record = Upload(tenant_id=tenant_id, filename=file.filename, status="processing")
    db.add(record)
    db.commit()
    db.refresh(record)

    # 3) Do the slow ingestion in the background, and return right away.
    background_tasks.add_task(_process_upload, record.id, str(dest), tenant_id, access_level)

    return {"id": record.id, "filename": record.filename, "status": record.status}


@router.delete("/uploads/{upload_id}")
def delete_upload(upload_id: int, admin: User = Depends(require_admin), db: Session = Depends(get_db)):
    """Admin-only: remove a document everywhere — search index, saved file, and database."""
    record = db.get(Upload, upload_id)
    if record is None or record.tenant_id != admin.tenant_id:
        raise HTTPException(status_code=404, detail="Document not found")

    # 1) Remove its chunks from the search index (Chroma).
    try:
        get_collection().delete(where={"$and": [
            {"tenant_id": record.tenant_id}, {"source": record.filename}
        ]})
    except Exception:
        pass

    # 2) Remove the saved raw file.
    try:
        path = Path(settings.raw_files_path) / record.tenant_id / record.filename
        if path.exists():
            path.unlink()
    except Exception:
        pass

    # 3) Remove the database record.
    db.delete(record)
    db.commit()
    return {"status": "deleted", "id": upload_id}
