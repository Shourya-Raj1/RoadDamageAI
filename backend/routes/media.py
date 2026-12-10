
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.database import get_db
from backend import models, schemas


router = APIRouter(
    prefix="/media",
    tags=["Media"]
)


@router.post("/", response_model=schemas.MediaResponse)
def create_media(
    data: schemas.MediaCreate,
    db: Session = Depends(get_db)
):

    media = models.Media(**data.model_dump())

    db.add(media)
    db.commit()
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
