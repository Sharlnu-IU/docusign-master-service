from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.auth.hmac import AuthContext, hmac_auth_required
from app.db.session import SessionLocal, get_db
from app.schemas import MessageResponse, ScanStartRequest, ScanStatusResponse
from app.services.audit_service import AuditService
from app.services.extraction_service import ExtractionService
from app.services.normalization_service import NormalizationService
from app.utils.helpers import build_pagination_info

router = APIRouter(prefix="/scan", tags=["scan"])


def _run_scan_pipeline(scan_id: str, credentials, auto_normalize: bool) -> None:
    session = SessionLocal()
    try:
        ExtractionService(session).execute_scan(scan_id, credentials=credentials)
        if auto_normalize:
            NormalizationService(session).normalize_scan(scan_id)
    finally:
        session.close()


@router.post("/start", status_code=202)
def start_scan(
    request: ScanStartRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    auth: AuthContext | None = Depends(hmac_auth_required),
    auto_normalize: bool = Query(default=True),
):
    result = ExtractionService(db).start_scan(request)
    scan_id = result["scan_id"]
    background_tasks.add_task(_run_scan_pipeline, scan_id, request.credentials, auto_normalize)
    AuditService(db).write_audit(
        "scan",
        "start",
        organization_id=request.organization_id,
        actor_client_id=auth.client_id if auth else None,
        actor_role=auth.role if auth else None,
        resource_id=scan_id,
        extra_metadata={"auto_normalize": auto_normalize},
    )
    return {"scan_id": scan_id, "status": "PENDING", "message": "Scan started"}


@router.get("/list")
def list_scans(
    organization_id: str | None = None,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: Session = Depends(get_db),
    auth: AuthContext | None = Depends(hmac_auth_required),
):
    items, total = ExtractionService(db).list_scans(organization_id, page, page_size)
    return {"items": items, "pagination": build_pagination_info(page, page_size, total)}


@router.get("/statistics")
def get_scan_statistics(
    db: Session = Depends(get_db),
    auth: AuthContext | None = Depends(hmac_auth_required),
):
    return ExtractionService(db).get_scan_statistics()


@router.get("/{scan_id}/status", response_model=ScanStatusResponse)
def get_scan_status(
    scan_id: str,
    db: Session = Depends(get_db),
    auth: AuthContext | None = Depends(hmac_auth_required),
):
    try:
        return ExtractionService(db).get_scan_status(scan_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail="Scan not found") from exc


@router.post("/{scan_id}/cancel")
def cancel_scan(
    scan_id: str,
    db: Session = Depends(get_db),
    auth: AuthContext | None = Depends(hmac_auth_required),
):
    try:
        return ExtractionService(db).cancel_scan(scan_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail="Scan not found") from exc


@router.post("/{scan_id}/resume", status_code=202)
def resume_scan(
    scan_id: str,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    auth: AuthContext | None = Depends(hmac_auth_required),
    auto_normalize: bool = Query(default=True),
):
    try:
        data = ExtractionService(db).resume_scan(scan_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail="Scan not found") from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    background_tasks.add_task(_run_scan_pipeline, scan_id, None, auto_normalize)
    return {"scan_id": scan_id, "status": data["status"], "message": "Resume started"}


@router.delete("/{scan_id}/remove", response_model=MessageResponse)
def remove_scan(
    scan_id: str,
    db: Session = Depends(get_db),
    auth: AuthContext | None = Depends(hmac_auth_required),
):
    try:
        ExtractionService(db).remove_scan(scan_id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail="Scan not found") from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return MessageResponse(message="Scan removed", scan_id=scan_id)
