from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd
from sqlalchemy.orm import Session

from app.clients.minio_client import MinIOClient
from app.config import get_settings
from app.db.models import JobStatus
from app.normalizers import (
    SUPPORTED_OBJECTS,
    DocumentNormalizer,
    EnvelopeNormalizer,
    RecipientNormalizer,
    TemplateNormalizer,
)
from app.services.job_service import JobService

logger = logging.getLogger(__name__)


class NormalizationService:
    def __init__(self, db: Session):
        self.db = db
        self.jobs = JobService(db)
        self.settings = get_settings()

    def list_normalized_tables(self, scan_id: str) -> list[dict[str, Any]]:
        out_dir = Path(self.settings.scan_data_dir) / scan_id / "normalized"
        if not out_dir.exists():
            return []
        files = []
        for path in sorted(out_dir.iterdir()):
            if path.is_file():
                files.append({"name": path.name, "path": str(path), "size": path.stat().st_size})
        return files

    def get_supported_objects(self) -> dict[str, Any]:
        return SUPPORTED_OBJECTS

    def normalize_scan(
        self,
        scan_id: str,
        output_format: str = "parquet",
        save_to_disk: bool = True,
        upload_to_minio: bool = True,
    ) -> dict[str, Any]:
        job = self.jobs.get_job(scan_id)
        if not job:
            raise LookupError(scan_id)

        self.jobs.update_job_status(scan_id, JobStatus.NORMALIZING)
        raw_dir = Path(self.settings.scan_data_dir) / scan_id / "raw"
        out_dir = Path(self.settings.scan_data_dir) / scan_id / "normalized"
        out_dir.mkdir(parents=True, exist_ok=True)

        def _load(name: str) -> list[dict[str, Any]]:
            path = raw_dir / name
            if not path.exists():
                return []
            return json.loads(path.read_text(encoding="utf-8"))

        envelopes = _load("envelopes.json")
        recipients = _load("recipients.json")
        documents = _load("documents.json")
        templates = _load("templates.json")

        tables: dict[str, list[dict[str, Any]]] = {}
        tables.update(EnvelopeNormalizer().normalize(envelopes))
        tables.update(RecipientNormalizer().normalize(recipients))
        tables.update(DocumentNormalizer().normalize(documents))
        tables.update(TemplateNormalizer().normalize(templates))

        saved_paths: dict[str, Path] = {}
        if save_to_disk:
            for table_name, rows in tables.items():
                df = pd.DataFrame(rows)
                if output_format.lower() == "json":
                    path = out_dir / f"{table_name}.json"
                    path.write_text(json.dumps(rows, default=str), encoding="utf-8")
                else:
                    path = out_dir / f"{table_name}.parquet"
                    df.to_parquet(path, index=False)
                saved_paths[table_name] = path

        stats = {k: len(v) for k, v in tables.items()}
        job.entity_record_counts = {**(job.entity_record_counts or {}), "normalized": stats}
        job.normalized_at = datetime.now(timezone.utc)
        self.db.commit()

        uploaded: list[str] = []
        if upload_to_minio and saved_paths:
            self.jobs.update_job_status(scan_id, JobStatus.UPLOADING_TO_MINIO)
            processing_date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
            client = MinIOClient(self.settings)
            parquet_tables = [
                (name, path)
                for name, path in saved_paths.items()
                if path.suffix == ".parquet"
            ]
            if not parquet_tables and output_format.lower() == "json":
                # Convert JSON saves to parquet for MinIO path convention
                for name, rows in tables.items():
                    path = out_dir / f"{name}.parquet"
                    pd.DataFrame(rows).to_parquet(path, index=False)
                    parquet_tables.append((name, path))
            uploaded = client.upload_normalized_data(
                scan_id=scan_id,
                organization_id=job.organization_id,
                processing_date=processing_date,
                tables=parquet_tables,
            )
            job = self.jobs.get_job(scan_id)
            if job:
                job.minio_uploaded_at = datetime.now(timezone.utc)
                self.db.commit()

        self.jobs.complete_job(scan_id, stats={"normalized": stats, "minio_keys": uploaded})
        return {
            "scan_id": scan_id,
            "tables": stats,
            "files": [str(p) for p in saved_paths.values()],
            "minio_keys": uploaded,
        }
