
"""Automated RoadDamageAI video processing pipeline."""

from pathlib import Path
from collections import Counter
from threading import Lock
from tempfile import mkdtemp

import json
import shutil

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError

from ai_engine.video_processor import VideoProcessor

from backend import models, schemas
from backend.database import SessionLocal

from backend.services.file_service import (
    calculate_file_hash,
    resolve_registered_file
)

from backend.services.severity_service import calculate_severity
from backend.services.gps_service import find_nearest_gps

from backend.services.gps_validation_service import (
    validate_real_video,
    validate_real_gps_records
)

from backend.services.media_validation_service import (
    validate_video_content
)

from scripts.track_damages import track_damages

from scripts.integrate_severity import (
    get_video_dimensions,
    find_representative_frame
)

from scripts.integrate_gps import generate_demo_gps


# ==================================================
# CONFIGURATION
# ==================================================

ROOT = Path(__file__).resolve().parents[1]

OUTPUT = ROOT / "outputs" / "pipeline"

LOCK = Lock()

PROCESSOR = None


# ==================================================
# PROCESSING SUMMARY
# ==================================================

def summarize(db, media, reused):

    rows = (
        db.query(models.Detection)
        .filter_by(media_id=media.id)
        .all()
    )

    counts = Counter(
        d.severity.severity_level
        for d in rows
        if d.severity
    )

    folder = OUTPUT / str(media.id)

    return {
        "status": "completed",

        "duplicate_processing": reused,

        "media_id": media.id,

        "processing_mode": media.processing_mode,

        "gps_source": media.processing_mode,

        "is_demo": (
            media.processing_mode == "simulated"
        ),

        "warning": (
            "SIMULATED LOCATIONS ONLY"
            if media.processing_mode == "simulated"
            else (
                "Recorded camera GPS; physical damage "
                "locations not independently verified"
            )
        ),

        "accepted_tracks": len(rows),

        "gps_synchronized_tracks": sum(
            d.latitude is not None
            and d.longitude is not None
            for d in rows
        ),

        "severity_summary": {
            level: counts[level]
            for level in ("Low", "Medium", "High")
        },

        "report_url": (
            f"/process/{media.id}/report"
            if (folder / "report.json").is_file()
            else None
        ),

        "annotated_video_url": (
            f"/process/{media.id}/video"
            if (folder / "annotated.mp4").is_file()
            else None
        )
    }


# ==================================================
# AUTOMATED AI PIPELINE
# ==================================================

