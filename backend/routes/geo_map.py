
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from typing import Literal, Optional

from backend.database import get_db
from backend import models


router = APIRouter(
    prefix="/map",
    tags=["Geo Map"]
)


@router.get("/detections")
def get_map_detections(
    severity: Optional[
        Literal["Low", "Medium", "High"]
    ] = None,
    db: Session = Depends(get_db)
):

    query = db.query(
        models.Detection,
        models.Severity
    ).outerjoin(
        models.Severity,
        models.Detection.id ==
        models.Severity.detection_id
    ).filter(
        models.Detection.latitude.isnot(None),
        models.Detection.longitude.isnot(None),
        models.Detection.latitude.between(-90, 90),
        models.Detection.longitude.between(-180, 180)
    )

    if severity:
        query = query.filter(
            models.Severity.severity_level == severity
        )

    records = query.all()

    features = []

    for detection, severity_data in records:

        feature = {
            "type": "Feature",

            "geometry": {
                "type": "Point",

                "coordinates": [
                    detection.longitude,
                    detection.latitude
                ]
            },

            "properties": {
                "detection_id": detection.id,
                "media_id": detection.media_id,
                "damage_type": detection.damage_type,
                "confidence": detection.confidence,

                "severity_level": (
                    severity_data.severity_level
                    if severity_data else "Unknown"
                ),

                "severity_score": (
                    severity_data.severity_score
                    if severity_data else None
                ),

                "frame_timestamp":
                    detection.frame_timestamp,

                "detected_at": (
                    detection.detected_at.isoformat()
                    if detection.detected_at else None
                )
            }
        }

        features.append(feature)

    return {
        "type": "FeatureCollection",
        "total_detections": len(features),
        "features": features
    }


@router.get("/statistics")
def get_map_statistics(
    db: Session = Depends(get_db)
):

    records = db.query(
        models.Detection,
        models.Severity
    ).outerjoin(
        models.Severity,
        models.Detection.id ==
        models.Severity.detection_id
    ).filter(
        models.Detection.latitude.isnot(None),
        models.Detection.longitude.isnot(None),
        models.Detection.latitude.between(-90, 90),
        models.Detection.longitude.between(-180, 180)
    ).all()

    statistics = {
        "total_detections": len(records),
        "low": 0,
        "medium": 0,
        "high": 0,
        "unknown": 0
    }

    for detection, severity in records:

        if severity:

            level = severity.severity_level.lower()

            if level in ["low", "medium", "high"]:
                statistics[level] += 1
            else:
                statistics["unknown"] += 1

        else:
            statistics["unknown"] += 1

    return statistics
