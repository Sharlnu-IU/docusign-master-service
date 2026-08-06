# Decisions (ADRs)

## ADR-001: JWT Grant for DocuSign auth

**Decision:** Use JWT Grant (server-to-server) with RSA private key, not interactive Authorization Code Grant for the extraction worker.

**Why:** Coordinator-driven service; no end-user present at fetch time. Matches DESIGN §10.1.

## ADR-002: In-process background jobs

**Decision:** Run scans with FastAPI `BackgroundTasks` / asyncio tasks; no Celery/Redis.

**Why:** DESIGN forbids extra queue infrastructure; scope stays small.

## ADR-003: Parquet to MinIO

**Decision:** Normalized tables uploaded as Parquet; path includes `glynac_organization_id` and `processing_date`.

**Why:** Specified in DESIGN §10.4 MinIOClient.

## ADR-004: Context folder without secrets

**Decision:** Commit `context/` markdown for agent/human memory; never put credentials or private keys there.

**Why:** Durable project memory without leaking sandbox credentials.

## ADR-005: Skip Nomad/Vault in this build

**Decision:** Document env-based configuration; omit Nomad jobspecs and Vault templates.

**Why:** Local/dev submission focus; DESIGN §10.9 is production-oriented beyond current scope.

## ADR-006: HMAC dual-key scheme

**Decision:** Coordinator key (full methods) + Engineer key (GET-only); FastAPI dependency on protected routers.

**Why:** DESIGN §10.6.
