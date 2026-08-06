from __future__ import annotations

import hashlib
import hmac
import logging
import time
from dataclasses import dataclass
from typing import Optional

from fastapi import Depends, Header, HTTPException, Request, status

from app.config import Settings, get_settings

logger = logging.getLogger(__name__)

# In-memory nonce store for replay protection (process-local)
_seen_nonces: dict[str, float] = {}


@dataclass
class AuthContext:
    client_id: str
    role: str


def _canonical_string(method: str, path: str, timestamp: str, nonce: str, body: bytes) -> str:
    body_hash = hashlib.sha256(body).hexdigest()
    return f"{method.upper()}\n{path}\n{timestamp}\n{nonce}\n{body_hash}"


def _cleanup_nonces(now: float, max_age: int) -> None:
    expired = [k for k, ts in _seen_nonces.items() if now - ts > max_age]
    for k in expired:
        _seen_nonces.pop(k, None)


def _secret_for_role(settings: Settings, role: str) -> str:
    if role == "core":
        return settings.hmac_secret_key_core
    if role == "engineer":
        return settings.hmac_secret_key_engineer
    raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Unknown client role")


async def hmac_auth_required(
    request: Request,
    x_ds_signature: Optional[str] = Header(default=None, alias="X-DS-Signature"),
    x_ds_timestamp: Optional[str] = Header(default=None, alias="X-DS-Timestamp"),
    x_ds_client_id: Optional[str] = Header(default=None, alias="X-DS-Client-ID"),
    x_ds_nonce: Optional[str] = Header(default=None, alias="X-DS-Nonce"),
    settings: Settings = Depends(get_settings),
) -> AuthContext | None:
    if not settings.hmac_enabled:
        return AuthContext(client_id="local", role="core")

    if not all([x_ds_signature, x_ds_timestamp, x_ds_client_id, x_ds_nonce]):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing HMAC headers")

    assert x_ds_signature and x_ds_timestamp and x_ds_client_id and x_ds_nonce

    clients = settings.hmac_clients
    role = clients.get(x_ds_client_id)
    if not role:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Unknown client id")

    try:
        ts = int(x_ds_timestamp)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid timestamp") from exc

    now = int(time.time())
    if abs(now - ts) > settings.hmac_signature_max_age:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Expired timestamp")

    _cleanup_nonces(float(now), settings.hmac_signature_max_age)
    nonce_key = f"{x_ds_client_id}:{x_ds_nonce}"
    if nonce_key in _seen_nonces:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Replay detected")

    body = await request.body()
    path = request.url.path
    canonical = _canonical_string(request.method, path, x_ds_timestamp, x_ds_nonce, body)
    secret = _secret_for_role(settings, role)
    expected = hmac.new(secret.encode("utf-8"), canonical.encode("utf-8"), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected, x_ds_signature):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid signature")

    if role == "engineer" and request.method.upper() not in {"GET", "HEAD", "OPTIONS"}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Engineer key is read-only")

    _seen_nonces[nonce_key] = float(now)
    return AuthContext(client_id=x_ds_client_id, role=role)


def build_signature(
    method: str,
    path: str,
    timestamp: str,
    nonce: str,
    body: bytes,
    secret: str,
) -> str:
    canonical = _canonical_string(method, path, timestamp, nonce, body)
    return hmac.new(secret.encode("utf-8"), canonical.encode("utf-8"), hashlib.sha256).hexdigest()
