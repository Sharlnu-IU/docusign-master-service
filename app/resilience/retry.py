from __future__ import annotations

import logging
import random
import time
from collections.abc import Callable
from typing import Any, TypeVar

import httpx

from app.config import get_settings

logger = logging.getLogger(__name__)
T = TypeVar("T")


def is_retryable(exc: BaseException) -> bool:
    if isinstance(exc, (httpx.TimeoutException, httpx.NetworkError, httpx.TransportError)):
        return True
    if isinstance(exc, httpx.HTTPStatusError):
        return exc.response.status_code in {500, 502, 503, 504}
    return False


def retry_call(
    fn: Callable[[], T],
    *,
    max_retries: int | None = None,
    delays: list[float] | None = None,
    jitter: float | None = None,
    op_label: str = "external",
) -> T:
    settings = get_settings()
    retries = max_retries if max_retries is not None else settings.external_call_max_retries
    delay_list = delays if delays is not None else settings.retry_delays
    jitter_val = settings.external_call_jitter if jitter is None else jitter
    last_exc: BaseException | None = None

    for attempt in range(retries + 1):
        try:
            return fn()
        except Exception as exc:  # noqa: BLE001
            last_exc = exc
            if not is_retryable(exc) or attempt >= retries:
                raise
            delay = delay_list[min(attempt, len(delay_list) - 1)] if delay_list else 1.0
            delay = delay * (1 + random.uniform(-jitter_val, jitter_val))
            logger.warning(
                "%s failed (attempt %s/%s): %s; retrying in %.2fs",
                op_label,
                attempt + 1,
                retries,
                exc,
                delay,
            )
            time.sleep(max(0.0, delay))
    assert last_exc is not None
    raise last_exc
