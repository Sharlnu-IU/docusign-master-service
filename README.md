# DocuSign Master Service

On-demand DocuSign data extraction service. The Coordinator calls this API to start scans; the service authenticates to DocuSign (JWT), pages through envelopes/recipients/documents/templates (with rate-limit handling and checkpoints), normalizes to flat tables, and uploads Parquet files to MinIO.

See [`DESIGN.md`](DESIGN.md) for full requirements and [`context/`](context/) for working project memory.

## Requirements

- Python 3.11+
- Docker / Docker Compose (Postgres + MinIO)
- DocuSign developer account with Integration Key, User ID, RSA private key, and JWT consent granted

## Quick start

### 1. Clone and configure

```bash
cp .env.example .env
mkdir -p secrets
# Place your DocuSign RSA private key at secrets/private.key
# Fill DOCUSIGN_INTEGRATION_KEY, DOCUSIGN_USER_ID (and optional DOCUSIGN_ACCOUNT_ID) in .env
```

### 2. Start infrastructure

```bash
docker compose up -d postgres minio
```

### 3. Install and run the API

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head   # optional; app also create_all on startup in dev
uvicorn app.main:app --reload --port 8000
```

Or run everything via Compose (after `.env` and `secrets/private.key` exist):

```bash
docker compose up --build
```

### 4. Smoke checks

```bash
curl http://localhost:8000/api/health
curl http://localhost:8000/api/stats
```

Validate DocuSign credentials (HMAC disabled by default in `.env.example`):

```bash
curl -X POST http://localhost:8000/api/validate-credentials \
  -H "Content-Type: application/json" \
  -d "{\"integration_key\":\"YOUR_IK\",\"user_id\":\"YOUR_USER_ID\",\"private_key_path\":\"secrets/private.key\"}"
```

Start a scan:

```bash
curl -X POST "http://localhost:8000/api/scan/start?auto_normalize=true" \
  -H "Content-Type: application/json" \
  -d "{\"organization_id\":\"demo-org\",\"date_range_from\":\"2024-01-01T00:00:00Z\",\"date_range_to\":\"2024-12-31T23:59:59Z\"}"
```

## Configuration

| Variable | Purpose |
|----------|---------|
| `DATABASE_URL` | Postgres SQLAlchemy URL |
| `DOCUSIGN_*` | Integration key, user id, private key path, auth server |
| `MINIO_*` | Object storage endpoint and bucket |
| `HMAC_ENABLED` | Require Coordinator HMAC signatures when `true` |
| `HMAC_SECRET_KEY_CORE` / `HMAC_SECRET_KEY_ENGINEER` | Dual-key HMAC secrets |
| `SCAN_DATA_DIR` | Local raw + normalized file storage |

Never commit `.env` or `secrets/private.key`.

## API surface

| Method | Path |
|--------|------|
| GET | `/api/health` |
| GET | `/api/stats` |
| POST | `/api/validate-credentials` |
| POST | `/api/scan/start` |
| GET | `/api/scan/{id}/status` |
| POST | `/api/scan/{id}/cancel` |
| POST | `/api/scan/{id}/resume` |
| GET | `/api/scan/list` |
| GET | `/api/scan/statistics` |
| DELETE | `/api/scan/{id}/remove` |
| POST | `/api/normalization/{id}/normalize` |
| GET | `/api/normalization/{id}/tables` |
| GET | `/api/normalization/supported-objects` |
| POST | `/api/maintenance/cleanup` |
| POST | `/api/maintenance/detect-crashed` |
| GET | `/api/audit/logs` |
| GET | `/api/audit/stats` |

HMAC headers (when enabled): `X-DS-Signature`, `X-DS-Timestamp`, `X-DS-Client-ID`, `X-DS-Nonce`.

## Tests

```bash
pytest -q
```

## Project layout

```
app/           FastAPI app, clients, services, normalizers
alembic/       DB migrations
context/       Project knowledge base (no secrets)
tests/         Unit tests
docker-compose.yml
DESIGN.md
WRITEUP.md
```

## License

See [LICENSE](LICENSE).
