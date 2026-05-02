"""
Health and readiness endpoints.

Follows Kubernetes probe conventions:
- /health (liveness): Is the process alive?
- /ready (readiness): Can it serve traffic? (DB connected, etc.)
"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import text

from app.database import get_db
from app.config import settings

router = APIRouter(tags=["health"])


@router.get("/health")
def health_check():
    """Liveness probe — is the application process running?"""
    return {
        "status": "healthy",
        "app": settings.app_name,
        "version": settings.app_version,
    }


@router.get("/ready")
def readiness_check(db: Session = Depends(get_db)):
    """Readiness probe — can we serve traffic? Checks DB connectivity."""
    try:
        db.execute(text("SELECT 1"))
        db_status = "connected"
    except Exception as e:
        return {
            "status": "not_ready",
            "database": f"error: {e}",
        }

    return {
        "status": "ready",
        "database": db_status,
        "embedding_provider": settings.embedding_provider,
    }
