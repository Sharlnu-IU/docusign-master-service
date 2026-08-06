from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


class DocuSignCredentials(BaseModel):
    integration_key: str
    user_id: str
    private_key: Optional[str] = None
    private_key_path: Optional[str] = None
    account_id: Optional[str] = None
    auth_server: Optional[str] = None


class ScanStartRequest(BaseModel):
    organization_id: str
    date_range_from: datetime
    date_range_to: datetime
    credentials: Optional[DocuSignCredentials] = None
    page_size: Optional[int] = None
    include_templates: bool = True


class ScanStatusResponse(BaseModel):
    scan_id: str
    organization_id: str
    status: str
    date_range_from: Optional[datetime] = None
    date_range_to: Optional[datetime] = None
    entity_record_counts: dict[str, Any] = Field(default_factory=dict)
    error_message: Optional[str] = None
    last_heartbeat: Optional[datetime] = None
    created_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    normalized_at: Optional[datetime] = None
    minio_uploaded_at: Optional[datetime] = None
    duration_seconds: Optional[float] = None
    checkpoint: Optional[dict[str, Any]] = None


class NormalizeRequest(BaseModel):
    format: str = "parquet"
    save_to_disk: bool = True
    upload_to_minio: bool = True


class HealthResponse(BaseModel):
    status: str
    database: str
    minio: str
    version: str


class MessageResponse(BaseModel):
    message: str
    scan_id: Optional[str] = None
    details: Optional[dict[str, Any]] = None
