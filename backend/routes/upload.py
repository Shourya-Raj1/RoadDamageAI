from fastapi import APIRouter, UploadFile, File, Depends, Response, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from backend.database import get_db
from backend import models
from backend.services.file_service import save_uploaded_file, BASE_DIR

router = APIRouter(prefix="/upload", tags=["File Upload"])


def find_existing(db, digest):
    rows = db.query(models.Media).filter(models.Media.file_hash == digest).order_by(models.Media.id).all()
    # Reuse existing content only when its stored file still exists.
    for row in rows:
        if (BASE_DIR / row.file_path).is_file():
            return row
    return None


def payload(media, duplicate):
    return {
        "message": "Identical file already registered" if duplicate else "File uploaded successfully",
        "duplicate": duplicate,
        "media_id": media.id,
        "file_name": media.file_name,
        "file_type": media.file_type,
        "file_path": media.file_path,
        "file_hash": media.file_hash,
        "processing_mode": media.processing_mode,
        "file_url": f"/{media.file_path}" if media.file_path.startswith("uploads/") else None,
        "uploaded_at": media.uploaded_at,
    }


@router.post("/", status_code=201)
async def upload_file(response: Response, file: UploadFile = File(...), db: Session = Depends(get_db)):
    data = await save_uploaded_file(file)
    path = BASE_DIR / data["file_path"]
    try:
        existing = find_existing(db, data["file_hash"])
        if existing:
            path.unlink(missing_ok=True)
            response.status_code = 200
            return payload(existing, True)
        media = models.Media(**data, processing_mode="unprocessed")
        db.add(media)
        db.commit()
    except IntegrityError:
        db.rollback()
        path.unlink(missing_ok=True)
        existing = find_existing(db, data["file_hash"])
        if existing:
            response.status_code = 200
            return payload(existing, True)
        raise HTTPException(status_code=409, detail="Existing media registration conflicts; check stored file")
    except Exception:
        db.rollback()
        path.unlink(missing_ok=True)
        raise
    db.refresh(media)
    return payload(media, False)
