"""Tests for the fetch chain logic."""

from __future__ import annotations

import pytest

from fetchquest.fetchers import _looks_rendered, fetch
from fetchquest.result import FetchError, FetchResult

_REAL_BODY = "<html><body><p>" + "Hello world. " * 20 + "</p></body></html>"


async def _succeed(url: str) -> FetchResult:
    return FetchResult(url=url, status_code=200, source=_REAL_BODY, strategy="mock_succeed")


async def _fail(url: str) -> FetchResult:
    raise ConnectionError("boom")


async def _fail_then_succeed_factory():
    """Return two strategies: first fails, second succeeds."""
    return [_fail, _succeed]


async def test_first_strategy_wins():
    result = await fetch("https://example.com", chain=[_succeed, _fail])
    assert isinstance(result, FetchResult)
    assert result.strategy == "mock_succeed"
    assert "Hello world" in result.source


async def test_fallback_on_failure():
    result = await fetch("https://example.com", chain=[_fail, _succeed])
    assert isinstance(result, FetchResult)
    assert result.strategy == "mock_succeed"


async def test_all_fail_returns_error():
    result = await fetch("https://example.com", chain=[_fail, _fail])
    assert isinstance(result, FetchError)
    assert len(result.errors) == 2
    assert "boom" in result.summary()


async def test_empty_chain_returns_error():
    result = await fetch("https://example.com", chain=[])
    assert isinstance(result, FetchError)
    assert len(result.errors) == 0


async def test_result_ok_property():
    good = FetchResult(url="u", status_code=200, source="", strategy="x")
    assert good.ok
    redirect = FetchResult(url="u", status_code=301, source="", strategy="x")
    assert redirect.ok
    bad = FetchResult(url="u", status_code=403, source="", strategy="x")
    assert not bad.ok


# --- JS-shell detection ---

_JS_SHELL = (
    "<html><head><title></title><script>window.config={}</script></head>"
    "<body><div id='root'></div>"
    "<script src='/app.js'></script></body></html>"
)


async def _js_shell(url: str) -> FetchResult:
    return FetchResult(url=url, status_code=200, source=_JS_SHELL, strategy="mock_js_shell")


async def _playwright_sparse(url: str) -> FetchResult:
    return FetchResult(url=url, status_code=200, source="<html><body></body></html>", strategy="playwright")


async def test_js_shell_triggers_fallback():
    result = await fetch("https://example.com", chain=[_js_shell, _succeed])
    assert isinstance(result, FetchResult)
    assert result.strategy == "mock_succeed"


async def test_js_shell_only_returns_error():
    result = await fetch("https://example.com", chain=[_js_shell])
    assert isinstance(result, FetchError)
    assert "unrendered JS shell" in result.summary()


async def test_real_html_accepted():
    result = await fetch("https://example.com", chain=[_succeed])
    assert isinstance(result, FetchResult)
    assert result.strategy == "mock_succeed"


async def test_playwright_result_not_checked():
    """Playwright results skip the rendered check even with sparse body."""
    result = await fetch("https://example.com", chain=[_playwright_sparse])
    assert isinstance(result, FetchResult)
    assert result.strategy == "playwright"


def test_looks_rendered_real_html():
    assert _looks_rendered("<html><body><p>" + "Some content. " * 10 + "</p></body></html>")


def test_looks_rendered_js_shell():
    assert not _looks_rendered(_JS_SHELL)


def test_looks_rendered_empty():
    assert not _looks_rendered("")
