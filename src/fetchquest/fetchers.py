"""Fetch chain — smart strategy selection and orchestration."""

from __future__ import annotations

import asyncio
import logging
import re
import ssl

from fetchquest.fetchlog import get_strategy_params, log_attempt, timed
from fetchquest.result import FetchError, FetchResult
from fetchquest.strategies import (
    _FETCH_DEADLINE,
    DEFAULT_CONFIG,
    FetchConfig,
    Strategy,
    _with_retry,
    make_cache,
    make_playwright,
    make_simple,
    make_ua_spoof,
)

log = logging.getLogger("fetchquest")

_MIN_VISIBLE_TEXT = 50


def _is_tls_error(exc: Exception) -> bool:
    """Return True if *exc*'s cause chain contains an ssl.SSLError."""
    cur: BaseException | None = exc
    while cur is not None:
        if isinstance(cur, ssl.SSLError):
            return True
        cur = cur.__cause__ or cur.__context__
    return False


_GONE_STATUSES = frozenset({404, 410})

# Map CLI strategy names to factory functions
_STRATEGY_MAP: dict[str, type] = {
    "simple": make_simple,
    "ua-spoof": make_ua_spoof,
    "playwright": make_playwright,
    "wayback": make_cache,
}


def _looks_rendered(body: str) -> bool:
    """Return False if the HTML body looks like an unrendered JS shell."""
    m = re.search(r"<body[^>]*>(.*)</body>", body, flags=re.DOTALL | re.IGNORECASE)
    text = m.group(1) if m else body
    stripped = re.sub(r"<(script|style)[^>]*>.*?</\1>", "", text, flags=re.DOTALL | re.IGNORECASE)
    stripped = re.sub(r"<[^>]+>", " ", stripped)
    stripped = re.sub(r"\s+", " ", stripped).strip()
    return len(stripped) >= _MIN_VISIBLE_TEXT


async def _try_strategy(
    strategy: Strategy,
    url: str,
    config: FetchConfig,
    *,
    no_log: bool,
) -> FetchResult | Exception:
    """Run a strategy with retry. Return FetchResult or the exception."""
    name = strategy.__name__
    params = get_strategy_params(strategy)
    with timed() as t:
        try:
            result = await _with_retry(strategy, url, config)
            log_attempt(
                url=url,
                strategy=name,
                params=params,
                outcome="success" if result.status_code == 200 else "non_200",
                status_code=result.status_code,
                duration_ms=t.ms,
                enabled=not no_log,
            )
            return result
        except Exception as exc:
            log.warning("[%s] failed: %s", name, exc)
            log_attempt(
                url=url,
                strategy=name,
                params=params,
                outcome="error",
                error=f"{type(exc).__name__}: {exc}",
                duration_ms=t.ms,
                enabled=not no_log,
            )
            return exc


async def _smart_chain(
    url: str,
    *,
    config: FetchConfig,
    with_cache: bool,
    no_log: bool,
) -> FetchResult | FetchError:
    """Smart chain: simple → ua-spoof → (optional cache), with JS shell detection."""
    errors: list[tuple[str, Exception]] = []
    winning: FetchResult | None = None

    # Step 1: Try simple
    simple = make_simple(config)
    result = await _try_strategy(simple, url, config, no_log=no_log)
    if isinstance(result, FetchResult) and result.status_code == 200:
        winning = result
    else:
        if isinstance(result, Exception):
            errors.append(("simple", result))
        elif isinstance(result, FetchResult):
            errors.append(("simple", RuntimeError(f"HTTP {result.status_code}")))

        # Step 1b: Try ua-spoof
        ua = make_ua_spoof(config)
        result = await _try_strategy(ua, url, config, no_log=no_log)
        if isinstance(result, FetchResult) and result.status_code == 200:
            winning = result
        else:
            if isinstance(result, Exception):
                errors.append(("ua_spoof", result))
            elif isinstance(result, FetchResult):
                errors.append(("ua_spoof", RuntimeError(f"HTTP {result.status_code}")))

    # Step 2: No 200 from either
    if winning is None:
        # If both httpx strategies failed due to TLS, Playwright (Chromium)
        # may succeed — it uses a different TLS stack with AIA support.
        if any(_is_tls_error(err) for _, err in errors):
            log.info("[smart] TLS error on all httpx strategies, trying playwright")
            pw = make_playwright(config)
            result = await _try_strategy(pw, url, config, no_log=no_log)
            if isinstance(result, FetchResult):
                return result
            errors.append(("playwright", result))

        # If the resource is definitively gone (404/410), try the Wayback
        # Machine for an archived copy.  We only do this for clear "gone"
        # signals — not for 403, 5xx, or other transient failures.
        if with_cache:
            got_gone = any(
                isinstance(err, RuntimeError)
                and any(f"HTTP {code}" in str(err) for code in _GONE_STATUSES)
                for _, err in errors
            )
            if got_gone:
                log.info("[smart] resource is gone (404/410), trying wayback")
                wb = make_cache(config)
                result = await _try_strategy(wb, url, config, no_log=no_log)
                if isinstance(result, FetchResult) and result.status_code == 200:
                    return result
                if isinstance(result, Exception):
                    errors.append(("wayback", result))
                elif isinstance(result, FetchResult):
                    errors.append(("wayback", RuntimeError(f"HTTP {result.status_code}")))
        return FetchError(url=url, errors=errors)

    # Step 3: Got 200
    if not winning.is_html:
        return winning

    if _looks_rendered(winning.source):
        return winning

    # Step 3c: JS shell — fall back to playwright
    log.info("[smart] JS shell detected, falling back to playwright")
    if not no_log:
        log_attempt(
            url=url,
            strategy=winning.strategy,
            params={},
            outcome="unrendered_js",
            status_code=200,
            duration_ms=0,
        )
    pw = make_playwright(config)
    result = await _try_strategy(pw, url, config, no_log=no_log)
    if isinstance(result, FetchResult):
        return result
    errors.append(("playwright", result))
    return FetchError(url=url, errors=errors)


async def fetch(
    url: str,
    *,
    strategy: str = "smart",
    config: FetchConfig = DEFAULT_CONFIG,
    no_log: bool = False,
) -> FetchResult | FetchError:
    """Fetch a URL using the specified strategy.

    For 'smart' and 'smart-cache', runs the smart chain with fallback logic.
    For individual strategies, runs that one strategy directly.
    """
    loop = asyncio.get_running_loop()
    deadline = loop.time() + config.timeout
    deadline_token = _FETCH_DEADLINE.set(deadline)
    try:
        async with asyncio.timeout_at(deadline):
            if strategy == "smart":
                return await _smart_chain(
                    url,
                    config=config,
                    with_cache=False,
                    no_log=no_log,
                )
            if strategy == "smart-cache":
                return await _smart_chain(
                    url,
                    config=config,
                    with_cache=True,
                    no_log=no_log,
                )

            factory = _STRATEGY_MAP.get(strategy)
            if factory is None:
                return FetchError(
                    url=url,
                    errors=[("fetch", ValueError(f"unknown strategy: {strategy}"))],
                )

            strat = factory(config)
            result = await _try_strategy(strat, url, config, no_log=no_log)
            if isinstance(result, Exception):
                return FetchError(url=url, errors=[(strategy, result)])
            return result
    except TimeoutError:
        return FetchError(
            url=url,
            errors=[
                (
                    "fetch",
                    TimeoutError(f"overall per-URL timeout exceeded after {config.timeout:g}s"),
                )
            ],
        )
    finally:
        _FETCH_DEADLINE.reset(deadline_token)
