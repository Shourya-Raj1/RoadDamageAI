
from pydantic import BaseModel, Field, ConfigDict
from typing import Optional, Literal
from datetime import datetime


# Media Schemas

class MediaCreate(BaseModel):

    file_name: str
    file_type: Literal["image", "video"]
    file_path: str


class MediaResponse(MediaCreate):

    id: int
    uploaded_at: datetime

    model_config = ConfigDict(from_attributes=True)


# Detection Schemas

class DetectionCreate(BaseModel):

    media_id: int

    class_id: int = Field(ge=0)

    damage_type: str

    confidence: float = Field(ge=0, le=1)

    bounding_box: list[float] = Field(
        min_length=4,
        max_length=4
    )

    frame_timestamp: float = Field(default=0.0, ge=0)

    latitude: Optional[float] = Field(
        default=None, ge=-90, le=90
    )

    longitude: Optional[float] = Field(
        default=None, ge=-180, le=180
    )


class DetectionResponse(DetectionCreate):

    id: int
    detected_at: datetime

    model_config = ConfigDict(from_attributes=True)


# Severity Schemas

class SeverityCreate(BaseModel):

    detection_id: int

    damage_area: float = Field(ge=0, le=1)

    damage_density: float = Field(ge=0, le=1)

    severity_score: float = Field(ge=0, le=1)

    severity_level: Literal["Low", "Medium", "High"]


class SeverityResponse(SeverityCreate):

    id: int

    model_config = ConfigDict(from_attributes=True)


# GPS Schemas

class GPSCreate(BaseModel):

    media_id: int

    timestamp: float = Field(ge=0)

    latitude: float = Field(ge=-90, le=90)

    longitude: float = Field(ge=-180, le=180)

    accuracy: Optional[float] = Field(
        default=None, ge=0
    )


class GPSResponse(GPSCreate):

    id: int

    model_config = ConfigDict(from_attributes=True)


class SeverityCalculate(BaseModel):

    detection_id: int = Field(gt=0)

    image_width: int = Field(gt=0)

    image_height: int = Field(gt=0)

    total_damages: int = Field(default=1, ge=1)


class GPSSynchronize(BaseModel):

    detection_id: int = Field(gt=0)

    max_time_difference: float = Field(
        default=3.0,
        gt=0,
        le=30
    )