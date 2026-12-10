
from contextlib import asynccontextmanager

from fastapi import FastAPI
from sqlalchemy import inspect

from backend.database import engine, Base
from backend import models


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


@app.get("/")
def home():

    return {
        "project": "RoadDamageAI",
        "status": "Backend is running"
    }


@app.get("/health")
def health():

    return {
        "status": "healthy"
    }


@app.get("/database/status")
def database_status():

    inspector = inspect(engine)

    tables = inspector.get_table_names()

    return {
        "database": "SQLite",
        "status": "Connected",
        "total_tables": len(tables),
        "tables": tables
    }
