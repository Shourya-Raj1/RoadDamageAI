
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.database import get_db
from backend import models, schemas
from backend.services.severity_service import (
    calculate_severity
)


router = APIRouter(
    prefix="/severity",
    tags=["Severity"]
)


@router.post("/", response_model=schemas.SeverityResponse)
def create_severity(
    data: schemas.SeverityCreate,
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

    existing = db.query(models.Severity).filter(
        models.Severity.detection_id == data.detection_id
    ).first()

    if existing:
        raise HTTPException(
            status_code=409,
            detail="Severity already exists"
        )

    severity = models.Severity(**data.model_dump())

    db.add(severity)
    db.commit()
    db.refresh(severity)

    return severity


@router.get("/", response_model=list[schemas.SeverityResponse])
def get_all_severity(db: Session = Depends(get_db)):

    return db.query(models.Severity).all()


@router.post("/calculate")
def calculate_damage_severity(
    data: schemas.SeverityCalculate,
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

    try:

        result = calculate_severity(
            damage_type=detection.damage_type,
            confidence=detection.confidence,
            bounding_box=detection.bounding_box,
            image_width=data.image_width,
            image_height=data.image_height,
            total_damages=data.total_damages
        )

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    if result["status"] == "rejected":

        raise HTTPException(
            status_code=422,
            detail=result["reason"]
        )

    severity = db.query(models.Severity).filter(
        models.Severity.detection_id == data.detection_id
    ).first()

    if severity is None:

        severity = models.Severity(
            detection_id=data.detection_id
        )

        db.add(severity)

    severity.damage_area = result["damage_area"]

    severity.damage_density = result["damage_density"]

    severity.severity_score = result["severity_score"]

    severity.severity_level = result["severity_level"]

    db.commit()
    db.refresh(severity)

    return {
        "message": "Severity calculated successfully",
        "severity_id": severity.id,
        "detection_id": detection.id,
        **result
    }

