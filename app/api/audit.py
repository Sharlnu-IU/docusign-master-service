from __future__ import annotations

from datetime import datetime

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.auth.hmac import AuthContext, hmac_auth_required
from app.db.session import get_db
from app.services.audit_service import AuditService
from app.utils.helpers import build_pagination_info, deep_serialize

router = APIRouter(prefix="/audit", tags=["audit"])


@router.get("/logs")
def get_audit_logs(
    org_id: str | None = None,
    event_category: str | None = None,
    event_type: str | None = None,
    outcome: str | None = None,
    from_date: datetime | None = None,
    to_date: datetime | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    auth: AuthContext | None = Depends(hmac_auth_required),
):
    rows, total = AuditService(db).get_logs(
        org_id, event_category, event_type, outcome, from_date, to_date, page, page_size
    )
    items = [
        deep_serialize(
            {
                "id": r.id,
                "event_category": r.event_category,
                "event_type": r.event_type,
                "actor_client_id": r.actor_client_id,
                "actor_role": r.actor_role,
                "organization_id": r.organization_id,
                "outcome": r.outcome,
                "severity": r.severity,
                "endpoint": r.endpoint,
                "error_detail": r.error_detail,
                "extra_metadata": r.extra_metadata,
                "created_at": r.created_at,
            }
        )
        for r in rows
    ]
    return {"items": items, "pagination": build_pagination_info(page, page_size, total)}


@router.get("/stats")
def get_audit_stats(
    window_minutes: int = Query(60, ge=1),
    db: Session = Depends(get_db),
    auth: AuthContext | None = Depends(hmac_auth_required),
):
    return AuditService(db).get_stats(window_minutes)
