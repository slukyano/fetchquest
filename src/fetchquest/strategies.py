"""Individual fetch strategies."""

from __future__ import annotations

import asyncio
import functools
import logging
import ssl
from contextvars import ContextVar
from dataclasses import dataclass
from typing import Awaitable, Callable
from urllib.parse import urlsplit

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
_RENDER_QUIET_MS = 1000
_RENDER_POLL_INTERVAL = 0.1
_DEADLINE_MARGIN = 0.25
_RENDER_RESOURCE_TYPES = frozenset({
    "document",
    "fetch",
    "script",
    "stylesheet",
    "xhr",
})
_TRACKER_HOST_SUFFIXES = (
    "ad.doubleclick.net",
    "analytics.google.com",
    "clarity.ms",
    "connect.facebook.net",
    "google-analytics.com",
    "googleadservices.com",
    "googlesyndication.com",
    "googletagmanager.com",
    "hotjar.com",
    "newrelic.com",
    "segment.io",
)
_TRACKER_URL_MARKERS = (
    "exceptions.hubspot.com/frontend/observability/",
    "google.com/ccm/collect",
    "google.com/rmkt/collect",
)
_FETCH_DEADLINE: ContextVar[float | None] = ContextVar(
    "fetchquest_fetch_deadline",
    default=None,
)

_RENDER_OBSERVER_SCRIPT = """
(() => {
  const state = { lastMutationAt: performance.now() };
  Object.defineProperty(window, "__fetchquestRenderState", {
    value: state,
    configurable: true,
  });
  new MutationObserver(() => {
    state.lastMutationAt = performance.now();
  }).observe(document, {
    subtree: true,
    childList: true,
    characterData: true,
    attributes: true,
    attributeFilter: ["aria-busy", "data-loading", "data-state", "hidden"],
  });
})();
"""

_RENDER_STATE_SCRIPT = """
() => {
  const state = window.__fetchquestRenderState;
  const selector = [
    '[aria-busy="true"]',
    '[data-loading="true"]',
    '[data-state="loading"]',
    '[role="progressbar"]',
    '.loading-spinner',
    '.skeleton',
    '.spinner',
  ].join(',');
  const busy = Array.from(document.querySelectorAll(selector)).find(element => {
    const style = getComputedStyle(element);
    const rect = element.getBoundingClientRect();
    return style.display !== 'none'
      && style.visibility !== 'hidden'
      && Number(style.opacity) !== 0
      && rect.width > 0
      && rect.height > 0;
  });
  return {
    domQuietMs: state ? performance.now() - state.lastMutationAt : 0,
    busyElement: busy ? busy.outerHTML.slice(0, 160) : null,
  };
}
"""


@dataclass(frozen=True)
class FetchConfig:
    """Configuration for fetch strategies."""
    timeout: float = 30.0
    max_redirects: int = 10
    retries: int = 2
    backoff: float = 1.0
    render_timeout: float = 3.0
    wait_for_load: bool = False
    wait_for_network_idle: bool = False
    wait_for_selector: str | None = None


DEFAULT_CONFIG = FetchConfig()


def _with_params(**params):
    """Attach log-relevant parameters to a strategy function."""
    def decorator(fn):
        fn._fetchquest_params = params
        return fn
    return decorator


