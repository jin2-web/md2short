"""HTTP POST with bounded retries for 429 / 5xx / timeout / transport errors."""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any

import httpx

from md2short.errors import ExternalAPIError

BACKOFF_SECONDS: tuple[float, ...] = (0.5, 1.0, 2.0)


def _is_retryable(status_code: int) -> bool:
    return status_code == 429 or 500 <= status_code <= 599


def post_with_retry(
    client: httpx.Client,
    url: str,
    *,
    sleep: Callable[[float], None] = time.sleep,
    backoff: tuple[float, ...] = BACKOFF_SECONDS,
    **kwargs: Any,
) -> httpx.Response:
    """POST `url`; retry up to len(backoff) times on retryable failures.

    Raises ExternalAPIError carrying the last status code and response body.
    """
    last_status: int | None = None
    last_body: str | None = None
    last_reason = ""
    for attempt in range(len(backoff) + 1):
        try:
            response = client.post(url, **kwargs)
        except (httpx.TimeoutException, httpx.TransportError) as exc:
            last_status, last_body, last_reason = None, None, f"{type(exc).__name__}: {exc}"
        else:
            if response.status_code < 400:
                return response
            last_status, last_body = response.status_code, response.text
            last_reason = f"HTTP {response.status_code}"
            if not _is_retryable(response.status_code):
                break
        if attempt < len(backoff):
            sleep(backoff[attempt])
    raise ExternalAPIError(f"POST {url} 실패 ({last_reason})", status_code=last_status, response_body=last_body)
