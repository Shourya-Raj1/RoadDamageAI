"""React compatibility API. Uses the existing detector, pipeline, database and GPS rules."""
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter
from typing import Literal
from uuid import uuid4
import json
import math
import shutil
import subprocess
from threading import Lock

import cv2
import numpy as np
from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, ValidationError
from sqlalchemy.orm import Session, selectinload
from starlette.concurrency import run_in_threadpool

from ai_engine import pipeline
from ai_engine.video_processor import VideoProcessor
from backend import models
from backend.database import SessionLocal, get_db
from backend.routes.process import ProcessRequest
from backend.routes.upload import upload_file
from backend.services.file_service import resolve_registered_file, calculate_file_hash
from backend.services.severity_service import calculate_severity
from scripts.integrate_gps import generate_demo_gps

router = APIRouter(prefix="/api", tags=["React integration"])
ROOT = Path(__file__).resolve().parents[2]
IMAGE_OUTPUT = ROOT / "outputs" / "frontend_images"
REPORT_OUTPUT = ROOT / "outputs" / "frontend_reports"
GPSMode = Literal["real", "simulated"]
CODES = {"Longitudinal Crack": "D00", "Transverse Crack": "D10",
         "Alligator Crack": "D20", "Pothole": "D40"}
SEVERITIES = ("Low", "Medium", "High", "Unknown")
PLAYBACK_LOCK = Lock()


def load_json(path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def json_write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_name(path.name + "." + uuid4().hex + ".tmp")
    try:
        temp.write_text(json.dumps(data, ensure_ascii=False, allow_nan=False), encoding="utf-8")
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)


def file_path(media):
    try:
        return resolve_registered_file(media.file_path)
    except HTTPException:
        return None


def clean_name(media):
    return media.file_name.removeprefix("[SIMULATED] ").removeprefix("[REAL] ")


def gps_dict(media, row=None):
    # Do not substitute unrelated GPS for an unmatched damage.
    point = row if row is not None else next(iter(media.gps_records), None)
    source = point.gps_source if point else "unknown"
    return {"latitude": point.latitude if point else None,
            "longitude": point.longitude if point else None,
            "mode": source, "road_name": clean_name(media),
            "location_verified": bool(point.location_verified) if point else False}


def severity(row):
    return row.severity.severity_level if row.severity else "Unknown"


def score(row):
    return round(row.severity.severity_score * 100, 2) if row.severity else None


def mean(values):
    values = [v for v in values if v is not None]
    return round(sum(values) / len(values), 2) if values else None


def peak(rows):
    valid = [d for d in rows if d.severity]
    return max(valid, key=lambda d: d.severity.severity_score) if valid else None


def detection_json(row, width=0, height=0):
    box = row.bounding_box
    bbox = None
    if width and height and isinstance(box, list) and len(box) == 4:
        bbox = dict(zip(("x1", "y1", "x2", "y2"),
                        [max(0, min(1, v / k)) for v, k in zip(box, (width, height, width, height))]))
    return {"id": str(row.id), "class_code": CODES.get(row.damage_type, "Other"),
            "class_name": row.damage_type, "confidence": row.confidence, "bbox": bbox,
            "severity": severity(row), "severity_score": score(row),
            "gps": gps_dict(row.media, row)}


def processed(db, mode, file_type=None):
    query = db.query(models.Media).options(
        selectinload(models.Media.detections).selectinload(models.Detection.severity),
        selectinload(models.Media.gps_records)).filter(models.Media.processing_mode == mode)
    if file_type:
        query = query.filter(models.Media.file_type == file_type)
    return query.order_by(models.Media.id.desc()).all()


def image_json(media):
    meta = load_json(IMAGE_OUTPUT / str(media.id) / "metadata.json")
    path = file_path(media)
    width, height = meta.get("width", 0), meta.get("height", 0)
    rows = media.detections
    worst = peak(rows)
    return {"id": str(media.id), "filename": clean_name(media),
            "created_at": media.uploaded_at.isoformat(), "gps": gps_dict(media),
            "image_url": f"/api/media/{media.id}/file" if path else None,
            "annotated_image_url": f"/api/media/{media.id}/annotated-image" if path else None,
            "inference_time_ms": meta.get("inference_time_ms"),
            "overall_severity": severity(worst) if worst else ("Unknown" if rows else "No detection"),
            "severity_score": score(worst) if worst else None,
            "detections": [detection_json(d, width, height) for d in rows],
            "rejected_count": meta.get("rejected_count"),
            "gps_mode": media.processing_mode}


