from typing import Literal
from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, ConfigDict, model_validator
from ai_engine.pipeline import run_pipeline, OUTPUT

router = APIRouter(prefix='/process', tags=['AI Processing'])

class GPSPoint(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    timestamp: float = Field(ge=0)
    latitude: float = Field(ge=-90, le=90)
    longitude: float = Field(ge=-180, le=180)
    accuracy: float | None = Field(default=None, ge=0)

class ProcessRequest(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)
    media_id: int = Field(gt=0)
    gps_mode: Literal['real', 'simulated']
    sample_fps: float = Field(default=2, ge=0.5, le=5)
    gps_records: list[GPSPoint] = Field(default_factory=list, max_length=100000)

    @model_validator(mode='after')
    def check_gps(self):
        if self.gps_mode == 'real' and not self.gps_records:
            raise ValueError('Real mode requires recorded GPS timestamps relative to video start')
        if self.gps_mode == 'simulated' and self.gps_records:
            raise ValueError('Do not supply GPS records in simulated mode')
        return self

@router.post('/')
def process_video(data: ProcessRequest):
    return run_pipeline(data.media_id, data.gps_mode, data.sample_fps, [p.model_dump() for p in data.gps_records])

@router.get('/{media_id}/report')
def get_report(media_id: int):
    path = OUTPUT / str(media_id) / 'report.json'
    if not path.is_file():
        raise HTTPException(404, 'Pipeline report not available')
    return FileResponse(path, media_type='application/json')

@router.get('/{media_id}/video')
def get_video(media_id: int):
    path = OUTPUT / str(media_id) / 'annotated.mp4'
    if not path.is_file():
        raise HTTPException(404, 'Annotated video not available')
    return FileResponse(path, media_type='video/mp4')
