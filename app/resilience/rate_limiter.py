from __future__ import annotations

import logging
import time
from typing import Any

import httpx

from app.config import get_settings

logger = logging.getLogger(__name__)


class RateLimitError(Exception):
    def __init__(self, retry_after: float, message: str = "rate limited"):
        self.retry_after = retry_after
        super().__init__(message)


def handle_rate_limit_response(response: httpx.Response) -> None:
    """If 429, sleep for Retry-After (or default) then raise RateLimitError to signal retry."""
    if response.status_code != 429:
        return
    settings = get_settings()
    retry_after_header = response.headers.get("Retry-After")
    if retry_after_header:
        try:
            retry_after = float(retry_after_header)
        except ValueError:
            retry_after = float(settings.docusign_default_retry_after_seconds)
    else:
        retry_after = float(settings.docusign_default_retry_after_seconds)
    logger.warning("DocuSign rate limit hit; sleeping %.1fs", retry_after)
    time.sleep(retry_after)
    raise RateLimitError(retry_after)


def with_rate_limit_retries(fn, *, max_retries: int | None = None, op_label: str = "docusign") -> Any:
    settings = get_settings()
    attempts = max_retries if max_retries is not None else settings.docusign_max_retries_on_429
    last_exc: Exception | None = None
    for attempt in range(attempts + 1):
        try:
            return fn()
        except RateLimitError as exc:
            last_exc = exc
            logger.info("%s rate-limited attempt %s/%s", op_label, attempt + 1, attempts)
            continue
    raise RuntimeError(f"{op_label} exceeded rate-limit retries") from last_exc