def video_json(media):
    folder = pipeline.OUTPUT / str(media.id)
    report = load_json(folder / "report.json")
    meta = report.get("video_metadata", {})
    path = file_path(media)
    raw = load_json(folder / f"{path.stem}_detections.json") if path else {}
    rows = media.detections
    worst = peak(rows)
    events = []
    groups = defaultdict(list)
    for row in rows:
        groups[float(row.frame_timestamp or 0)].append(row)
    width, height = meta.get("width", 0), meta.get("height", 0)
    for idx, (ts, group) in enumerate(sorted(groups.items())):
        top = peak(group)
        first = group[0]
        events.append({"frame_index": idx, "timestamp_sec": ts,
                       "thumbnail_url": f"/api/frames/{first.id}" if path else None,
                       "annotated_thumbnail_url": f"/api/frames/{first.id}?annotated=true" if path else None,
                       "gps": gps_dict(media, first),
                       "max_severity": severity(top) if top else "Unknown",
                       "detections": [detection_json(d, width, height) for d in group]})
    return {"id": str(media.id), "filename": clean_name(media), "created_at": media.uploaded_at.isoformat(),
            "gps_mode": media.processing_mode, "original_video_url": f"/api/media/{media.id}/file" if path else None,
            "annotated_video_url": f"/api/videos/{media.id}/playback" if (folder / "annotated.mp4").is_file() else None,
            "annotated_download_url": f"/process/{media.id}/video" if (folder / "annotated.mp4").is_file() else None,
            "report_url": f"/process/{media.id}/report" if (folder / "report.json").is_file() else None,
            "duration_sec": report.get("video_duration_seconds", meta.get("duration_seconds")),
            "processed_frames": raw.get("processed_frames"),
            "total_detections": len(rows), "peak_severity": severity(worst) if worst else ("Unknown" if rows else "No detection"),
            "severity_score": score(worst) if worst else None,
            "frame_events": events, "summary_by_class": dict(Counter(CODES.get(d.damage_type, "Other") for d in rows))}


@router.get("/health")
def adapter_health():
    from ai_engine.detector import MODEL_PATH, CONFIDENCE_PATH
    with SessionLocal() as db:
        db.query(models.Media.id).limit(1).all()
    return {"status": "healthy", "model_name": "YOLO26s", "database": "SQLite",
            "model_files_present": MODEL_PATH.is_file() and CONFIDENCE_PATH.is_file()}


@router.get("/inspections/images")
def images(gps_mode: GPSMode = "simulated", db: Session = Depends(get_db)):
    return [image_json(m) for m in processed(db, gps_mode, "image")]


@router.get("/inspections/videos")
def videos(gps_mode: GPSMode = "simulated", db: Session = Depends(get_db)):
    return [video_json(m) for m in processed(db, gps_mode, "video")]


@router.get("/media/{media_id}/file")
def registered_file(media_id: int, db: Session = Depends(get_db)):
    media = db.get(models.Media, media_id)
    path = file_path(media) if media else None
    if not path:
        raise HTTPException(404, "Original media is unavailable")
    return FileResponse(path)


def decode_image(path):
    img = cv2.imdecode(np.fromfile(str(path), dtype=np.uint8), cv2.IMREAD_COLOR)
    if img is None or not img.size:
        raise HTTPException(422, "Invalid image")
    return img


def draw_saved(image, rows):
    # No new inference. Draw the exact persisted boxes and classes.
    colors = {"D00": (255, 150, 0), "D10": (255, 0, 255), "D20": (0, 200, 255), "D40": (0, 0, 255)}
    for row in rows:
        if not isinstance(row.bounding_box, list) or len(row.bounding_box) != 4:
            continue
        x1, y1, x2, y2 = map(int, row.bounding_box)
        color = colors.get(CODES.get(row.damage_type), (180, 180, 180))
        cv2.rectangle(image, (x1, y1), (x2, y2), color, 2)
        cv2.putText(image, f"{row.damage_type} {row.confidence:.2f}", (x1, max(20,y1-8)), cv2.FONT_HERSHEY_SIMPLEX, .55, color, 2)
    return image


