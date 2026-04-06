"""Integration tests — hit real URLs that require fallback strategies.

These tests make real network calls and are SLOW.  They are skipped by
default; run them explicitly with:

    uv run pytest -m network -v

or:

    uv run pytest tests/test_integration.py -v
"""

from __future__ import annotations

import pytest

from fetchquest.fetchers import fetch
from fetchquest.result import FetchResult
from fetchquest.strategies import simple_request

from .hard_urls import HARD_URLS, JS_SHELL_URLS, TLS_URLS

pytestmark = pytest.mark.network


@pytest.mark.parametrize("url,expected_substr", HARD_URLS, ids=[u for u, _ in HARD_URLS])
async def test_hard_url_fetched_successfully(url: str, expected_substr: str):
    """The full chain should return 200 with real content."""
    result = await fetch(url)
    assert isinstance(result, FetchResult), f"all strategies failed: {result.summary()}"
    assert result.ok, f"got status {result.status_code}"
    assert expected_substr.lower() in result.source.lower(), (
        f"expected '{expected_substr}' in body (strategy: {result.strategy})"
    )


@pytest.mark.parametrize("url,_expected", HARD_URLS, ids=[u for u, _ in HARD_URLS])
async def test_simple_request_blocked_for_hard_url(url: str, _expected: str):
    """Verify these URLs reject a plain httpx GET (validating our test list)."""
    result = await simple_request(url)
    assert not result.ok, f"simple_request unexpectedly succeeded with {result.status_code}"


@pytest.mark.parametrize("url,expected_substr", JS_SHELL_URLS, ids=[u for u, _ in JS_SHELL_URLS])
async def test_js_shell_detected_and_playwright_used(url: str, expected_substr: str):
    """Chain should detect the JS shell and escalate to Playwright."""
    result = await fetch(url)
    assert isinstance(result, FetchResult), f"all strategies failed: {result.summary()}"
    assert result.strategy == "playwright", f"expected playwright, got {result.strategy}"
    assert expected_substr.lower() in result.source.lower(), (
        f"expected '{expected_substr}' in body"
    )


@pytest.mark.parametrize("url,expected_substr", TLS_URLS, ids=[u for u, _ in TLS_URLS])
async def test_tls_broken_chain_fetched_successfully(url: str, expected_substr: str):
    """Sites with broken TLS chains should be fetched via truststore or Playwright."""
    result = await fetch(url)
    assert isinstance(result, FetchResult), f"all strategies failed: {result.summary()}"
    assert result.ok, f"got status {result.status_code}"
    assert expected_substr.lower() in result.source.lower(), (
        f"expected '{expected_substr}' in body (strategy: {result.strategy})"
    )
