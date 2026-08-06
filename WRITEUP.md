# Build write-up — DocuSign Master Service

## What was built

A FastAPI service that:

1. Authenticates to DocuSign via JWT Grant and resolves the account base URI via userinfo
2. Runs Coordinator-triggered scan jobs with Postgres-backed status, heartbeats, and checkpoints
3. Pages envelopes (date-filtered), then recipients/documents per envelope, then templates
4. Honors DocuSign `429` / `Retry-After` separately from generic retries; exhausted calls go to a DLQ table
5. Normalizes raw JSON into `envelopes`, `recipients`, `documents`, `templates` tables (Parquet/JSON)
6. Uploads Parquet to MinIO under `docusign/{table}/glynac_organization_id=.../processing_date=.../`
7. Protects APIs with optional dual-key HMAC (`HMAC_ENABLED`)
8. Exposes maintenance (cleanup, crash detect) and audit log endpoints

## What was tested / confirmed

- Unit tests for normalizers, HMAC canonical signing, DLQ scrubbing, retry classification, and utils (`pytest`)
- App imports and route registration via `scripts/smoke_import.py`
- Schema creation via SQLAlchemy `create_all` on startup and Alembic `0001_initial` migration

## How to verify end-to-end with your sandbox

1. Place RSA key at `secrets/private.key` and fill `.env`
2. `docker compose up -d postgres minio`
3. Run `uvicorn app.main:app --reload`
4. `POST /api/validate-credentials` — expect `valid: true` and a `base_uri`
5. `POST /api/scan/start` with a date range that has envelopes
6. Poll `GET /api/scan/{id}/status` until `COMPLETED`
7. Confirm Parquet objects in MinIO console (`localhost:9001`)

## Incomplete / deferred

- Nomad / Vault production deploy templates (intentionally out of scope; env-based secrets used instead)
- Live DocuSign + MinIO integration tests in CI (require secrets; run locally)
- Process-local HMAC nonce store is not shared across multiple app replicas (fine for single-instance deploy)

## Notes

Credentials are never stored in plaintext on job rows. Prefer env / `private_key_path` over embedding private keys in scan requests.