def jpeg(image):
    success, encoded = cv2.imencode(".jpg", image)
    if not success:
        raise HTTPException(500, "Could not encode image")
    return Response(encoded.tobytes(), media_type="image/jpeg")


@router.get("/media/{media_id}/annotated-image")
def annotated_image(media_id: int, db: Session = Depends(get_db)):
    media = db.get(models.Media, media_id)
    path = file_path(media) if media else None
    if not path or media.file_type != "image":
        raise HTTPException(404, "Image unavailable")
    return jpeg(draw_saved(decode_image(path), media.detections))


@router.get("/videos/{media_id}/playback")
def annotated_playback(media_id: int, db: Session = Depends(get_db)):
    """Optional browser-friendly H.264 copy of the existing OpenCV MP4; preserve original."""
    media = db.get(models.Media, media_id)
    source = pipeline.OUTPUT / str(media_id) / "annotated.mp4"
    if not media or media.file_type != "video" or not source.is_file():
        raise HTTPException(404, "Annotated video unavailable")
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        try:
            import imageio_ffmpeg
            ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
        except (ImportError, RuntimeError):
            return FileResponse(source, media_type="video/mp4")
    target = source.with_name("annotated_browser.mp4")
    with PLAYBACK_LOCK:
        if not target.is_file() or target.stat().st_mtime < source.stat().st_mtime:
            temp = target.with_name("annotated_browser.tmp.mp4")
            try:
                subprocess.run([ffmpeg, "-nostdin", "-hide_banner", "-loglevel", "error", "-y",
                                "-i", str(source), "-an", "-c:v", "libx264", "-preset", "fast",
                                "-vf", "pad=ceil(iw/2)*2:ceil(ih/2)*2", "-pix_fmt", "yuv420p",
                                "-movflags", "+faststart", str(temp)], check=True,
                               capture_output=True, timeout=300)
                temp.replace(target)
            except (OSError, subprocess.SubprocessError):
                return FileResponse(source, media_type="video/mp4")
            finally:
                temp.unlink(missing_ok=True)
    return FileResponse(target, media_type="video/mp4")


@router.get("/frames/{detection_id}")
def video_frame(detection_id: int, annotated: bool = False, db: Session = Depends(get_db)):
    row = db.get(models.Detection, detection_id)
    path = file_path(row.media) if row else None
    if not path or row.media.file_type != "video":
        raise HTTPException(404, "Video frame unavailable")
    cap = cv2.VideoCapture(str(path))
    try:
        cap.set(cv2.CAP_PROP_POS_MSEC, float(row.frame_timestamp or 0) * 1000)
        ok, frame = cap.read()
        if not ok:
            raise HTTPException(404, "Video frame unavailable")
        if annotated:
            frame = draw_saved(frame, [d for d in row.media.detections if d.frame_timestamp == row.frame_timestamp])
        return jpeg(frame)
    finally:
        cap.release()


