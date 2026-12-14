
# RoadDamageAI — Frontend Integration Guide

## 1. Project Overview

RoadDamageAI is an AI-powered road damage detection
and severity assessment system.

The backend processes road videos using YOLO26s,
OpenCV, damage tracking, severity scoring and GPS
synchronization.

## 2. Technology Stack

- Python
- FastAPI
- YOLO26s
- PyTorch
- OpenCV
- SQLAlchemy
- SQLite
- REST API

## 3. Start Backend

Activate the virtual environment:

    .\venv\Scripts\Activate.ps1

Start the server:

    python -m uvicorn backend.main:app --reload

Base URL:

    http://127.0.0.1:8000

Swagger Documentation:

    http://127.0.0.1:8000/docs

OpenAPI Specification:

    docs/openapi.json

## 4. API Endpoints

| Method | Endpoint | Purpose |
|--------|----------|---------|
| GET | /health | Backend health check |
| GET | /database/status | Database status |
| POST | /upload/ | Upload media |
| POST | /process/ | Automated video processing |
| GET | /process/{id}/report | JSON analysis report |
| GET | /process/{id}/video | Annotated video |
| GET | /map/detections | Map markers |
| GET | /map/statistics | Dashboard statistics |

## 5. Video Upload

Endpoint:

    POST /upload/

Content-Type:

    multipart/form-data

Form field:

    file

Supported video extensions:

- MP4
- AVI
- MOV
- MKV
- WEBM
- M4V

Maximum video size: 200 MB.

The backend validates file content, size,
metadata and SHA-256 hash.

Save the media_id returned by the upload API.

HTTP 201 indicates a new upload.
HTTP 200 can indicate an existing identical upload.

## 6. Automated Processing

Endpoint:

    POST /process/

Example simulated GPS request:

```json
{
    "media_id": 5,
    "gps_mode": "simulated",
    "sample_fps": 2,
    "gps_records": []
}
```

Example response:

```json
{
    "status": "completed",
    "duplicate_processing": false,
    "media_id": 6,
    "processing_mode": "simulated",
    "gps_source": "simulated",
    "is_demo": true,
    "warning": "SIMULATED LOCATIONS ONLY",
    "accepted_tracks": 4,
    "gps_synchronized_tracks": 4,
    "severity_summary": {
        "Low": 0,
        "Medium": 1,
        "High": 3
    },
    "report_url": "/process/6/report",
    "annotated_video_url": "/process/6/video"
}
```

The response above illustrates the API structure.
Actual values depend on the input video.

Processing is synchronous. Display a loading
indicator until the request completes.

Use the processed media_id and returned URLs,
not the original uploaded media_id.

## 7. Real GPS Processing

Real GPS mode requires coordinates recorded
simultaneously with the original road video.

GPS timestamps must be relative to video start.

Example GPS record structure:

```json
{
    "timestamp": 0,
    "latitude": 23.5,
    "longitude": 87.3,
    "accuracy": 5
}
```

These coordinates are illustrative only.

Known downloaded demo videos must not be
associated with unrelated real GPS records.

Real-world field testing is pending.

## 8. Map Integration

Simulated map:

    GET /map/detections?gps_source=simulated

Real-source map:

    GET /map/detections?gps_source=real

Never display simulated coordinates as
verified real-world road damage locations.

Use separate filters for real and simulated data.

## 9. Dashboard Statistics

Endpoint:

    GET /map/statistics?gps_source=simulated

Example response:

```json
{
    "gps_source": "simulated",
    "is_demo": true,
    "warning": "SIMULATED LOCATIONS ONLY",
    "total_detections": 52,
    "low": 11,
    "medium": 33,
    "high": 8,
    "unknown": 0
}
```

Severity colors:

- Low: Green
- Medium: Yellow or Orange
- High: Red
- Unknown: Gray

## 10. Frontend Error Handling

| HTTP Code | Meaning |
|-----------|---------|
| 200 | Successful request |
| 201 | New media uploaded |
| 400 | Invalid or unsupported input |
| 404 | Resource not found |
| 409 | Processing or integrity conflict |
| 413 | File size limit exceeded |
| 422 | Validation failed |
| 500 | Unexpected server error |

Display meaningful error messages from the API.

Zero detections is a valid processing result,
not necessarily an application error.

## 11. Integration Workflow

1. Check backend health.
2. Upload video.
3. Read uploaded media ID.
4. Submit processing request.
5. Display processing indicator.
6. Read processed media ID.
7. Display severity statistics.
8. Display annotated video if available.
9. Retrieve the JSON report if available.
10. Display GPS markers with source labels.

## 12. Important Integration Notes

- Do not hardcode media IDs.
- Use returned report and video URLs.
- Handle null output URLs.
- Do not expose local database file paths.
- Configure CORS before connecting a frontend
  hosted on a different origin.
- Browser-compatible video encoding may be needed.
- Prevent repeated processing requests while
  another request is running.
- Do not expose private GPS records publicly.

## 13. Current Limitations

- GPS coordinates represent camera locations.
- Severity is an experimental relative score.
- Damage tracks are estimated unique detections.
- Real GPS field validation is pending.
- Public deployment security requires additional work.
- Existing processing results are reused per
  video hash and processing mode.

## 14. Repository

https://github.com/Shourya-Raj1/RoadDamageAI

Refer to openapi.json for the current API schema.
