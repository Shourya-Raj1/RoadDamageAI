
from pathlib import Path
from collections import Counter
import sys
import json

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend import models, schemas
from backend.database import Base, engine, SessionLocal
from backend.services.file_service import calculate_file_hash

GPS_OUTPUT = ROOT / "outputs" / "gps"
DATABASE_OUTPUT = ROOT / "outputs" / "database"

DATABASE_OUTPUT.mkdir(
    parents=True,
    exist_ok=True
)

CLASS_IDS = {
    "longitudinal crack": 0,
    "transverse crack": 1,
    "alligator crack": 2,
    "pothole": 3
}


def insert_report(db, report):

    if report["gps_source"] != "simulated":
        raise ValueError(
            "Only simulated reports are supported by this importer"
        )

    source_video = report["source_video"]

    if Path(source_video).name != source_video:
        raise ValueError("Invalid source video filename")
    video_path = ROOT / "samples" / source_video

    if not video_path.is_file():
        raise FileNotFoundError(video_path)

    demo_name = f"[SIMULATED] {source_video}"

    digest = calculate_file_hash(video_path)
    existing = db.query(models.Media).filter(
        models.Media.file_hash == digest,
        models.Media.processing_mode == "simulated"
    ).first()

    if existing:
        print("DUPLICATE CONTENT: simulated report already imported")
        return existing.id

    # ======================================
    # INSERT MEDIA
    # ======================================

    media = models.Media(
        file_name=demo_name,
        file_type="video",
        file_path=str(video_path),
        file_hash=digest,
        processing_mode="simulated"
    )

    db.add(media)
    db.flush()

    media_id = media.id

    print("\nMedia ID:", media_id)
    print("Video:", source_video)

    # ======================================
    # INSERT GPS RECORDS
    # ======================================

    gps_count = 0

    for record in report["gps_records"]:

        if record.get("gps_source") != "simulated":
            raise ValueError("Unexpected GPS source")

        gps_data = schemas.GPSCreate(
            media_id=media_id,
            timestamp=record["timestamp"],
            latitude=record["latitude"],
            longitude=record["longitude"],
            accuracy=record.get("accuracy"),
            gps_source="simulated"
        )

        gps = models.GPSRecord(
            **gps_data.model_dump(),
            location_verified=False
        )

        db.add(gps)
        gps_count += 1

    print("GPS records inserted:", gps_count)

    # ======================================
    # INSERT DETECTIONS AND SEVERITY
    # ======================================

    detection_count = 0
    severity_count = 0

    severity_summary = Counter({
        "Low": 0,
        "Medium": 0,
        "High": 0
    })

    damage_records = (
        report["damage_records"]
        + report.get("failed_records", [])
    )

    track_mapping = []
    seen_tracks = set()

    for record in damage_records:

        track_id = record["track_id"]

        if track_id in seen_tracks:
            raise ValueError(
                f"Duplicate track ID: {track_id}"
            )

        seen_tracks.add(track_id)

        damage_type = record["damage_type"]

        class_id = CLASS_IDS[
            damage_type.strip().lower()
        ]

        gps_success = (
            record["gps_status"] == "success"
        )

        detection_data = schemas.DetectionCreate(
            media_id=media_id,
            track_id=track_id,
            class_id=class_id,
            damage_type=damage_type,
            confidence=record["confidence"],
            bounding_box=record["bounding_box"],
            frame_timestamp=record[
                "timestamp_seconds"
            ],
            latitude=(
                record["latitude"]
                if gps_success else None
            ),
            longitude=(
                record["longitude"]
                if gps_success else None
            )
        )

        detection = models.Detection(
            **detection_data.model_dump(),
            gps_source=(
                "simulated"
                if gps_success else "unknown"
            ),
            location_verified=False
        )

        db.add(detection)
        db.flush()

        detection_count += 1

        severity_data = schemas.SeverityCreate(
            detection_id=detection.id,
            damage_area=record["damage_area"],
            damage_density=record["damage_density"],
            severity_score=record["severity_score"],
            severity_level=record["severity_level"]
        )

        severity = models.Severity(
            **severity_data.model_dump()
        )

        db.add(severity)

        severity_count += 1

        severity_summary[
            record["severity_level"]
        ] += 1

        track_mapping.append({
            "track_id": track_id,
            "detection_id": detection.id,
            "gps_source": detection.gps_source,
            "location_verified": False
        })

        print(
            f"Track {track_id} "
            f"-> Detection {detection.id} | "
            f"{damage_type} | "
            f"{record['severity_level']}"
        )

    db.flush()

    # Verify before committing

    if detection_count != report[
        "total_accepted_damage_tracks"
    ]:
        raise RuntimeError(
            "Detection count mismatch"
        )

    if detection_count != severity_count:
        raise RuntimeError(
            "Severity count mismatch"
        )

    db.commit()

    summary = {
        "media_id": media_id,
        "source_video": source_video,
        "gps_source": "simulated",
        "location_verified": False,
        "media_inserted": 1,
        "gps_records_inserted": gps_count,
        "detections_inserted": detection_count,
        "severity_records_inserted": severity_count,
        "total_inserted": (
            1 + gps_count
            + detection_count + severity_count
        ),
        "severity_summary": dict(
            severity_summary
        ),
        "track_mapping": track_mapping
    }

    summary_path = DATABASE_OUTPUT / (
        f"{Path(source_video).stem}_main_database.json"
    )

    with open(
        summary_path, "w", encoding="utf-8"
    ) as file:

        json.dump(summary, file, indent=4)

    print("\n===== INSERTION SUMMARY =====")

    print("Media inserted: 1")
    print("GPS records:", gps_count)
    print("Detections:", detection_count)
    print("Severity records:", severity_count)
    print("Total inserted:", summary["total_inserted"])

    print("Low:", severity_summary["Low"])
    print("Medium:", severity_summary["Medium"])
    print("High:", severity_summary["High"])

    print("Summary:", summary_path)

    return media_id


