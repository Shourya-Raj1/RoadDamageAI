
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.database import get_db
from backend import models, schemas
from sqlalchemy.exc import IntegrityError
from backend.services.file_service import BASE_DIR, resolve_registered_file, calculate_file_hash, IMAGE_EXTENSIONS, VIDEO_EXTENSIONS


router = APIRouter(
    prefix="/media",
    tags=["Media"]
)


@router.post("/", response_model=schemas.MediaResponse)
def create_media(
    data: schemas.MediaCreate,
    db: Session = Depends(get_db)
):

    path = resolve_registered_file(data.file_path)
    extension = path.suffix.lower()
    allowed = IMAGE_EXTENSIONS if data.file_type == "image" else VIDEO_EXTENSIONS
    if extension not in allowed or path.stat().st_size == 0:
        raise HTTPException(status_code=400, detail="Invalid media file")
    digest = calculate_file_hash(path)
    existing = db.query(models.Media).filter(models.Media.file_hash == digest).order_by(models.Media.id).first()
    if existing:
        return existing
    media = models.Media(file_name=data.file_name, file_type=data.file_type,
                         file_path=path.relative_to(BASE_DIR).as_posix(),
                         file_hash=digest, processing_mode="unprocessed")
    try:
        db.add(media)
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = db.query(models.Media).filter(models.Media.file_hash == digest).order_by(models.Media.id).first()
        if existing:
            return existing
        raise
    db.refresh(media)
    return media


@router.get("/", response_model=list[schemas.MediaResponse])
def get_all_media(db: Session = Depends(get_db)):

    return db.query(models.Media).all()


@router.get("/{media_id}", response_model=schemas.MediaResponse)
def get_media(
    media_id: int,
    db: Session = Depends(get_db)
):

    media = db.get(models.Media, media_id)

    if media is None:
        raise HTTPException(
            status_code=404,
            detail="Media not found"
        )

    return media
