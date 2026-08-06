from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.auth.hmac import AuthContext, hmac_auth_required
from app.db.session import get_db
from app.schemas import NormalizeRequest
from app.services.normalization_service import NormalizationService

router = APIRouter(prefix="/normalization", tags=["normalization"])


@router.post("/{scan_id}/normalize")
def normalize_scan(
    scan_id: str,
    body: NormalizeRequest | None = None,
    db: Session = Depends(get_db),
    auth: AuthContext | None = Depends(hmac_auth_required),
):
    req = body or NormalizeRequest()
    try:
        return NormalizationService(db).normalize_scan(
            scan_id,
            output_format=req.format,
            save_to_disk=req.save_to_disk,
            upload_to_minio=req.upload_to_minio,
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail="Scan not found") from exc


@router.get("/{scan_id}/tables")
def list_normalized_tables(
    scan_id: str,
    db: Session = Depends(get_db),
    auth: AuthContext | None = Depends(hmac_auth_required),
):
    return {"scan_id": scan_id, "tables": NormalizationService(db).list_normalized_tables(scan_id)}


@router.get("/supported-objects")
def get_supported_objects(
    db: Session = Depends(get_db),
    auth: AuthContext | None = Depends(hmac_auth_required),
):
    return NormalizationService(db).get_supported_objects()