# ======================================
# VERIFY DATABASE
# ======================================

def verify_database(db, media_id):

    detections = db.query(
        models.Detection
    ).filter(
        models.Detection.media_id == media_id
    ).all()

    gps_records = db.query(
        models.GPSRecord
    ).filter(
        models.GPSRecord.media_id == media_id
    ).all()

    severity_count = db.query(
        models.Severity
    ).join(
        models.Detection
    ).filter(
        models.Detection.media_id == media_id
    ).count()

    simulated_count = sum(
        d.gps_source == "simulated"
        for d in detections
    )

    verified_count = sum(
        bool(d.location_verified)
        for d in detections
    )

    if any(
        d.gps_source not in ("simulated", "unknown")
        for d in detections
    ):
        raise RuntimeError(
            "Unexpected detection GPS source"
        )

    if any(
        g.gps_source != "simulated"
        or g.location_verified
        for g in gps_records
    ):
        raise RuntimeError(
            "GPS provenance verification failed"
        )

    if verified_count != 0:
        raise RuntimeError(
            "Simulated locations cannot be verified"
        )

    if len(detections) != severity_count:
        raise RuntimeError(
            "Missing severity records"
        )

    print("\n===== DATABASE VERIFICATION =====")

    print("Media ID:", media_id)
    print("Detection records:", len(detections))
    print("GPS records:", len(gps_records))
    print("Severity records:", severity_count)
    print("Simulated detections:", simulated_count)
    print("Verified locations:", verified_count)

    print("GPS provenance: VERIFIED")
    print("Detection-severity relationship: VERIFIED")


# ======================================
# MAIN
# ======================================

def main():

    print(
        "===== ROADDAMAGEAI DATABASE IMPORT ====="
    )

    print("Database:", engine.url)
    print("GPS mode: SIMULATED")

    reports = sorted(
        GPS_OUTPUT.glob("*_gps.json")
    )

    if not reports:
        raise FileNotFoundError(
            "No GPS reports available"
        )

    Base.metadata.create_all(bind=engine)

    db = SessionLocal()

    try:

        for path in reports:

            print("\nInput:", path.name)

            with open(
                path, "r", encoding="utf-8"
            ) as file:

                report = json.load(file)

            media_id = insert_report(db, report)

            verify_database(db, media_id)

    except Exception:

        db.rollback()
        raise

    finally:

        db.close()

    print("\n===== TOTAL DATABASE IMPORT COMPLETED =====")


if __name__ == "__main__":
    main()
