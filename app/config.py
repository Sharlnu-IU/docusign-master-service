from functools import lru_cache
from typing import Any

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = Field(default="development", alias="APP_ENV")
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")
    debug: bool = Field(default=False, alias="DEBUG")

    database_url: str = Field(
        default="postgresql+psycopg://docusign:docusign@localhost:5432/docusign_master",
        alias="DATABASE_URL",
    )
    db_pool_size: int = Field(default=5, alias="DB_POOL_SIZE")

    docusign_integration_key: str = Field(default="", alias="DOCUSIGN_INTEGRATION_KEY")
    docusign_user_id: str = Field(default="", alias="DOCUSIGN_USER_ID")
    docusign_account_id: str = Field(default="", alias="DOCUSIGN_ACCOUNT_ID")
    docusign_private_key_path: str = Field(
        default="./secrets/private.key", alias="DOCUSIGN_PRIVATE_KEY_PATH"
    )
    docusign_auth_server: str = Field(
        default="account-d.docusign.com", alias="DOCUSIGN_AUTH_SERVER"
    )
    docusign_default_page_size: int = Field(default=50, alias="DOCUSIGN_DEFAULT_PAGE_SIZE")
    docusign_max_retries_on_429: int = Field(default=10, alias="DOCUSIGN_MAX_RETRIES_ON_429")
    docusign_default_retry_after_seconds: int = Field(
        default=60, alias="DOCUSIGN_DEFAULT_RETRY_AFTER_SECONDS"
    )
    docusign_http_timeout_seconds: float = Field(
        default=60.0, alias="DOCUSIGN_HTTP_TIMEOUT_SECONDS"
    )

    minio_endpoint: str = Field(default="localhost:9000", alias="MINIO_ENDPOINT")
    minio_access_key: str = Field(default="minioadmin", alias="MINIO_ACCESS_KEY")
    minio_secret_key: str = Field(default="minioadmin", alias="MINIO_SECRET_KEY")
    minio_bucket: str = Field(default="docusign", alias="MINIO_BUCKET")
    minio_secure: bool = Field(default=False, alias="MINIO_SECURE")

    external_call_max_retries: int = Field(default=3, alias="EXTERNAL_CALL_MAX_RETRIES")
    external_call_retry_delays: str = Field(default="1,2,4", alias="EXTERNAL_CALL_RETRY_DELAYS")
    external_call_jitter: float = Field(default=0.2, alias="EXTERNAL_CALL_JITTER")
    dlq_payload_max_bytes: int = Field(default=65536, alias="DLQ_PAYLOAD_MAX_BYTES")

    hmac_enabled: bool = Field(default=False, alias="HMAC_ENABLED")
    hmac_secret_key_core: str = Field(default="", alias="HMAC_SECRET_KEY_CORE")
    hmac_secret_key_engineer: str = Field(default="", alias="HMAC_SECRET_KEY_ENGINEER")
    hmac_signature_max_age: int = Field(default=300, alias="HMAC_SIGNATURE_MAX_AGE")
    hmac_client_config: str = Field(
        default='{"coordinator":"core","engineer":"engineer"}',
        alias="HMAC_CLIENT_CONFIG",
    )

    scan_data_dir: str = Field(default="./scan_data", alias="SCAN_DATA_DIR")
    job_heartbeat_timeout_minutes: int = Field(
        default=15, alias="JOB_HEARTBEAT_TIMEOUT_MINUTES"
    )

    @field_validator("debug", "hmac_enabled", "minio_secure", mode="before")
    @classmethod
    def parse_bool(cls, v: Any) -> Any:
        if isinstance(v, str):
            return v.lower() in {"1", "true", "yes", "on"}
        return v

    @property
    def retry_delays(self) -> list[float]:
        return [float(x.strip()) for x in self.external_call_retry_delays.split(",") if x.strip()]

    @property
    def hmac_clients(self) -> dict[str, str]:
        import json

        raw = json.loads(self.hmac_client_config)
        mapping: dict[str, str] = {}
        for client_id, role in raw.items():
            mapping[client_id] = role
        return mapping

    def validate_production_ready(self) -> None:
        if self.app_env in {"staging", "production"}:
            if self.debug:
                raise ValueError("DEBUG must be false in staging/production")
            if not self.hmac_enabled:
                raise ValueError("HMAC must be enabled in staging/production")
            placeholders = {"", "change-me-coordinator-secret", "change-me-engineer-secret"}
            if self.hmac_secret_key_core in placeholders:
                raise ValueError("HMAC_SECRET_KEY_CORE is a placeholder")


@lru_cache
def get_settings() -> Settings:
    return Settings()
