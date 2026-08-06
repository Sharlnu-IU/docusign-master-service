# Data Model

## Postgres tables

### `jobs`

One extraction run for one account/org.

| Column | Notes |
|--------|-------|
| `id` / `scan_id` | Unique run id |
| `organization_id` | Caller org id |
| `status` | Job state machine value |
| `date_range_from`, `date_range_to` | Envelope query window |
| `entity_record_counts` | JSON per-object counts |
| `normalized_at`, `minio_uploaded_at` | Stage timestamps |
| `last_heartbeat` | Crash detection |
| `error_message` | Failure reason |
| `request_config` | Non-secret run config JSON |
| `created_at`, `updated_at`, `completed_at` | Timing |

Credentials are **not** persisted in plain form on the job row.

### `job_checkpoints`

| Column | Notes |
|--------|-------|
| `job_id` | FK → jobs |
| `stage` | `envelopes` / `details` / `templates` |
| `cursor_position` | DocuSign `start_position` or envelope index marker |
| `records_processed` | Count |
| `extra` | Optional JSON (e.g. completed envelope ids) |
| `last_updated_at` | |

### `audit_logs`

HMAC and operational events: category, type, actor, org, endpoint, outcome, severity, metadata, timestamps.

### `failed_external_calls` (DLQ)

Exhausted DocuSign/MinIO calls: target, operation, scrubbed payload, attempts, last_error, status, org/scan ids.

## DocuSign objects → output tables

| Source | Output table(s) |
|--------|-----------------|
| Envelope list + detail | `envelopes` |
| Recipients per envelope | `recipients` |
| Documents list per envelope | `documents` |
| Templates list | `templates` |

Raw fetch pages are stored under a local scan data directory before normalization.
