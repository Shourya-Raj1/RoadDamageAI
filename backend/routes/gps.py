
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.database import get_db
from backend import models, schemas
from backend.services.gps_service import find_nearest_gps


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


@router.post("/synchronize")
def synchronize_detection_gps(
    data: schemas.GPSSynchronize,
    db: Session = Depends(get_db)
):

    detection = db.get(
        models.Detection,
        data.detection_id
    )

    if detection is None:

        raise HTTPException(
            status_code=404,
            detail="Detection not found"
        )

    records = db.query(models.GPSRecord).filter(
        models.GPSRecord.media_id == detection.media_id,
        models.GPSRecord.gps_source == data.gps_source
    ).order_by(
        models.GPSRecord.timestamp
    ).all()

    gps_records = [

        {
            "timestamp": record.timestamp,
            "latitude": record.latitude,
            "longitude": record.longitude,
            "accuracy": record.accuracy
        }

        for record in records
    ]

    result = find_nearest_gps(
        detection_timestamp=detection.frame_timestamp,
        gps_records=gps_records,
        max_time_difference=data.max_time_difference
    )

    if result["status"] == "failed":

        raise HTTPException(
            status_code=422,
            detail=result["reason"]
        )

    detection.latitude = result["latitude"]

    detection.longitude = result["longitude"]

    detection.gps_source = data.gps_source
    # A timestamp match is not independent location verification.
    detection.location_verified = False

    db.commit()
    db.refresh(detection)

    return {
        "message": "GPS synchronized successfully",
        "detection_id": detection.id,
        "media_id": detection.media_id,
        "damage_type": detection.damage_type,
        "gps_source": detection.gps_source,
        "location_verified": detection.location_verified,
        **result
    }

