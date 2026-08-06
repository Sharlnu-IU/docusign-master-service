from __future__ import annotations

import logging
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import AuditLog

logger = logging.getLogger(__name__)


class AuditService:
    def __init__(self, db: Session):
        self.db = db

    def write_audit(
        self,
        event_category: str,
        event_type: str,
        outcome: str = "success",
        organization_id: str | None = None,
        extra_metadata: dict[str, Any] | None = None,
        **kwargs: Any,
    ) -> None:
        try:
            row = AuditLog(
                event_category=event_category,
                event_type=event_type,
                outcome=outcome,
                organization_id=organization_id,
                extra_metadata=extra_metadata or {},
                **{k: v for k, v in kwargs.items() if hasattr(AuditLog, k)},
            )
            self.db.add(row)
            self.db.commit()
        except Exception:  # noqa: BLE001
            logger.exception("audit write failed")
            try:
                self.db.rollback()
            except Exception:  # noqa: BLE001
                pass

    def get_logs(
        self,
        org_id: str | None,
        event_category: str | None,
        event_type: str | None,
        outcome: str | None,
        from_date: datetime | None,
        to_date: datetime | None,
        page: int,
        page_size: int,
    ) -> tuple[list[AuditLog], int]:
        stmt = select(AuditLog)
        count_stmt = select(func.count()).select_from(AuditLog)
        if org_id:
            stmt = stmt.where(AuditLog.organization_id == org_id)
            count_stmt = count_stmt.where(AuditLog.organization_id == org_id)
        if event_category:
            stmt = stmt.where(AuditLog.event_category == event_category)
            count_stmt = count_stmt.where(AuditLog.event_category == event_category)
        if event_type:
            stmt = stmt.where(AuditLog.event_type == event_type)
            count_stmt = count_stmt.where(AuditLog.event_type == event_type)
        if outcome:
            stmt = stmt.where(AuditLog.outcome == outcome)
            count_stmt = count_stmt.where(AuditLog.outcome == outcome)
        if from_date:
            stmt = stmt.where(AuditLog.created_at >= from_date)
            count_stmt = count_stmt.where(AuditLog.created_at >= from_date)
        if to_date:
            stmt = stmt.where(AuditLog.created_at <= to_date)
            count_stmt = count_stmt.where(AuditLog.created_at <= to_date)
        total = self.db.scalar(count_stmt) or 0
        rows = list(
            self.db.scalars(
                stmt.order_by(AuditLog.created_at.desc())
                .offset((page - 1) * page_size)
                .limit(page_size)
            )
        )
        return rows, total

    def get_stats(self, window_minutes: int) -> dict[str, Any]:
        cutoff = datetime.now(timezone.utc) - timedelta(minutes=window_minutes)
        rows = self.db.execute(
            select(AuditLog.outcome, func.count())
            .where(AuditLog.created_at >= cutoff)
            .group_by(AuditLog.outcome)
        ).all()
        return {
            "window_minutes": window_minutes,
            "by_outcome": {outcome: count for outcome, count in rows},
        }
