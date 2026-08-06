from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.auth.hmac import AuthContext, hmac_auth_required
from app.config import get_settings
from app.db.session import get_db
from app.services.job_service import JobService

router = APIRouter(prefix="/maintenance", tags=["maintenance"])


@router.post("/cleanup")
def cleanup_old_scans(
    days_old: int = Query(30, ge=1),
    db: Session = Depends(get_db),
    auth: AuthContext | None = Depends(hmac_auth_required),
):
    deleted = JobService(db).cleanup_old_jobs(days_old)
    return {"deleted": deleted, "days_old": days_old}


@router.post("/detect-crashed")
def detect_crashed_jobs(
    timeout_minutes: int | None = Query(default=None, ge=1),
    db: Session = Depends(get_db),
    auth: AuthContext | None = Depends(hmac_auth_required),
):
    settings = get_settings()
    timeout = timeout_minutes or settings.job_heartbeat_timeout_minutes
    jobs = JobService(db).detect_crashed_jobs(timeout)
    return {
        "timeout_minutes": timeout,
        "crashed": [j.scan_id for j in jobs],
        "count": len(jobs),
    }
