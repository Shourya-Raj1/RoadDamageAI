
from sqlalchemy import (
    Column, Integer, String, Float,
    ForeignKey, DateTime, JSON, Boolean, Index
)

from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from backend.database import Base


# TABLE 1: Uploaded Media

class Media(Base):

    __tablename__ = "media"
    __table_args__ = (
        Index("uq_media_hash_mode", "file_hash", "processing_mode", unique=True),
    )

    id = Column(Integer, primary_key=True, index=True)

    file_name = Column(String, nullable=False)

    file_type = Column(String, nullable=False)

    file_path = Column(String, nullable=False)
    file_hash = Column(String(64), nullable=True)
    processing_mode = Column(String, nullable=False, default="unknown", server_default="unknown")

    uploaded_at = Column(
        DateTime,
        server_default=func.now()
    )

    detections = relationship(
        "Detection",
        back_populates="media",
        cascade="all, delete-orphan"
    )

    gps_records = relationship(
        "GPSRecord",
        back_populates="media",
        cascade="all, delete-orphan"
    )


# TABLE 2: Road Damage Detections

class Detection(Base):

    __tablename__ = "detections"

    id = Column(Integer, primary_key=True, index=True)

    media_id = Column(
        Integer,
        ForeignKey("media.id"),
        nullable=False
    )

    class_id = Column(Integer, nullable=False)

    damage_type = Column(String, nullable=False)

    confidence = Column(Float, nullable=False)

    bounding_box = Column(JSON, nullable=False)

    frame_timestamp = Column(Float, default=0.0)

    latitude = Column(Float, nullable=True)

    longitude = Column(Float, nullable=True)

    track_id = Column(Integer, nullable=True)
    gps_source = Column(String, nullable=False, default="unknown", server_default="unknown")
    location_verified = Column(Boolean, nullable=False, default=False, server_default="0")

    detected_at = Column(
        DateTime,
        server_default=func.now()
    )

    media = relationship(
        "Media",
        back_populates="detections"
    )

    severity = relationship(
        "Severity",
        back_populates="detection",
        uselist=False,
        cascade="all, delete-orphan"
    )


# TABLE 3: GPS Records

class GPSRecord(Base):

    __tablename__ = "gps_records"

    id = Column(Integer, primary_key=True, index=True)

    media_id = Column(
        Integer,
        ForeignKey("media.id"),
        nullable=False
    )

    timestamp = Column(Float, nullable=False)

    latitude = Column(Float, nullable=False)

    longitude = Column(Float, nullable=False)

    accuracy = Column(Float, nullable=True)

    gps_source = Column(String, nullable=False, default="unknown", server_default="unknown")
    location_verified = Column(Boolean, nullable=False, default=False, server_default="0")

    media = relationship(
        "Media",
        back_populates="gps_records"
    )


# TABLE 4: Severity Information

class Severity(Base):

    __tablename__ = "severity"

    id = Column(Integer, primary_key=True, index=True)

    detection_id = Column(
        Integer,
        ForeignKey("detections.id"),
        nullable=False,
        unique=True
    )

    damage_area = Column(Float, nullable=False)

    damage_density = Column(Float, nullable=False)

    severity_score = Column(Float, nullable=False)

    severity_level = Column(String, nullable=False)

    detection = relationship(
        "Detection",
        back_populates="severity"
    )