def run_image(media_id, mode, lat, lon):
    if not pipeline.LOCK.acquire(blocking=False):
        raise HTTPException(409, "Another inspection is processing; try again later")
    folder = None
    committed = False
    try:
        with SessionLocal() as db:
            source = db.get(models.Media, media_id)
            if not source or source.file_type != "image":
                raise HTTPException(400, "An image is required")
            path = resolve_registered_file(source.file_path)
            digest = calculate_file_hash(path)
            if source.file_hash and source.file_hash != digest:
                raise HTTPException(409, "Registered file has changed")
            existing = db.query(models.Media).filter_by(file_hash=digest, processing_mode=mode).first()
            if existing:
                return image_json(existing)
            if mode == "simulated":
                point = generate_demo_gps(0)[0]
                lat, lon = point["latitude"], point["longitude"]
            image = decode_image(path)
            height, width = image.shape[:2]
            if pipeline.PROCESSOR is None:
                pipeline.PROCESSOR = VideoProcessor()
            start = perf_counter()
            raw = pipeline.PROCESSOR.detector.detect(image)
            elapsed = round((perf_counter() - start) * 1000, 2)
            accepted = []
            for d in raw:
                try:
                    sev = calculate_severity(d["damage_type"], d["confidence"], d["bbox"], width, height, len(raw))
                except ValueError:
                    continue
                if sev["status"] == "success":
                    accepted.append((d, sev))
            if calculate_file_hash(path) != digest:
                raise HTTPException(409, "Image changed during processing")
            media = models.Media(file_name=f"[{mode.upper()}] {clean_name(source)}",
                                 file_type="image", file_path=source.file_path, file_hash=digest, processing_mode=mode)
            db.add(media); db.flush()
            db.add(models.GPSRecord(media_id=media.id, timestamp=0, latitude=lat, longitude=lon,
                                    gps_source=mode, location_verified=False))
            for d, sev in accepted:
                row = models.Detection(media_id=media.id, class_id=d["class_id"], damage_type=d["damage_type"],
                                       confidence=d["confidence"], bounding_box=d["bbox"], frame_timestamp=0,
                                       latitude=lat, longitude=lon, gps_source=mode, location_verified=False)
                db.add(row); db.flush()
                db.add(models.Severity(detection_id=row.id, **{k: sev[k] for k in
                       ("damage_area", "damage_density", "severity_score", "severity_level")}))
            folder = IMAGE_OUTPUT / str(media.id)
            if folder.exists():
                folder = None
                raise HTTPException(409, "Image output already exists")
            json_write(folder / "metadata.json", {"width": width, "height": height,
                       "inference_time_ms": elapsed, "rejected_count": len(raw)-len(accepted)})
            db.commit(); committed = True
            db.refresh(media)
            return image_json(media)
    finally:
        if folder and not committed:
            import shutil
            shutil.rmtree(folder, ignore_errors=True)
        pipeline.LOCK.release()


@router.post("/analyze/image")
async def analyze_image(file: UploadFile = File(...), gps_mode: GPSMode = Form("simulated"),
                        latitude: float | None = Form(None), longitude: float | None = Form(None),
                        db: Session = Depends(get_db)):
    if gps_mode == "real" and (latitude is None or longitude is None or not
            (math.isfinite(latitude) and math.isfinite(longitude) and -90 <= latitude <= 90 and -180 <= longitude <= 180)):
        raise HTTPException(422, "Enter genuine image location coordinates; no simulated fallback")
    if Path(file.filename or "").suffix.lower() not in {".jpg", ".jpeg", ".png"}:
        raise HTTPException(422, "Upload JPG, JPEG or PNG")
    registered = await upload_file(Response(), file, db)
    db.close()
    return await run_in_threadpool(run_image, registered["media_id"], gps_mode, latitude, longitude)


@router.post("/analyze/video")
async def analyze_video(file: UploadFile = File(...), gps_mode: GPSMode = Form("simulated"),
                        sample_fps: float = Form(2), gps_records: str = Form("[]"),
                        db: Session = Depends(get_db)):
    if Path(file.filename or "").suffix.lower() not in {".mp4", ".webm", ".mov", ".avi", ".mkv", ".m4v"}:
        raise HTTPException(422, "Upload a supported video format")
    try:
        request = ProcessRequest(media_id=1, gps_mode=gps_mode, sample_fps=sample_fps, gps_records=json.loads(gps_records))
    except (ValueError, ValidationError) as exc:
        raise HTTPException(422, "Invalid video settings or GPS JSON: " + str(exc))
    registered = await upload_file(Response(), file, db)
    db.close()
    result = await run_in_threadpool(pipeline.run_pipeline, registered["media_id"], gps_mode,
                                   request.sample_fps, [p.model_dump() for p in request.gps_records])
    with SessionLocal() as session:
        media = session.get(models.Media, result["media_id"])
        return video_json(media)


def map_point(d):
    return {"id": str(d.id), "inspection_id": str(d.media_id), "source_type": d.media.file_type,
            "road_name": clean_name(d.media), "primary_class": CODES.get(d.damage_type, "Other"),
            "class_name": d.damage_type, "detection_count": 1, "confidence": d.confidence,
            "severity": severity(d), "severity_score": score(d), "latitude": d.latitude,
            "longitude": d.longitude, "gps_mode": d.gps_source, "location_verified": bool(d.location_verified),
            "detected_at": d.detected_at.isoformat(), "frame_timestamp": d.frame_timestamp}


