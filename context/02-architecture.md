# Architecture

## High-level flow

```
Coordinator (HMAC-signed HTTP)
        │
        ▼
DocuSign Master Service (FastAPI)
        │
        ├── Auth: DocuSign OAuth JWT Grant + userinfo (base API URL)
        ├── Fetch: eSignature REST API v2.1 (paginated envelopes → details → templates)
        ├── Rate limiting: honor 429 Retry-After
        ├── Checkpointing: last position / envelope detail progress in Postgres
        ├── Normalization: flatten to relational tables → Parquet
        └── Publish: MinIO under org + processing_date keys
```

## Job state machine

```
PENDING
  → FETCHING_ENVELOPES
  → FETCHING_DETAILS
  → NORMALIZING
  → UPLOADING_TO_MINIO
  → COMPLETED

Side states: FAILED | CANCELLED | CRASHED
```

- Heartbeat updates while work runs; stale heartbeats → `CRASHED`
- Resume reloads the latest checkpoint and continues

## Components

| Component | Role |
|-----------|------|
| `JobService` | Job CRUD, status, heartbeat, checkpoints |
| `DocuSignAuthClient` | JWT token + account base URL |
| `DocuSignAPIClient` | Paginated DocuSign API calls |
| `ExtractionService` | Background scan orchestration |
| `NormalizationService` | Flatten + save tables |
| `MinIOClient` | Upload Parquet |
| `AuditService` | Auth / ops audit log |
| Resilience (`retry`, `rate_limiter`, `dlq`) | Transient failures & exhausted calls |

## MinIO object layout

```
docusign/{table_name}/glynac_organization_id={org_id}/processing_date={date}/{table}.parquet
```

## Background work

Jobs run as **in-process FastAPI background tasks** (no Redis/Celery). Matches DESIGN: no message queues.
