"""FastAPI entrypoint for the user service."""

import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from common.cors import get_cors_allow_origins
from common.db.bootstrap import ensure_database_schema, ensure_default_admin
from common.db.session import SessionLocal
from common.logging.setup import configure_logging
from common.performance import PerformanceTraceMiddleware
from services.user_service.app.api.routes import learning_portrait, study_tools, users

configure_logging("user-service")

app = FastAPI(
    title="user-service",
    version="0.1.0",
    description="User management service for the personalized learning platform.",
)
app.add_middleware(PerformanceTraceMiddleware, service_name="user-service")
app.add_middleware(
    CORSMiddleware,
    allow_origins=get_cors_allow_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(users.router, prefix="/users", tags=["users"])
app.include_router(study_tools.router, prefix="/study", tags=["study-tools"])
app.include_router(learning_portrait.router, tags=["learning-portrait"])


@app.on_event("startup")
def startup_bootstrap() -> None:
    """Ensure local development auth can work without manual DB setup."""

    ensure_database_schema()
    if os.getenv("AUTO_CREATE_ADMIN", "true").strip().lower() in {"1", "true", "yes", "on"}:
        db = SessionLocal()
        try:
            ensure_default_admin(db)
        finally:
            db.close()


@app.get("/health", summary="Health check")
def health_check() -> dict[str, str]:
    """Simple liveness probe."""

    return {"status": "ok", "service": "user-service"}
