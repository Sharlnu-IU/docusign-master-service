# Progress Log

Living record of what was built and verified. Update at the end of each phase.

## 2026-08-05 — Setup (pre-code)

- GitHub repo created and cloned
- DESIGN.md present
- DocuSign developer account, Integration Key, RSA, JWT consent completed
- Secrets stored safely (not in git)
- Project contact notified
- Local Python + Docker available

## 2026-08-05 — Context folder

- Created `context/` knowledge base (overview, architecture, stack, setup, data model, API, progress, decisions)

## 2026-08-05 — Implementation (Phases 0–6)

- Scaffolded FastAPI app, requirements, Docker Compose, Dockerfile, `.env.example`
- Postgres models + Alembic `0001_initial`; `/api/health`, `/api/stats`
- DocuSign JWT auth client + `/api/validate-credentials`
- Extraction with pagination, rate-limit handling, checkpoints, scan API
- Normalizers + normalization API + Parquet output
- MinIO upload, DLQ, audit, HMAC auth, maintenance endpoints
- Unit tests, README, WRITEUP

## Verification

- Run `pytest -q` locally after `pip install -r requirements.txt`
- Run Compose + validate-credentials against demo account for live auth check
