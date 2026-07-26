"""Individual fetch strategies."""

from __future__ import annotations

import asyncio
import functools
import logging
import ssl
import time
from dataclasses import dataclass
from typing import Awaitable, Callable

import certifi
import httpx
import truststore

from fetchquest.result import FetchResult

log = logging.getLogger("fetchquest")


@functools.lru_cache(maxsize=1)
def _make_ssl_context() -> truststore.SSLContext:
    """Build an SSL context that trusts OS store + certifi roots.

    Uses truststore so that corporate proxy / intranet CAs from the OS
    trust store are honoured.  On macOS / Windows the OS evaluator also
    handles AIA fetching for incomplete certificate chains.  certifi is
    loaded on top as a safety net for bare containers without system CAs.
    """
    ctx = truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.load_verify_locations(cafile=certifi.where())
    return ctx

Strategy = Callable[[str], Awaitable[FetchResult]]

# Common browser user-agent for spoofing
_BROWSER_UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)

_BROWSER_HEADERS = {
    "User-Agent": _BROWSER_UA,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Accept-Encoding": "gzip, deflate",
    "DNT": "1",
    "Connection": "keep-alive",
    "Upgrade-Insecure-Requests": "1",
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Site": "none",
    "Sec-Fetch-User": "?1",
    "sec-ch-ua": '"Not A(Brand";v="8", "Chromium";v="131", "Google Chrome";v="131"',
    "sec-ch-ua-mobile": "?0",
    "sec-ch-ua-platform": '"macOS"',
}

_RETRY_AFTER_CAP = 60
_RETRYABLE_STATUSES = frozenset({429, 503})


@dataclass(frozen=True)
class FetchConfig:
    """Configuration for fetch strategies."""
    timeout: float = 30.0
    max_redirects: int = 10
    retries: int = 2
    backoff: float = 1.0
    wait_for_selector: str | None = None


DEFAULT_CONFIG = FetchConfig()


def _with_params(**params):
    """Attach log-relevant parameters to a strategy function."""
    def decorator(fn):
        fn._fetchquest_params = params
        return fn
    return decorator


def _compute_delay(resp: httpx.Response | None, attempt: int, backoff: float) -> float:
    """Compute retry delay, respecting Retry-After header."""
    if resp is not None:
        retry_after = resp.headers.get("retry-after")
        if retry_after is not None:
            try:
                return min(float(retry_after), _RETRY_AFTER_CAP)
            except ValueError:
                pass
    return min(backoff * (2 ** attempt), _RETRY_AFTER_CAP)


async def _with_retry(
    strategy: Strategy, url: str, config: FetchConfig,
) -> FetchResult:
    """Run a strategy with retry on transient errors."""
    last_exc: Exception | None = None
    for attempt in range(1 + config.retries):
        try:
            result = await strategy(url)
            if result.status_code in _RETRYABLE_STATUSES and attempt < config.retries:
                delay = _compute_delay(None, attempt, config.backoff)
                log.debug("retrying after %.1fs (status %d)", delay, result.status_code)
                await asyncio.sleep(delay)
                continue
            return result
        except (httpx.TimeoutException, httpx.ConnectError) as exc:
            last_exc = exc
            if attempt < config.retries:
                delay = config.backoff * (2 ** attempt)
                log.debug("retrying after %.1fs (%s)", delay, exc)
                await asyncio.sleep(delay)
                continue
            raise
    raise last_exc  # pragma: no cover


# --- Strategy factories ---

def make_simple(config: FetchConfig = DEFAULT_CONFIG) -> Strategy:
    """Create a plain httpx GET strategy."""
    @_with_params()
    async def simple_request(url: str) -> FetchResult:
        log.info("[simple] fetching %s", url)
        timeout = httpx.Timeout(config.timeout)
        async with httpx.AsyncClient(
            timeout=timeout,
            follow_redirects=True,
            max_redirects=config.max_redirects,
            verify=_make_ssl_context(),
        ) as client:
            resp = await client.get(url)
            return FetchResult(
                url=url,
                status_code=resp.status_code,
                source=resp.text,
                strategy="simple",
                headers=dict(resp.headers),
            )
    return simple_request


def make_ua_spoof(config: FetchConfig = DEFAULT_CONFIG) -> Strategy:
    """Create an httpx GET strategy with browser-like headers."""
    @_with_params(user_agent=_BROWSER_UA)
    async def ua_spoof_request(url: str) -> FetchResult:
        log.info("[ua_spoof] fetching %s", url)
        timeout = httpx.Timeout(config.timeout)
        async with httpx.AsyncClient(
            timeout=timeout,
            follow_redirects=True,
            max_redirects=config.max_redirects,
            headers=_BROWSER_HEADERS,
            verify=_make_ssl_context(),
        ) as client:
            resp = await client.get(url)
            return FetchResult(
                url=url,
                status_code=resp.status_code,
                source=resp.text,
                strategy="ua_spoof",
                headers=dict(resp.headers),
            )
    return ua_spoof_request


