
from fastapi import APIRouter, UploadFile, File, Depends
from sqlalchemy.orm import Session

from backend.database import get_db
from backend import models

from backend.services.file_service import (
    save_uploaded_file,
    BASE_DIR
)


router = APIRouter(
    prefix="/upload",
    tags=["File Upload"]
)


@router.post("/", status_code=201)
async def upload_file(
    file: UploadFile = File(...),
    db: Session = Depends(get_db)
):

    file_data = await save_uploaded_file(file)

    media = models.Media(
        file_name=file_data["file_name"],
        file_type=file_data["file_type"],
        file_path=file_data["file_path"]
    )

    try:

        db.add(media)

        db.commit()

        db.refresh(media)

    except Exception:

        db.rollback()

        (BASE_DIR / file_data["file_path"]).unlink(
            missing_ok=True
        )

        raise

    return {

        "message": "File uploaded successfully",

        "media_id": media.id,

        "file_name": media.file_name,

        "file_type": media.file_type,

        "file_path": media.file_path,

        "file_url": f"/{media.file_path}",

        "uploaded_at": media.uploaded_at
    }
