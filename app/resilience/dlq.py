from __future__ import annotations

import json
import logging
from typing import Any

from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.models import FailedExternalCall

logger = logging.getLogger(__name__)

SENSITIVE_KEYS = {
    "password",
    "private_key",
    "privateKey",
    "access_token",
    "accessToken",
    "secret",
    "authorization",
    "hmac",
    "api_key",
}


def scrub_payload(payload: Any) -> Any:
    if isinstance(payload, dict):
        out: dict[str, Any] = {}
        for k, v in payload.items():
            if k.lower() in SENSITIVE_KEYS or any(s in k.lower() for s in ("secret", "token", "password", "key")):
                out[k] = "***REDACTED***"
            else:
                out[k] = scrub_payload(v)
        return out
    if isinstance(payload, list):
        return [scrub_payload(x) for x in payload]
    return payload


def write_to_dlq(
    db: Session,
    *,
    target_service: str,
    operation: str,
    payload: Any,
    attempts: int,
    error: str,
    organization_id: str | None = None,
    scan_id: str | None = None,
) -> None:
    try:
        settings = get_settings()
        scrubbed = scrub_payload(payload)
        raw = json.dumps(scrubbed, default=str)
        if len(raw.encode("utf-8")) > settings.dlq_payload_max_bytes:
            scrubbed = {"_truncated": True, "preview": raw[: settings.dlq_payload_max_bytes // 2]}
        row = FailedExternalCall(
            target_service=target_service,
            operation=operation,
            organization_id=organization_id,
            scan_id=scan_id,
            payload=scrubbed if isinstance(scrubbed, dict) else {"data": scrubbed},
            attempts=attempts,
            last_error=str(error)[:4000],
            status="open",
        )
        db.add(row)
        db.commit()
    except Exception:  # noqa: BLE001
        logger.exception("Failed to write DLQ entry")
        try:
            db.rollback()
        except Exception:  # noqa: BLE001
            pass
