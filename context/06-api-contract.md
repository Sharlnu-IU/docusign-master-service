# API Contract

Base prefix: `/api`

## Public (no HMAC)

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/api/health` | Liveness/readiness (DB + MinIO) |
| GET | `/api/stats` | Lightweight service counters |

## Credentials

| Method | Path | Purpose |
|--------|------|---------|
| POST | `/api/validate-credentials` | JWT + userinfo check without creating a job |

## Scan (`/api/scan`)

| Method | Path | Purpose |
|--------|------|---------|
| POST | `/scan/start` | Create job, start background fetch, 202 |
| GET | `/scan/{scan_id}/status` | Status + progress |
| POST | `/scan/{scan_id}/cancel` | Cancel |
| POST | `/scan/{scan_id}/resume` | Resume from checkpoint |
| GET | `/scan/list` | Paginated list |
| GET | `/scan/statistics` | Counts by status |
| DELETE | `/scan/{scan_id}/remove` | Delete job + local files |

## Normalization (`/api/normalization`)

| Method | Path | Purpose |
|--------|------|---------|
| POST | `/normalization/{scan_id}/normalize` | Normalize → save → optional MinIO |
| GET | `/normalization/{scan_id}/tables` | List normalized files |
| GET | `/normalization/supported-objects` | Catalog |

## Maintenance (`/api/maintenance`)

| Method | Path | Purpose |
|--------|------|---------|
| POST | `/maintenance/cleanup` | Delete old scans |
| POST | `/maintenance/detect-crashed` | Stale heartbeat → CRASHED |

## Audit (`/api/audit`)

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/audit/logs` | Paginated audit query |
| GET | `/audit/stats` | Rolling-window aggregates |

## HMAC (protected routes)

Headers:

- `X-DS-Signature`
- `X-DS-Timestamp`
- `X-DS-Client-ID`
- `X-DS-Nonce`

Canonical string:

```
METHOD\nPATH\nTIMESTAMP\nNONCE\nSHA256(BODY)
```

Signed with HMAC-SHA256. Dual keys: Coordinator (full) and Engineer (GET-only).