@router.get("/map/damages")
def mapped(gps_mode: GPSMode = "simulated", db: Session = Depends(get_db)):
    return [map_point(d) for m in processed(db, gps_mode) for d in m.detections
            if d.gps_source == gps_mode and d.latitude is not None and d.longitude is not None
            and math.isfinite(d.latitude) and math.isfinite(d.longitude)
            and -90 <= d.latitude <= 90 and -180 <= d.longitude <= 180]


@router.get("/analytics")
def analytics(gps_mode: GPSMode = "simulated", db: Session = Depends(get_db)):
    media = processed(db, gps_mode)
    rows = [d for m in media for d in m.detections]
    counts = Counter(severity(d) for d in rows)
    classes = []
    for name, code in CODES.items():
        related = [d for d in rows if d.damage_type == name]
        classes.append({"code": code, "name": name, "count": len(related), "avg_severity": mean([score(d) for d in related])})
    if any(d.damage_type not in CODES for d in rows):
        related = [d for d in rows if d.damage_type not in CODES]
        classes.append({"code": "Other", "name": "Other (legacy)", "count": len(related), "avg_severity": mean([score(d) for d in related])})
    days = defaultdict(list)
    for d in rows:
        days[d.detected_at.date().isoformat()].append(d)
    corridors = []
    for m in media:
        ds = m.detections
        top = peak(ds)
        corridors.append({"corridor": f"#{m.id} {clean_name(m)}", "segments_scanned": 1,
                          "damage_count": len(ds), "potholes": sum(d.damage_type == "Pothole" for d in ds),
                          "cracks": sum("crack" in d.damage_type.lower() for d in ds),
                          "avg_severity_score": mean([score(d) for d in ds]),
                          "condition_label": severity(top) if top else "Unknown"})
    timings = [load_json(IMAGE_OUTPUT / str(m.id) / "metadata.json").get("inference_time_ms")
               for m in media if m.file_type == "image"]
    return {"total_inspections": len(media), "total_damages": len(rows),
            "high_hotspots": counts["High"], "avg_confidence": mean([d.confidence for d in rows]),
            "avg_inference_ms": mean(timings), "mean_severity": mean([score(d) for d in rows]),
            "class_breakdown": classes, "severity_breakdown": [{"severity": s, "count": counts[s],
              "percentage": round(counts[s] / len(rows)*100, 1) if rows else 0} for s in SEVERITIES],
            "timeline": [{"date": day, "damages": len(ds), "avg_severity": mean([score(d) for d in ds])}
                         for day, ds in sorted(days.items())], "corridors": corridors}


class ReportRequest(BaseModel):
    title: str
    corridor: str = ""
    gpsMode: GPSMode
    severityFilter: Literal["All", "Low", "Medium", "High", "Unknown"] = "All"
    notes: str = ""


@router.get("/reports")
def reports(gps_mode: GPSMode = "simulated"):
    results = [load_json(p) for p in REPORT_OUTPUT.glob("*.json")]
    return sorted([r for r in results if r.get("gps_mode") == gps_mode],
                  key=lambda r: r.get("generated_at", ""), reverse=True)


@router.post("/reports/generate")
def generate_report(request: ReportRequest, db: Session = Depends(get_db)):
    selected = [map_point(d) for m in processed(db, request.gpsMode) for d in m.detections
                if request.severityFilter == "All" or severity(d) == request.severityFilter]
    counts = Counter(d["severity"] for d in selected)
    report = {"id": uuid4().hex, "title": request.title.strip() or "Road damage report",
              "corridor": request.corridor.strip() or "All inspections (label only)",
              "generated_at": datetime.now(timezone.utc).isoformat(),
              "gps_mode": request.gpsMode, "status": "Generated", "total_inspections": len({d["inspection_id"] for d in selected}),
              "total_damages": len(selected), "high_count": counts["High"], "medium_count": counts["Medium"],
              "low_count": counts["Low"], "avg_severity_score": mean([d["severity_score"] for d in selected]),
              "notes": request.notes, "items": selected}
    json_write(REPORT_OUTPUT / (report["id"] + ".json"), report)
    return report
