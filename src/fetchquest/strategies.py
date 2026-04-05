"""Individual fetch strategies."""

from __future__ import annotations

import logging
from urllib.parse import quote

import httpx

from fetchquest.result import FetchResult

log = logging.getLogger("fetchquest")

# Common browser user-agent for spoofing
_BROWSER_UA = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/131.0.0.0 Safari/537.36"
)

_TIMEOUT = httpx.Timeout(30.0, connect=10.0)


def _with_params(**params):
    """Attach log-relevant parameters to a strategy function."""
    def decorator(fn):
        fn._fetchquest_params = params
        return fn
    return decorator


@_with_params()
async def simple_request(url: str) -> FetchResult:
    """Plain httpx GET with default headers."""
    log.info("[simple] fetching %s", url)
    async with httpx.AsyncClient(timeout=_TIMEOUT, follow_redirects=True) as client:
        resp = await client.get(url)
        resp.raise_for_status()
        return FetchResult(
            url=url,
            status_code=resp.status_code,
            source=resp.text,
            strategy="simple",
            headers=dict(resp.headers),
        )


@_with_params(user_agent=_BROWSER_UA)
async def ua_spoof_request(url: str) -> FetchResult:
    """httpx GET with browser-like headers to bypass simple bot detection."""
    log.info("[ua_spoof] fetching %s", url)
    headers = {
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
    async with httpx.AsyncClient(
        timeout=_TIMEOUT, follow_redirects=True, headers=headers
    ) as client:
        resp = await client.get(url)
        resp.raise_for_status()
        return FetchResult(
            url=url,
            status_code=resp.status_code,
            source=resp.text,
            strategy="ua_spoof",
            headers=dict(resp.headers),
        )


@_with_params(browser="chromium", headless=True, wait_until="networkidle")
async def playwright_request(url: str) -> FetchResult:
    """Full headless browser fetch via Playwright."""
    log.info("[playwright] fetching %s", url)
    from playwright.async_api import async_playwright

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        try:
            page = await browser.new_page()
            resp = await page.goto(url, wait_until="networkidle", timeout=30_000)
            if resp is None:
                raise RuntimeError(f"Playwright returned no response for {url}")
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


@_with_params(user_agent=_BROWSER_UA, cache_provider="google")
async def google_cache_request(url: str) -> FetchResult:
    """Fetch via Google's web cache."""
    log.info("[google_cache] fetching %s", url)
    cache_url = f"https://webcache.googleusercontent.com/search?q=cache:{quote(url, safe='')}"
    async with httpx.AsyncClient(
        timeout=_TIMEOUT,
        follow_redirects=True,
        headers={"User-Agent": _BROWSER_UA},
    ) as client:
        resp = await client.get(cache_url)
        resp.raise_for_status()
        return FetchResult(
            url=url,
            status_code=resp.status_code,
            source=resp.text,
            strategy="google_cache",
            headers=dict(resp.headers),
        )
