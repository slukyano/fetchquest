"""Tests for the fetch chain logic."""

from __future__ import annotations

import pytest

from fetchquest.fetchers import fetch
from fetchquest.result import FetchError, FetchResult


async def _succeed(url: str) -> FetchResult:
    return FetchResult(url=url, status_code=200, body="ok", strategy="mock_succeed")


async def _fail(url: str) -> FetchResult:
    raise ConnectionError("boom")


async def _fail_then_succeed_factory():
    """Return two strategies: first fails, second succeeds."""
    return [_fail, _succeed]


async def test_first_strategy_wins():
    result = await fetch("https://example.com", chain=[_succeed, _fail])
    assert isinstance(result, FetchResult)
    assert result.strategy == "mock_succeed"
    assert result.body == "ok"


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
    good = FetchResult(url="u", status_code=200, body="", strategy="x")
    assert good.ok
    redirect = FetchResult(url="u", status_code=301, body="", strategy="x")
    assert redirect.ok
    bad = FetchResult(url="u", status_code=403, body="", strategy="x")
    assert not bad.ok