def make_playwright(config: FetchConfig = DEFAULT_CONFIG) -> Strategy:
    """Create a headless Chromium strategy with browser UA."""
    @_with_params(
        browser="chromium",
        headless=True,
        wait_until="networkidle",
        wait_for_selector=config.wait_for_selector,
    )
    async def playwright_request(url: str) -> FetchResult:
        log.info("[playwright] fetching %s", url)
        from playwright.async_api import TimeoutError as PlaywrightTimeoutError
        from playwright.async_api import async_playwright

        def remaining_timeout_ms(deadline: float, *, selector: str) -> int:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise RuntimeError(
                    f"Playwright render condition not met within "
                    f"{config.timeout:g}s: selector {selector!r}"
                )
            return max(1, int(remaining * 1000))

        def log_console_error(message) -> None:
            if message.type == "error":
                log.debug("[playwright] console error: %s", message.text)

        def log_page_error(error) -> None:
            log.debug("[playwright] uncaught page exception: %s", error)

        def log_failed_request(request) -> None:
            log.debug(
                "[playwright] request failed: %s %s (%s)",
                request.method,
                request.url,
                request.failure or "unknown error",
            )

        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            try:
                ctx = await browser.new_context(
                    user_agent=_BROWSER_UA,
                    locale="en-US",
                )
                page = await ctx.new_page()
                page.on("console", log_console_error)
                page.on("pageerror", log_page_error)
                page.on("requestfailed", log_failed_request)
                deadline = time.monotonic() + config.timeout
                resp = await page.goto(
                    url,
                    wait_until="networkidle",
                    timeout=int(config.timeout * 1000),
                )
                if resp is None:
                    raise RuntimeError(f"Playwright returned no response for {url}")
                if config.wait_for_selector is not None:
                    selector = config.wait_for_selector
                    log.info("[playwright] waiting for selector %r", selector)
                    try:
                        await page.wait_for_selector(
                            selector,
                            timeout=remaining_timeout_ms(
                                deadline,
                                selector=selector,
                            ),
                        )
                    except PlaywrightTimeoutError as exc:
                        raise RuntimeError(
                            f"Playwright render condition not met within "
                            f"{config.timeout:g}s: selector {selector!r}"
                        ) from exc
                body = await page.content()
                return FetchResult(
                    url=url,
                    status_code=resp.status,
                    source=body,
                    strategy="playwright",
                    headers=dict(resp.headers) if resp.headers else {},
                )
            finally:
                await browser.close()
    return playwright_request


def make_cache(config: FetchConfig = DEFAULT_CONFIG) -> Strategy:
    """Create an Internet Archive Wayback Machine strategy."""
    _CDX_URL = "https://web.archive.org/cdx/search/cdx"

    @_with_params(cache_provider="wayback")
    async def cache_request(url: str) -> FetchResult:
        log.info("[wayback] looking up %s", url)
        timeout = httpx.Timeout(config.timeout)
        async with httpx.AsyncClient(
            timeout=timeout,
            follow_redirects=True,
            max_redirects=config.max_redirects,
            verify=_make_ssl_context(),
        ) as client:
            # Step 1: query CDX API for the most recent snapshot
            cdx_resp = await client.get(
                _CDX_URL,
                params={
                    "url": url,
                    "output": "json",
                    "limit": "1",
                    "fl": "timestamp",
                    "filter": "statuscode:200",
                },
            )
            rows = cdx_resp.json() if cdx_resp.status_code == 200 else []
            # CDX returns [header_row, ...data_rows]; skip header
            if len(rows) < 2:
                raise RuntimeError(f"No Wayback snapshot for {url}")
            timestamp = rows[1][0]

            # Step 2: fetch the archived page
            archive_url = f"https://web.archive.org/web/{timestamp}/{url}"
            log.info("[wayback] fetching %s (snapshot %s)", url, timestamp)
            resp = await client.get(archive_url)
            return FetchResult(
                url=url,
                status_code=resp.status_code,
                source=resp.text,
                strategy="cache",
                headers=dict(resp.headers),
            )
    return cache_request


# Module-level instances with default config
simple_request = make_simple()
ua_spoof_request = make_ua_spoof()
playwright_request = make_playwright()
cache_request = make_cache()
