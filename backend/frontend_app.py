"""Additive React entrypoint; the original backend.main and Streamlit stay unchanged."""
from backend.main import app
from backend.routes.frontend_api import router

app.include_router(router)
