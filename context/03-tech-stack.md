# Tech Stack

## Required

| Layer | Choice |
|-------|--------|
| Language | Python 3.11+ |
| API | FastAPI + Uvicorn |
| DB | PostgreSQL + SQLAlchemy + Alembic |
| Object storage | MinIO (S3-compatible) |
| Packaging | Docker + Docker Compose |
| Auth to DocuSign | JWT Grant (PyJWT + cryptography) |
| HTTP client | httpx |
| Tabular output | PyArrow / Parquet |

## Key Python packages

- `fastapi`, `uvicorn[standard]`
- `pydantic`, `pydantic-settings`
- `sqlalchemy`, `psycopg[binary]`, `alembic`
- `httpx`, `PyJWT`, `cryptography`
- `minio`, `pyarrow`, `pandas`
- `pytest`, `pytest-asyncio`, `httpx` (tests)

## Explicitly out of stack

- Message queues (Redis/Rabbit/Kafka)
- Nomad / Vault deploy configs (env-based secrets for this build)
