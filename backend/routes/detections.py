
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.database import get_db
from backend import models, schemas


router = APIRouter(
    prefix="/detections",
    tags=["Detections"]
)


@router.post("/", response_model=schemas.DetectionResponse)
def create_detection(
    data: schemas.DetectionCreate,
    db: Session = Depends(get_db)
):

    media = db.get(models.Media, data.media_id)

    if media is None:
        raise HTTPException(
            status_code=404,
            detail="Media not found"
        )

    detection = models.Detection(**data.model_dump())

    db.add(detection)
    db.commit()
    db.refresh(detection)

    return detection


@router.get("/", response_model=list[schemas.DetectionResponse])
def get_all_detections(db: Session = Depends(get_db)):

    return db.query(models.Detection).all()


@router.get("/{detection_id}", response_model=schemas.DetectionResponse)
def get_detection(
    detection_id: int,
    db: Session = Depends(get_db)
):

    detection = db.get(models.Detection, detection_id)

    if detection is None:
        raise HTTPException(
            status_code=404,
            detail="Detection not found"
        )

    return detection


@router.get(
    "/media/{media_id}/results",
    response_model=list[schemas.DetectionResponse]
)
def get_media_detections(
    media_id: int,
    db: Session = Depends(get_db)
):

    return db.query(models.Detection).filter(
        models.Detection.media_id == media_id
    ).all()
