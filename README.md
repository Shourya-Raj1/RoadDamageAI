# RoadDamageAI

**Road damage detection, severity estimation, and GPS mapping from photos and videos.**

RoadDamageAI helps reviewers find potholes and cracks in road footage. Upload a photo or a video, compare the original with annotated results, and review detections on a map. The dashboard keeps inspection history and exports reports as CSV or JSON.

[Quick start](#quick-start) · [How it works](#how-it-works) · [Model evaluation](#model-evaluation) · [API](#api) · [Troubleshooting](#troubleshooting)

## Team contributions

| Contributor | Contributions |
| --- | --- |
| [Shourya Raj](https://github.com/Shourya-Raj1) | Evaluated the detection models, built the image and video processing pipeline, and integrated severity scoring, GPS mapping, SQLite, and FastAPI with the React app. |
| [Mouly Sikdar](https://github.com/Mouly19) | Developed the React frontend for the inspection dashboard, image and video analysis, maps, and reports. She also contributed to the FastAPI backend. |


> **Project status** — Local research prototype. The app requires a separate YOLO26s checkpoint. Simulated GPS is available for demos. Real GPS field validation is pending.

## Quick start

The following commands use Windows PowerShell. The local demo ran with Python 3.13 and Node.js 24. The detector uses CUDA when available and otherwise runs on the CPU.

### 1. Clone and install

```powershell
git clone https://github.com/Shourya-Raj1/RoadDamageAI.git
Set-Location RoadDamageAI

py -3.13 -m venv venv
.\venv\Scripts\python.exe -m pip install --upgrade pip
.\venv\Scripts\python.exe -m pip install fastapi uvicorn "pydantic>=2" "sqlalchemy>=2" python-multipart ultralytics torch torchvision opencv-python numpy imageio-ffmpeg

npm --prefix frontend_live ci
```

### 2. Add the model

Request the four-class distilled YOLO26s checkpoint from the project maintainer. Git excludes the weights. Place the checkpoint alongside the confidence configuration.

```text
models/deployment/
├── RoadDamageAI_YOLO26s.pt
└── confidence_config.json
```

The detector checks the class names and their order when loading the model. A generic YOLO checkpoint will fail this check. The training dataset is optional for inference.

### 3. Start the app

Open two PowerShell terminals in the repository root.

**Terminal 1 — FastAPI**

```powershell
.\venv\Scripts\python.exe -m uvicorn backend.frontend_app:app --host 127.0.0.1 --port 8000
```

**Terminal 2 — React**

```powershell
npm --prefix frontend_live run dev
```

Open the [dashboard](http://127.0.0.1:3000) or explore the [interactive API docs](http://127.0.0.1:8000/docs). FastAPI creates the SQLite tables on first startup.

### 4. Run a sample inspection

1. Select **Simulated** GPS and open **Image Analysis**.
2. Choose the **Pothole** sample and click **Analyze Image**.
3. Compare the original and annotated views. Open **Saved History** to find the inspection.
4. Try a short road video at **2 FPS**. Review the detected tracks, then open **GPS Damage Map** and **Reports**.

The sample walkthrough exercises the model. The [health endpoint](http://127.0.0.1:3000/backend-api/api/health) only checks database access and the presence of the model files.

## How it works

```mermaid
flowchart LR
    A[Photo or video] --> B[FastAPI upload validation]
    B --> C[OpenCV image or sampled frames]
    C --> D[YOLO26s detection]
    D -->|Photo| F[Severity scoring]
    D -->|Video| E[Track repeated detections]
    E --> F
    F --> G[GPS matching]
    G --> H[(SQLite)]
    H --> I[React dashboard, map and reports]
```

| Component | Responsibility |
| --- | --- |
| [React frontend](frontend_live/src/) | Vite, Tailwind CSS, Leaflet maps and Recharts analytics |
| [FastAPI routes](backend/routes/frontend_api.py) | Inspections, playback, map data, analytics and reports |
| [Detector](ai_engine/detector.py) | YOLO26s inference at 640 × 640 and per-class confidence filtering |
| [Video pipeline](ai_engine/pipeline.py) | Frame sampling, tracking, scoring, GPS matching and persistence |
| [Database models](backend/models.py) | SQLAlchemy records for media, detections, severity and GPS |

### Why video counts change

The tracker groups repeated observations across sampled frames. The severity service then filters low-confidence tracks. One demo run produced the following results.

| Stage | Count |
| --- | ---: |
| Raw frame detections | 100 |
| Estimated tracks | 58 |
| Accepted tracks | 48 |
| Low / Medium / High | 11 / 32 / 5 |

The same defect can appear in several frames. Tracking reduces repeated counts, but a track can still split or merge. Treat totals as estimates.

### Severity and location

The [severity service](backend/services/severity_service.py) combines three signals. The dashboard displays the resulting score on a 0–100 scale.

```text
score = 100 × (0.50 × area + 0.30 × density + 0.20 × damage_type_weight)
```

Area reaches its maximum at 20% frame coverage. Density reaches its maximum at 10 detections in a frame. Scores below 30 are **Low**, scores from 30 to below 65 are **Medium**, and scores of 65 or more are **High**. Camera angle and distance affect these estimates. The score cannot measure pothole depth.

- **Simulated GPS** generates demonstration coordinates and keeps them separate from real GPS records.
- **Real GPS** requires photo coordinates or a matching video GPS log in JSON. Video timestamps use seconds from the recording start. The nearest GPS record must be within three seconds. A map marker estimates the camera position, and the physical defect location remains unverified.

## Model evaluation

We compared two checkpoints on the same **1,172 Indian validation images** from the [RDD2022 dataset](https://figshare.com/articles/dataset/RDD2022_-_The_multi-national_Road_Damage_Dataset_released_through_CRDDC_2022/21431547), covering 1,047 labeled instances across four shared classes.

| Model | Precision | Recall | mAP50 | mAP50–95 | Pothole AP50 |
| --- | ---: | ---: | ---: | ---: | ---: |
| YOLO11s baseline | 59.76% | 39.57% | 41.63% | 21.10% | 43.36% |
| **YOLO26s distilled** | **65.92%** | **51.06%** | **58.09%** | **33.25%** | **63.92%** |

The pretrained YOLO26s checkpoint improved mAP50 by **16.46 percentage points**. The comparison required no additional training.

| Code | Damage type | Instances | YOLO26s AP50 |
| --- | --- | ---: | ---: |
| D00 | Longitudinal crack | 223 | 46.43% |
| D10 | Transverse crack | 11 | 40.87% |
| D20 | Alligator crack | 307 | 81.15% |
| D40 | Pothole | 506 | 63.92% |

The transverse crack result is based on only 11 examples. Overlap with the external checkpoint's training data is unknown. Independent road footage is needed to assess field performance.

[Model comparison script](scripts/compare_external_models.py) · [Resolution experiment](scripts/optimize_yolo26.py)

## API

FastAPI listens on `http://127.0.0.1:8000`. Vite forwards browser requests under `/backend-api` to the same routes.

| Method | Route | Purpose |
| --- | --- | --- |
| GET | `/api/health` | Check database connectivity and model files |
| POST | `/api/analyze/image` | Analyze a photo |
| POST | `/api/analyze/video` | Process a video and track damage |
| GET | `/api/inspections/images` | List image inspections |
| GET | `/api/inspections/videos` | List video inspections |
| GET | `/api/map/damages` | Retrieve mapped detections |
| GET | `/api/analytics` | Summarize inspection results |
| POST | `/api/reports/generate` | Generate a report |
| GET | `/api/reports` | List saved reports |

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| API routes return 404 | Start Uvicorn with `backend.frontend_app:app` to load the React routes. |
| FastAPI module missing | Use the virtual environment's Python executable shown in the startup command. |
| Annotated video is blank | Install `imageio-ffmpeg` in the same environment and restart FastAPI for H.264 playback. |
| Map background is missing | Check internet access for map tiles. |
| A repeated upload returns an earlier result | The app reuses results by file hash and GPS mode. Changing the sampling rate alone can reuse a previous inspection. |

## Local datas

SQLite stores inspection records in `backend/road_damage.db`. Uploaded media and generated files live in `uploads/` and `outputs/`. Keep these files, private GPS traces, model weights and environment secrets out of Git.
