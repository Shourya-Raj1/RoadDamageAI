
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.database import get_db
from backend import models, schemas


router = APIRouter(
    prefix="/gps",
    tags=["GPS"]
)


@router.post("/", response_model=schemas.GPSResponse)
def create_gps(
    data: schemas.GPSCreate,
    db: Session = Depends(get_db)
):

    media = db.get(models.Media, data.media_id)

    if media is None:
        raise HTTPException(
            status_code=404,
            detail="Media not found"
        )

    gps = models.GPSRecord(**data.model_dump())

    db.add(gps)
    db.commit()
    db.refresh(gps)

    return gps


@router.get("/", response_model=list[schemas.GPSResponse])
def get_all_gps(db: Session = Depends(get_db)):

    return db.query(models.GPSRecord).all()


@router.get(
    "/media/{media_id}",
    response_model=list[schemas.GPSResponse]
)
def get_media_gps(
    media_id: int,
    db: Session = Depends(get_db)
):

    return db.query(models.GPSRecord).filter(
        models.GPSRecord.media_id == media_id
    ).order_by(models.GPSRecord.timestamp).all()
