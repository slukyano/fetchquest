"""Fetch chain — tries strategies in order until one succeeds."""

from __future__ import annotations

import logging
from collections.abc import Sequence
from typing import Callable, Awaitable

from fetchquest.result import FetchResult, FetchError
from fetchquest.strategies import (
    simple_request,
    ua_spoof_request,
    playwright_request,
    google_cache_request,
)

log = logging.getLogger("fetchquest")

Strategy = Callable[[str], Awaitable[FetchResult]]

DEFAULT_CHAIN: Sequence[Strategy] = [
    simple_request,
    ua_spoof_request,
    playwright_request,
    google_cache_request,
]


async def fetch(
    url: str,
    *,
    chain: Sequence[Strategy] = DEFAULT_CHAIN,
) -> FetchResult | FetchError:
    """Try each strategy in order; return the first success or all errors."""
    errors: list[tuple[str, Exception]] = []

    for strategy in chain:
        name = strategy.__name__
        try:
            result = await strategy(url)
            log.info("[%s] success (status %d)", name, result.status_code)
            return result
        except Exception as exc:
            log.warning("[%s] failed: %s", name, exc)
            errors.append((name, exc))

    return FetchError(url=url, errors=errors)