def _is_render_relevant_request(request) -> bool:
    """Return whether a browser request can plausibly affect rendered HTML."""
    if request.resource_type not in _RENDER_RESOURCE_TYPES:
        return False
    hostname = (urlsplit(request.url).hostname or "").lower()
    if any(
        hostname == suffix or hostname.endswith(f".{suffix}")
        for suffix in _TRACKER_HOST_SUFFIXES
    ):
        return False
    request_url = request.url.lower()
    return not any(marker in request_url for marker in _TRACKER_URL_MARKERS)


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
        wait_until="domcontentloaded",
        render_timeout=config.render_timeout,
        wait_for_load=config.wait_for_load,
        wait_for_network_idle=config.wait_for_network_idle,
        wait_for_selector=config.wait_for_selector,
    )
    async def playwright_request(url: str) -> FetchResult:
        log.info("[playwright] fetching %s", url)
        from playwright.async_api import TimeoutError as PlaywrightTimeoutError
        from playwright.async_api import async_playwright

        loop = asyncio.get_running_loop()
        deadline = _FETCH_DEADLINE.get() or loop.time() + config.timeout
        active_requests: set[object] = set()
        last_network_activity = loop.time()

        def remaining_timeout_seconds(condition: str) -> float:
            remaining = deadline - loop.time() - _DEADLINE_MARGIN
            if remaining <= 0:
                raise RuntimeError(
                    f"Playwright hard wait timed out after "
                    f"{config.timeout:g}s: {condition}"
                )
            return remaining

        def remaining_timeout_ms(condition: str) -> int:
            remaining = remaining_timeout_seconds(condition)
            return max(1, int(remaining * 1000))

        def log_console_error(message) -> None:
            if message.type == "error":
                log.debug("[playwright] console error: %s", message.text)

        def log_page_error(error) -> None:
            log.debug("[playwright] uncaught page exception: %s", error)

        def track_request(request) -> None:
            nonlocal last_network_activity
            if _is_render_relevant_request(request):
                active_requests.add(request)
                last_network_activity = loop.time()

        def finish_request(request) -> None:
            nonlocal last_network_activity
            if request in active_requests:
                active_requests.discard(request)
                last_network_activity = loop.time()

        def fail_request(request) -> None:
            finish_request(request)
            log.debug(
                "[playwright] request failed: %s %s (%s)",
                request.method,
                request.url,
                request.failure or "unknown error",
            )

        async def wait_for_load_state(page, state: str) -> None:
            label = f"{state} load state"
            log.info("[playwright] waiting for %s", label)
            try:
                await page.wait_for_load_state(
                    state,
                    timeout=remaining_timeout_ms(label),
                )
            except PlaywrightTimeoutError as exc:
                raise RuntimeError(
                    f"Playwright hard wait timed out after "
                    f"{config.timeout:g}s: {label}"
                ) from exc

        async def wait_for_selector(page, selector: str) -> None:
            label = f"selector {selector!r}"
            log.info("[playwright] waiting for %s", label)
            try:
                await page.locator(selector).first.wait_for(
                    state="visible",
                    timeout=remaining_timeout_ms(label),
                )
            except PlaywrightTimeoutError as exc:
                raise RuntimeError(
                    f"Playwright hard wait timed out after "
                    f"{config.timeout:g}s: {label}"
                ) from exc

        async def wait_for_render_settle(page) -> None:
            remaining = max(
                0.0,
                deadline - loop.time() - _DEADLINE_MARGIN,
            )
            budget = min(config.render_timeout, remaining)
            if budget <= 0:
                return

            render_deadline = loop.time() + budget
            last_state = {
                "domQuietMs": 0.0,
                "busyElement": None,
            }
            while True:
                last_state = await page.evaluate(_RENDER_STATE_SCRIPT)
                network_quiet_ms = (loop.time() - last_network_activity) * 1000
                if (
                    not active_requests
                    and network_quiet_ms >= _RENDER_QUIET_MS
                    and last_state["domQuietMs"] >= _RENDER_QUIET_MS
                    and last_state["busyElement"] is None
                ):
                    log.info(
                        "[playwright] render settled "
                        "(network quiet %.0fms, DOM quiet %.0fms)",
                        network_quiet_ms,
                        last_state["domQuietMs"],
                    )
                    return

                remaining_render = render_deadline - loop.time()
                if remaining_render <= 0:
                    active_summary = ", ".join(
                        f"{request.resource_type} {request.url}"
                        for request in list(active_requests)[:5]
                    )
                    log.info(
                        "[playwright] render did not settle within %.1fs "
                        "(active requests: %d, network quiet: %.0fms, "
                        "DOM quiet: %.0fms, busy element: %s); "
                        "capturing best effort",
                        budget,
                        len(active_requests),
                        network_quiet_ms,
                        last_state["domQuietMs"],
                        last_state["busyElement"] or "none",
                    )
                    if active_summary:
                        log.debug(
                            "[playwright] render-active requests: %s",
                            active_summary,
                        )
                    return
                await asyncio.sleep(min(_RENDER_POLL_INTERVAL, remaining_render))

        async with async_playwright() as p:
            browser = await p.chromium.launch(
                headless=True,
                timeout=remaining_timeout_ms("browser launch"),
            )
            try:
                ctx = await browser.new_context(
                    user_agent=_BROWSER_UA,
                    locale="en-US",
                )
                page = await ctx.new_page()
                await page.add_init_script(_RENDER_OBSERVER_SCRIPT)
                page.on("console", log_console_error)
                page.on("pageerror", log_page_error)
                page.on("request", track_request)
                page.on("requestfinished", finish_request)
                page.on("requestfailed", fail_request)
                try:
                    resp = await page.goto(
                        url,
                        wait_until="domcontentloaded",
                        timeout=remaining_timeout_ms("DOMContentLoaded"),
                    )
                except PlaywrightTimeoutError as exc:
                    raise RuntimeError(
                        f"Playwright hard wait timed out after "
                        f"{config.timeout:g}s: DOMContentLoaded"
                    ) from exc
                if resp is None:
                    raise RuntimeError(f"Playwright returned no response for {url}")

                hard_waits = []
                if config.wait_for_load:
                    hard_waits.append(wait_for_load_state(page, "load"))
                if config.wait_for_network_idle:
                    hard_waits.append(wait_for_load_state(page, "networkidle"))
                if config.wait_for_selector is not None:
                    hard_waits.append(
                        wait_for_selector(page, config.wait_for_selector)
                    )
                if hard_waits:
                    hard_tasks = [
                        asyncio.create_task(wait)
                        for wait in hard_waits
                    ]
                    try:
                        await asyncio.gather(*hard_tasks)
                    finally:
                        for task in hard_tasks:
                            if not task.done():
                                task.cancel()
                        await asyncio.gather(
                            *hard_tasks,
                            return_exceptions=True,
                        )

                await wait_for_render_settle(page)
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
