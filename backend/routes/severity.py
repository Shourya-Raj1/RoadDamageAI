
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.database import get_db
from backend import models, schemas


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
