from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app import __version__
from app.clients.minio_client import MinIOClient
from app.db.session import get_db
from app.schemas import HealthResponse
from app.services.job_service import JobService

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
def health(db: Session = Depends(get_db)):
    db_status = "ok"
    minio_status = "ok"
    try:
        db.execute(text("SELECT 1"))
    except Exception:  # noqa: BLE001
        db_status = "error"
    try:
        if not MinIOClient().ping():
            minio_status = "error"
    except Exception:  # noqa: BLE001
        minio_status = "error"
    overall = "ok" if db_status == "ok" and minio_status == "ok" else "degraded"
    return HealthResponse(
        status=overall,
        database=db_status,
        minio=minio_status,
        version=__version__,
    )


@router.get("/stats")
def service_stats(db: Session = Depends(get_db)):
    stats = JobService(db).statistics()
    return {
        "jobs_by_status": stats,
        "total_jobs": sum(stats.values()),
        "version": __version__,
    }
