
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from backend.routes import geo_map
from fastapi.responses import FileResponse

from sqlalchemy import inspect

from backend.database import engine, Base
from backend import models

from backend.routes import (
    media,
    detections,
    severity,
    gps,
    upload
)


BASE_DIR = Path(__file__).resolve().parents[1]

UPLOAD_DIR = BASE_DIR / "uploads"

UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


@asynccontextmanager
async def lifespan(app: FastAPI):

    Base.metadata.create_all(bind=engine)

    print("Database initialized successfully!")

    yield


app = FastAPI(
    title="RoadDamageAI",
    description="AI-Based Road Damage Detection System",
    version="1.0.0",
    lifespan=lifespan
)


# Register APIs

app.include_router(media.router)

app.include_router(detections.router)

app.include_router(severity.router)

app.include_router(gps.router)

app.include_router(upload.router)

app.include_router(geo_map.router)

from backend.routes import process
app.include_router(process.router)


# Serve uploaded files

app.mount(
    "/uploads",
    StaticFiles(directory=str(UPLOAD_DIR)),
    name="uploads"
)


@app.get("/")
def home():

    return {
        "project": "RoadDamageAI",
        "status": "Backend is running"
    }


@app.get("/health")
def health():

    return {"status": "healthy"}


@app.get("/database/status")
def database_status():

    tables = inspect(engine).get_table_names()

    return {
        "database": "SQLite",
        "status": "Connected",
        "total_tables": len(tables),
        "tables": tables
    }

@app.get("/dashboard/map", include_in_schema=False)
def show_damage_map():

    return FileResponse(
        BASE_DIR / "templates" / "map.html",
        media_type="text/html"
    )