"""Точка входа FastAPI. Документация API: http://localhost:8000/docs (Swagger UI)."""
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import admin, auth, courses, enrollments
from app.core.config import get_settings
from app.core.errors import register_error_handlers
from app.services.prediction_service import model_ready

logging.basicConfig(level=logging.INFO)

settings = get_settings()
app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="API системы прогнозирования успеваемости студентов по данным LMS (Moodle / Canvas).",
    docs_url="/docs",
    openapi_url="/api/openapi.json",
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
register_error_handlers(app)

for r in (auth.router, courses.router, enrollments.router, admin.router):
    app.include_router(r, prefix="/api")


@app.get("/api/health", tags=["Health"])
def health():
    return {"status": "ok", "model_ready": model_ready()}
