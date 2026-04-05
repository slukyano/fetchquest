"""Fetch chain — tries strategies in order until one succeeds."""

from __future__ import annotations

import logging
import re
from collections.abc import Sequence
from typing import Callable, Awaitable

from fetchquest.fetchlog import get_strategy_params, log_attempt, timed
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
]


_RENDERED_SKIP = frozenset({"playwright", "google_cache"})
_MIN_VISIBLE_TEXT = 50


def _looks_rendered(body: str) -> bool:
    """Return False if the HTML body looks like an unrendered JS shell."""
    # Extract <body> content if present, so <head> meta tags don't inflate the count
    m = re.search(r"<body[^>]*>(.*)</body>", body, flags=re.DOTALL | re.IGNORECASE)
    text = m.group(1) if m else body
    stripped = re.sub(r"<(script|style)[^>]*>.*?</\1>", "", text, flags=re.DOTALL | re.IGNORECASE)
    stripped = re.sub(r"<[^>]+>", " ", stripped)
    stripped = re.sub(r"\s+", " ", stripped).strip()
    return len(stripped) >= _MIN_VISIBLE_TEXT


async def fetch(
    url: str,
    *,
    chain: Sequence[Strategy] = DEFAULT_CHAIN,
) -> FetchResult | FetchError:
    """Try each strategy in order; return the first success or all errors."""
    errors: list[tuple[str, Exception]] = []

    for strategy in chain:
        name = strategy.__name__
        params = get_strategy_params(strategy)
        with timed() as t:
            try:
                result = await strategy(url)
                if result.strategy not in _RENDERED_SKIP and not _looks_rendered(result.source):
                    log.warning("[%s] looks like unrendered JS shell, continuing", name)
                    log_attempt(url=url, strategy=name, params=params, outcome="unrendered_js", status_code=result.status_code, duration_ms=t.ms)
                    errors.append((name, RuntimeError("unrendered JS shell")))
                    continue
                log.info("[%s] success (status %d)", name, result.status_code)
                log_attempt(url=url, strategy=name, params=params, outcome="success", status_code=result.status_code, duration_ms=t.ms)
                return result
            except Exception as exc:
                log.warning("[%s] failed: %s", name, exc)
                log_attempt(url=url, strategy=name, params=params, outcome="error", error=f"{type(exc).__name__}: {exc}", duration_ms=t.ms)
                errors.append((name, exc))

    return FetchError(url=url, errors=errors)