def run_pipeline(
    media_id,
    mode,
    sample_fps,
    gps_records
):

    global PROCESSOR

    # Processing mode validation

    if mode not in {"real", "simulated"}:

        raise HTTPException(
            status_code=422,
            detail="Unsupported GPS processing mode"
        )

    # Real GPS requires coordinates

    if mode == "real" and not gps_records:

        raise HTTPException(
            status_code=422,
            detail=(
                "Real mode requires GPS records "
                "relative to video start"
            )
        )

    # Prevent simultaneous processing

    if not LOCK.acquire(blocking=False):

        raise HTTPException(
            status_code=409,
            detail=(
                "Another video is processing. "
                "Retry after it completes."
            )
        )

    work = None

    moved = None

    committed = False

    try:

        # ==========================================
        # STEP 1: MEDIA VALIDATION
        # ==========================================

        with SessionLocal() as db:

            source = db.get(
                models.Media,
                media_id
            )

            if not source:

                raise HTTPException(
                    status_code=404,
                    detail="Media not found"
                )

            if source.file_type != "video":

                raise HTTPException(
                    status_code=400,
                    detail="This endpoint supports video only"
                )

            path = resolve_registered_file(
                source.file_path
            )

            # ======================================
            # STEP 2: FILE INTEGRITY VERIFICATION
            # ======================================

            digest = calculate_file_hash(path)

            if (
                source.file_hash
                and source.file_hash != digest
            ):

                raise HTTPException(
                    status_code=409,
                    detail=(
                        "Stored video has changed; "
                        "register it again"
                    )
                )

            # ======================================
            # NEW: VIDEO CONTENT VALIDATION
            # ======================================

            print("[INFO] Validating video content...")

            video_metadata = validate_video_content(
                path
            )

            print(
                "[SUCCESS] Video content validated."
            )

            print(
                "[INFO] Video metadata:",
                video_metadata
            )

            # ======================================
            # STEP 3: GPS PROVENANCE PROTECTION
            # ======================================

            if mode == "real":

                validate_real_video(digest)

            name = source.file_name

            stored_path = source.file_path

            # ======================================
            # STEP 4: DUPLICATE PROCESSING CHECK
            # ======================================

            existing = (
                db.query(models.Media)
                .filter_by(
                    file_hash=digest,
                    processing_mode=mode
                )
                .first()
            )

            if existing:

                print(
                    "[INFO] Existing processing result:",
                    existing.id
                )

                return summarize(
                    db,
                    existing,
                    True
                )

        # ==========================================
        # STEP 5: PREPARE OUTPUT DIRECTORY
        # ==========================================

        OUTPUT.mkdir(
            parents=True,
            exist_ok=True
        )

        work = Path(
            mkdtemp(
                prefix="run_",
                dir=OUTPUT
            )
        )

        # ==========================================
        # STEP 6: INITIALIZE AI MODEL
        # ==========================================

        if PROCESSOR is None:

            print(
                "[INFO] Initializing AI processor..."
            )

            PROCESSOR = VideoProcessor()

        # ==========================================
        # STEP 7: VIDEO PROCESSING
        # ==========================================

        print(
            "[INFO] Starting video processing..."
        )

        raw = PROCESSOR.process(
            path,
            work,
            sample_fps=sample_fps
        )

        # ==========================================
        # STEP 8: DAMAGE TRACKING
        # ==========================================

        print("[INFO] Tracking road damages...")

        tracked = track_damages(raw)

        width, height = get_video_dimensions(
            path
        )

        duration = (
            raw["frames_read"]
            / raw["source_fps"]
        )

        # ==========================================
        # STEP 9: GPS PREPARATION
        # ==========================================

        if mode == "simulated":

            print(
                "[INFO] Generating simulated GPS..."
            )

            gps_records = generate_demo_gps(
                duration
            )

        elif mode == "real":

            print(
                "[INFO] Validating real GPS records..."
            )

            original_count = len(gps_records)

            gps_records = validate_real_gps_records(
                gps_records,
                duration
            )

            print(
                "[INFO] Original GPS records:",
                original_count
            )

            print(
                "[INFO] Accepted GPS records:",
                len(gps_records)
            )

            print(
                "[INFO] Rejected GPS records:",
                original_count - len(gps_records)
            )

        records = []

        rejected = []

        # ==========================================
        # STEP 10: SEVERITY AND GPS SYNCHRONIZATION
        # ==========================================

        print(
            "[INFO] Calculating severity "
            "and synchronizing GPS..."
        )

        for track in tracked["damage_tracks"]:

            det = track["best_detection"]

            frame = find_representative_frame(
                tracked,
                track
            )

            severity = calculate_severity(

                track["damage_type"],

                track["best_confidence"],

                det["bbox"],

                width,

                height,

                len(frame["detections"])
            )

            if severity["status"] != "success":

                rejected.append({

                    "track_id": track["track_id"],

                    **severity
                })

                continue

            timestamp = track[
                "best_timestamp_seconds"
            ]

            gps = find_nearest_gps(

                timestamp,

                gps_records
            )

            records.append({

                "track_id": track["track_id"],

                "class_id": track["class_id"],

                "damage_type": track["damage_type"],

                "confidence": track["best_confidence"],

                "bounding_box": det["bbox"],

                "frame_timestamp": timestamp,

                "latitude": gps.get("latitude"),

                "longitude": gps.get("longitude"),

                "gps_source": (
                    mode
                    if gps["status"] == "success"
                    else "unknown"
                ),

                "location_verified": False,

                "gps_match": gps,

                "severity": severity
            })

        # ==========================================
        # STEP 11: FINAL FILE INTEGRITY CHECK
        # ==========================================

        if calculate_file_hash(path) != digest:

            raise HTTPException(
                status_code=409,
                detail="Video changed during processing"
            )

        # ==========================================
        # STEP 12: DATABASE INTEGRATION
        # ==========================================

        print(
            "[INFO] Saving processing results..."
        )

        with SessionLocal() as db:

            existing = (
                db.query(models.Media)
                .filter_by(
                    file_hash=digest,
                    processing_mode=mode
                )
                .first()
            )

            if existing:

                return summarize(
                    db,
                    existing,
                    True
                )

            clean_name = (
                name
                .removeprefix("[SIMULATED] ")
                .removeprefix("[REAL] ")
            )

            media = models.Media(

                file_name=(
                    f"[{mode.upper()}] {clean_name}"
                ),

                file_type="video",

                file_path=stored_path,

                file_hash=digest,

                processing_mode=mode
            )

            db.add(media)

            db.flush()

            # ======================================
            # SAVE GPS RECORDS
            # ======================================

            for point in gps_records:

                data = schemas.GPSCreate(

                    media_id=media.id,

                    timestamp=point["timestamp"],

                    latitude=point["latitude"],

                    longitude=point["longitude"],

                    accuracy=point.get("accuracy"),

                    gps_source=mode
                )

                db.add(
                    models.GPSRecord(

                        **data.model_dump(),

                        location_verified=False
                    )
                )

            # ======================================
            # SAVE DETECTIONS AND SEVERITY
            # ======================================

            for record in records:

                data = schemas.DetectionCreate(

                    media_id=media.id,

                    **{
                        k: record[k]
                        for k in (
                            "track_id",
                            "class_id",
                            "damage_type",
                            "confidence",
                            "bounding_box",
                            "frame_timestamp",
                            "latitude",
                            "longitude"
                        )
                    }
                )

                detection = models.Detection(

                    **data.model_dump(),

                    gps_source=record["gps_source"],

                    location_verified=False
                )

                db.add(detection)

                db.flush()

                sev = schemas.SeverityCreate(

                    detection_id=detection.id,

                    **{
                        k: record["severity"][k]
                        for k in (
                            "damage_area",
                            "damage_density",
                            "severity_score",
                            "severity_level"
                        )
                    }
                )

                db.add(
                    models.Severity(
                        **sev.model_dump()
                    )
                )

                record["detection_id"] = detection.id

            db.flush()

            # ======================================
            # STEP 13: GENERATE FINAL REPORT
            # ======================================

            result = {

                "media_id": media.id,

                "source_media_id": media_id,

                "file_hash": digest,

                "processing_mode": mode,

                "gps_source": mode,

                "location_verified": False,

                "video_duration_seconds": duration,

                "video_metadata": video_metadata,

                "tracking": tracked["tracking"],

                "damage_records": records,

                "rejected_records": rejected,

                "gps_records": gps_records,

                "warning": (
                    "SIMULATED LOCATIONS ONLY"
                    if mode == "simulated"
                    else (
                        "Camera GPS only; damage "
                        "locations not independently verified"
                    )
                )
            }

            report_path = work / "report.json"

            report_path.write_text(

                json.dumps(
                    result,
                    indent=2,
                    allow_nan=False
                ),

                encoding="utf-8"
            )

            # ======================================
            # STEP 14: SAVE ANNOTATED VIDEO
            # ======================================

            annotated_source = (
                work / f"{path.stem}_detected.mp4"
            )

            annotated_target = (
                work / "annotated.mp4"
            )

            annotated_source.rename(
                annotated_target
            )

            folder = OUTPUT / str(media.id)

            if folder.exists():

                raise RuntimeError(
                    "Output folder already exists; "
                    "inspect before retrying"
                )

            work.rename(folder)

            moved = folder

            work = None

            # ======================================
            # STEP 15: COMMIT DATABASE TRANSACTION
            # ======================================

            db.commit()

            committed = True

            print(
                "[SUCCESS] Processing completed."
            )

            print(
                "[SUCCESS] Processed Media ID:",
                media.id
            )

            return summarize(

                db,

                media,

                False
            )

    # ==============================================
    # DATABASE CONFLICT HANDLING
    # ==============================================

    except IntegrityError as exc:

        raise HTTPException(

            status_code=409,

            detail=(
                "Conflicting processing record; "
                "retry request"
            )

        ) from exc

    # ==============================================
    # CLEANUP
    # ==============================================

    finally:

        if work is not None:

            shutil.rmtree(

                work,

                ignore_errors=True
            )

        if moved is not None and not committed:

            shutil.rmtree(

                moved,

                ignore_errors=True
            )

        LOCK.release()
