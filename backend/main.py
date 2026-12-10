
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy import inspect

from backend.database import engine, Base
from backend import models

from backend.routes import (
    media,
    detections,
    severity,
    gps
)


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


# Register API routes

app.include_router(media.router)

app.include_router(detections.router)

app.include_router(severity.router)

app.include_router(gps.router)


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
