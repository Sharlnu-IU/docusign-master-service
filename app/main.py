from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI

from app import __version__
from app.api import audit, credentials, health, maintenance, normalization, scan
from app.config import get_settings
from app.db.models import Base
from app.db.session import engine

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    if settings.app_env in {"staging", "production"}:
        settings.validate_production_ready()
    Path(settings.scan_data_dir).mkdir(parents=True, exist_ok=True)
    # Create tables if migrations have not been applied yet (dev convenience).
    Base.metadata.create_all(bind=engine)
    logger.info("DocuSign Master Service %s starting (env=%s)", __version__, settings.app_env)
    yield


app = FastAPI(
    title="DocuSign Master Service",
    version=__version__,
    description="On-demand DocuSign extraction, normalization, and MinIO publish",
    lifespan=lifespan,
)

app.include_router(health.router, prefix="/api")
app.include_router(credentials.router, prefix="/api")
app.include_router(scan.router, prefix="/api")
app.include_router(normalization.router, prefix="/api")
app.include_router(maintenance.router, prefix="/api")
app.include_router(audit.router, prefix="/api")
