from __future__ import annotations

import logging
from pathlib import Path
from typing import Iterable

from minio import Minio
from minio.error import S3Error

from app.config import Settings, get_settings
from app.resilience.retry import retry_call

logger = logging.getLogger(__name__)


class MinIOClient:
    def __init__(self, settings: Settings | None = None):
        self.settings = settings or get_settings()
        self._client = Minio(
            self.settings.minio_endpoint,
            access_key=self.settings.minio_access_key,
            secret_key=self.settings.minio_secret_key,
            secure=self.settings.minio_secure,
        )

    def ensure_bucket_exists(self) -> None:
        def _do() -> None:
            if not self._client.bucket_exists(self.settings.minio_bucket):
                self._client.make_bucket(self.settings.minio_bucket)

        retry_call(_do, op_label="minio_ensure_bucket")

    def upload_file(self, local_path: str | Path, object_key: str) -> str:
        local_path = Path(local_path)

        def _do() -> str:
            self.ensure_bucket_exists()
            self._client.fput_object(
                self.settings.minio_bucket,
                object_key,
                str(local_path),
            )
            return object_key

        return retry_call(_do, op_label="minio_upload_file")

    def upload_normalized_data(
        self,
        scan_id: str,
        organization_id: str,
        processing_date: str,
        tables: Iterable[tuple[str, Path]],
    ) -> list[str]:
        keys: list[str] = []
        for table_name, path in tables:
            object_key = (
                f"docusign/{table_name}/glynac_organization_id={organization_id}/"
                f"processing_date={processing_date}/{table_name}.parquet"
            )
            keys.append(self.upload_file(path, object_key))
            logger.info("Uploaded %s for scan %s", object_key, scan_id)
        return keys

    def ping(self) -> bool:
        try:
            self._client.list_buckets()
            return True
        except S3Error:
            return False
        except Exception:  # noqa: BLE001
            return False
