from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Optional
from uuid import uuid4

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import CheckpointStage, Job, JobCheckpoint, JobStatus
from app.utils.helpers import calculate_duration


class JobService:
    def __init__(self, db: Session):
        self.db = db

    def create_job(
        self,
        organization_id: str,
        request_config: dict[str, Any],
        date_range_from: datetime,
        date_range_to: datetime,
        scan_id: str | None = None,
    ) -> Job:
        job = Job(
            scan_id=scan_id or str(uuid4()),
            organization_id=organization_id,
            status=JobStatus.PENDING,
            date_range_from=date_range_from,
            date_range_to=date_range_to,
            request_config=request_config,
            entity_record_counts={},
            last_heartbeat=datetime.now(timezone.utc),
        )
        self.db.add(job)
        self.db.commit()
        self.db.refresh(job)
        return job

    def get_job(self, scan_id: str) -> Job | None:
        return self.db.scalar(select(Job).where(Job.scan_id == scan_id))

    def update_job_status(self, scan_id: str, status: JobStatus) -> Job:
        job = self.get_job(scan_id)
        if not job:
            raise ValueError(f"Job not found: {scan_id}")
        job.status = status
        job.last_heartbeat = datetime.now(timezone.utc)
        self.db.commit()
        self.db.refresh(job)
        return job

    def update_heartbeat(self, scan_id: str) -> None:
        job = self.get_job(scan_id)
        if not job:
            return
        job.last_heartbeat = datetime.now(timezone.utc)
        self.db.commit()

    def save_checkpoint(
        self,
        scan_id: str,
        stage: CheckpointStage,
        cursor_position: str | None,
        records_processed: int,
        extra: dict[str, Any] | None = None,
    ) -> JobCheckpoint:
        job = self.get_job(scan_id)
        if not job:
            raise ValueError(f"Job not found: {scan_id}")
        cp = self.db.scalar(
            select(JobCheckpoint).where(
                JobCheckpoint.job_id == job.id, JobCheckpoint.stage == stage
            )
        )
        if cp is None:
            cp = JobCheckpoint(job_id=job.id, stage=stage)
            self.db.add(cp)
        cp.cursor_position = cursor_position
        cp.records_processed = records_processed
        cp.extra = extra or {}
        cp.last_updated_at = datetime.now(timezone.utc)
        job.last_heartbeat = datetime.now(timezone.utc)
        self.db.commit()
        self.db.refresh(cp)
        return cp

    def get_latest_checkpoint(self, scan_id: str, stage: CheckpointStage | None = None) -> JobCheckpoint | None:
        job = self.get_job(scan_id)
        if not job:
            return None
        stmt = select(JobCheckpoint).where(JobCheckpoint.job_id == job.id)
        if stage:
            stmt = stmt.where(JobCheckpoint.stage == stage)
        stmt = stmt.order_by(JobCheckpoint.last_updated_at.desc())
        return self.db.scalar(stmt)

    def complete_job(self, scan_id: str, stats: dict[str, Any] | None = None) -> Job:
        job = self.get_job(scan_id)
        if not job:
            raise ValueError(f"Job not found: {scan_id}")
        job.status = JobStatus.COMPLETED
        if stats:
            job.entity_record_counts = {**(job.entity_record_counts or {}), **stats}
        job.completed_at = datetime.now(timezone.utc)
        job.last_heartbeat = job.completed_at
        self.db.commit()
        self.db.refresh(job)
        return job

    def fail_job(self, scan_id: str, error: str) -> Job:
        job = self.get_job(scan_id)
        if not job:
            raise ValueError(f"Job not found: {scan_id}")
        job.status = JobStatus.FAILED
        job.error_message = error[:4000]
        job.completed_at = datetime.now(timezone.utc)
        self.db.commit()
        self.db.refresh(job)
        return job

    def cancel_job(self, scan_id: str) -> Job:
        job = self.get_job(scan_id)
        if not job:
            raise ValueError(f"Job not found: {scan_id}")
        job.status = JobStatus.CANCELLED
        job.completed_at = datetime.now(timezone.utc)
        self.db.commit()
        self.db.refresh(job)
        return job

    def detect_crashed_jobs(self, timeout_minutes: int) -> list[Job]:
        cutoff = datetime.now(timezone.utc) - timedelta(minutes=timeout_minutes)
        active = {
            JobStatus.PENDING,
            JobStatus.FETCHING_ENVELOPES,
            JobStatus.FETCHING_DETAILS,
            JobStatus.NORMALIZING,
            JobStatus.UPLOADING_TO_MINIO,
        }
        jobs = list(
            self.db.scalars(
                select(Job).where(Job.status.in_(active), Job.last_heartbeat < cutoff)
            )
        )
        for job in jobs:
            job.status = JobStatus.CRASHED
            job.error_message = f"Heartbeat stale (>{timeout_minutes}m)"
        self.db.commit()
        return jobs

    def cleanup_old_jobs(self, days_old: int) -> int:
        cutoff = datetime.now(timezone.utc) - timedelta(days=days_old)
        jobs = list(self.db.scalars(select(Job).where(Job.created_at < cutoff)))
        count = len(jobs)
        for job in jobs:
            self.db.delete(job)
        self.db.commit()
        return count

    def list_jobs(
        self, organization_id: str | None, page: int, page_size: int
    ) -> tuple[list[Job], int]:
        stmt = select(Job)
        count_stmt = select(func.count()).select_from(Job)
        if organization_id:
            stmt = stmt.where(Job.organization_id == organization_id)
            count_stmt = count_stmt.where(Job.organization_id == organization_id)
        total = self.db.scalar(count_stmt) or 0
        jobs = list(
            self.db.scalars(
                stmt.order_by(Job.created_at.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        )
        return jobs, total

    def statistics(self) -> dict[str, int]:
        rows = self.db.execute(select(Job.status, func.count()).group_by(Job.status)).all()
        return {status.value if hasattr(status, "value") else str(status): count for status, count in rows}

    def to_status_dict(self, job: Job) -> dict[str, Any]:
        cp = self.get_latest_checkpoint(job.scan_id)
        return {
            "scan_id": job.scan_id,
            "organization_id": job.organization_id,
            "status": job.status.value,
            "date_range_from": job.date_range_from,
            "date_range_to": job.date_range_to,
            "entity_record_counts": job.entity_record_counts or {},
            "error_message": job.error_message,
            "last_heartbeat": job.last_heartbeat,
            "created_at": job.created_at,
            "completed_at": job.completed_at,
            "normalized_at": job.normalized_at,
            "minio_uploaded_at": job.minio_uploaded_at,
            "duration_seconds": calculate_duration(job.created_at, job.completed_at or datetime.now(timezone.utc)),
            "checkpoint": (
                {
                    "stage": cp.stage.value,
                    "cursor_position": cp.cursor_position,
                    "records_processed": cp.records_processed,
                    "extra": cp.extra,
                }
                if cp
                else None
            ),
        }
