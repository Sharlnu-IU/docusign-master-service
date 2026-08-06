from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.auth.hmac import AuthContext, hmac_auth_required
from app.clients.docusign_auth import DocuSignAuthClient
from app.db.session import get_db
from app.schemas import DocuSignCredentials
from app.services.audit_service import AuditService

router = APIRouter(tags=["credentials"])


@router.post("/validate-credentials")
def validate_credentials(
    request: DocuSignCredentials,
    db: Session = Depends(get_db),
    auth: AuthContext | None = Depends(hmac_auth_required),
):
    try:
        result = DocuSignAuthClient().validate_credentials(request)
        AuditService(db).write_audit(
            "credentials",
            "validate",
            outcome="success",
            actor_client_id=auth.client_id if auth else None,
        )
        return result
    except Exception as exc:  # noqa: BLE001
        AuditService(db).write_audit(
            "credentials",
            "validate",
            outcome="failure",
            error_detail=str(exc),
            actor_client_id=auth.client_id if auth else None,
        )
        raise HTTPException(status_code=400, detail=f"Credential validation failed: {exc}") from exc
