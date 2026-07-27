"""Tests for the fetch chain logic."""

from __future__ import annotations

import asyncio
import ssl
from unittest.mock import AsyncMock, patch

import httpx

from fetchquest.fetchers import _is_tls_error, _looks_rendered, fetch
from fetchquest.result import FetchError, FetchResult
from fetchquest.strategies import FetchConfig

_REAL_BODY = "<html><body><p>" + "Hello world. " * 20 + "</p></body></html>"
_JS_SHELL = (
    "<html><head><title></title><script>window.config={}</script></head>"
    "<body><div id='root'></div>"
    "<script src='/app.js'></script></body></html>"
)
_NON_HTML = '{"key": "value"}'
_CONFIG = FetchConfig(retries=0)


def _make_result(
    strategy="mock", source=_REAL_BODY, status=200, headers=None, content_type="text/html"
):
    h = {"content-type": content_type}
    if headers:
        h.update(headers)
    return FetchResult(
        url="https://example.com", status_code=status, source=source, strategy=strategy, headers=h
    )


def _mock_factory(result):
    """Create a mock factory that returns a mock strategy returning result."""
    mock_strategy = AsyncMock(return_value=result)
    mock_strategy.__name__ = f"{result.strategy}_request"
    mock_strategy._fetchquest_params = {}

    def factory(config=None):
        return mock_strategy

    return factory


def _mock_factory_exc(name, exc):
    """Create a mock factory that returns a strategy that raises exc."""
    mock_strategy = AsyncMock(side_effect=exc)
    mock_strategy.__name__ = f"{name}_request"
    mock_strategy._fetchquest_params = {}

    def factory(config=None):
        return mock_strategy

    return factory


async def test_smart_simple_200_rendered():
    """simple returns 200 + rendered HTML → success."""
    with patch("fetchquest.fetchers.make_simple", _mock_factory(_make_result(strategy="simple"))):
        result = await fetch("https://example.com", strategy="smart", config=_CONFIG, no_log=True)
    assert isinstance(result, FetchResult)
    assert result.strategy == "simple"


async def test_smart_simple_200_non_html():
    """simple returns 200 + non-HTML → success immediately (no JS check)."""
    with patch(
        "fetchquest.fetchers.make_simple",
        _mock_factory(
            _make_result(strategy="simple", source=_NON_HTML, content_type="application/json")
        ),
    ):
        result = await fetch("https://example.com", strategy="smart", config=_CONFIG, no_log=True)
    assert isinstance(result, FetchResult)
    assert result.strategy == "simple"


async def test_smart_simple_403_ua_spoof_200():
    """simple returns 403, ua-spoof returns 200 → success via ua-spoof."""
    with (
        patch(
            "fetchquest.fetchers.make_simple",
            _mock_factory(_make_result(strategy="simple", status=403)),
        ),
        patch(
            "fetchquest.fetchers.make_ua_spoof", _mock_factory(_make_result(strategy="ua_spoof"))
        ),
    ):
        result = await fetch("https://example.com", strategy="smart", config=_CONFIG, no_log=True)
    assert isinstance(result, FetchResult)
    assert result.strategy == "ua_spoof"


async def test_smart_js_shell_falls_back_to_playwright():
    """200 + JS shell → falls back to playwright."""
    with (
        patch(
            "fetchquest.fetchers.make_simple",
            _mock_factory(_make_result(strategy="simple", source=_JS_SHELL)),
        ),
        patch(
            "fetchquest.fetchers.make_playwright",
            _mock_factory(_make_result(strategy="playwright")),
        ),
    ):
        result = await fetch("https://example.com", strategy="smart", config=_CONFIG, no_log=True)
    assert isinstance(result, FetchResult)
    assert result.strategy == "playwright"


async def test_smart_both_non_200_fails():
    """Both simple and ua-spoof return non-200 → FetchError."""
    with (
        patch(
            "fetchquest.fetchers.make_simple",
            _mock_factory(_make_result(strategy="simple", status=403)),
        ),
        patch(
            "fetchquest.fetchers.make_ua_spoof",
            _mock_factory(_make_result(strategy="ua_spoof", status=403)),
        ),
    ):
        result = await fetch("https://example.com", strategy="smart", config=_CONFIG, no_log=True)
    assert isinstance(result, FetchError)


async def test_smart_cache_fallback_on_404():
    """smart-cache: both return 404 → wayback succeeds."""
    with (
        patch(
            "fetchquest.fetchers.make_simple",
            _mock_factory(_make_result(strategy="simple", status=404)),
        ),
        patch(
            "fetchquest.fetchers.make_ua_spoof",
            _mock_factory(_make_result(strategy="ua_spoof", status=404)),
        ),
        patch("fetchquest.fetchers.make_cache", _mock_factory(_make_result(strategy="cache"))),
    ):
        result = await fetch(
            "https://example.com", strategy="smart-cache", config=_CONFIG, no_log=True
        )
    assert isinstance(result, FetchResult)
    assert result.strategy == "cache"


async def test_smart_cache_no_fallback_on_403():
    """smart-cache: both return 403 → wayback NOT tried (not a gone resource)."""
    with (
        patch(
            "fetchquest.fetchers.make_simple",
            _mock_factory(_make_result(strategy="simple", status=403)),
        ),
        patch(
            "fetchquest.fetchers.make_ua_spoof",
            _mock_factory(_make_result(strategy="ua_spoof", status=403)),
        ),
    ):
        result = await fetch(
            "https://example.com", strategy="smart-cache", config=_CONFIG, no_log=True
        )
    assert isinstance(result, FetchError)


async def test_smart_simple_exc_ua_spoof_200():
    """simple raises exception, ua-spoof returns 200 → success."""
    with (
        patch(
            "fetchquest.fetchers.make_simple", _mock_factory_exc("simple", ConnectionError("boom"))
        ),
        patch(
            "fetchquest.fetchers.make_ua_spoof", _mock_factory(_make_result(strategy="ua_spoof"))
        ),
    ):
        result = await fetch("https://example.com", strategy="smart", config=_CONFIG, no_log=True)
    assert isinstance(result, FetchResult)
    assert result.strategy == "ua_spoof"


async def test_individual_strategy():
    """Individual strategy (non-smart) runs just that one strategy."""
    with patch.dict(
        "fetchquest.fetchers._STRATEGY_MAP",
        {"ua-spoof": _mock_factory(_make_result(strategy="ua_spoof"))},
    ):
        result = await fetch(
            "https://example.com", strategy="ua-spoof", config=_CONFIG, no_log=True
        )
    assert isinstance(result, FetchResult)
    assert result.strategy == "ua_spoof"


async def test_unknown_strategy():
    """Unknown strategy name → FetchError."""
    result = await fetch("https://example.com", strategy="nonexistent", config=_CONFIG, no_log=True)
    assert isinstance(result, FetchError)


async def test_timeout_is_hard_per_url_deadline():
    async def slow_request(url: str):
        await asyncio.sleep(1)
        return _make_result()

    slow_request.__name__ = "slow_request"
    slow_request._fetchquest_params = {}

    def slow_factory(config=None):
        return slow_request

    with patch.dict("fetchquest.fetchers._STRATEGY_MAP", {"slow": slow_factory}):
        result = await fetch(
            "https://example.com",
            strategy="slow",
            config=FetchConfig(timeout=0.01, retries=0),
            no_log=True,
        )

    assert isinstance(result, FetchError)
    assert "overall per-URL timeout exceeded after 0.01s" in result.summary()


async def test_result_ok_property():
    good = FetchResult(url="u", status_code=200, source="", strategy="x")
    assert good.ok
    redirect = FetchResult(url="u", status_code=301, source="", strategy="x")
    assert redirect.ok
    bad = FetchResult(url="u", status_code=403, source="", strategy="x")
    assert not bad.ok


# --- JS-shell detection ---


def test_looks_rendered_real_html():
    assert _looks_rendered("<html><body><p>" + "Some content. " * 10 + "</p></body></html>")


def test_looks_rendered_js_shell():
    assert not _looks_rendered(_JS_SHELL)


def test_looks_rendered_empty():
    assert not _looks_rendered("")


# --- TLS error detection ---


def test_is_tls_error_with_ssl_cert_error():
    inner = ssl.SSLCertVerificationError("cert verify failed")
    middle = Exception("connect")
    middle.__cause__ = inner
    outer = httpx.ConnectError("connect")
    outer.__cause__ = middle
    assert _is_tls_error(outer)


def test_is_tls_error_with_generic_ssl_error():
    inner = ssl.SSLError("protocol error")
    outer = httpx.ConnectError("connect")
    outer.__cause__ = inner
    assert _is_tls_error(outer)


def test_is_tls_error_false_for_dns():
    inner = OSError("Name or service not known")
    outer = httpx.ConnectError("connect")
    outer.__cause__ = inner
    assert not _is_tls_error(outer)


def test_is_tls_error_false_for_connection_refused():
    outer = httpx.ConnectError("connect")
    outer.__cause__ = ConnectionRefusedError()
    assert not _is_tls_error(outer)


# --- TLS fallback to Playwright ---


async def test_smart_tls_error_falls_back_to_playwright():
    """Both httpx strategies fail with TLS error → falls back to playwright."""
    tls_exc = httpx.ConnectError("connect")
    tls_exc.__cause__ = ssl.SSLCertVerificationError("cert verify failed")
    with (
        patch("fetchquest.fetchers.make_simple", _mock_factory_exc("simple", tls_exc)),
        patch("fetchquest.fetchers.make_ua_spoof", _mock_factory_exc("ua_spoof", tls_exc)),
        patch(
            "fetchquest.fetchers.make_playwright",
            _mock_factory(_make_result(strategy="playwright")),
        ),
    ):
        result = await fetch("https://example.com", strategy="smart", config=_CONFIG, no_log=True)
    assert isinstance(result, FetchResult)
    assert result.strategy == "playwright"


async def test_smart_non_tls_error_does_not_try_playwright():
    """Both httpx strategies fail with non-TLS error → no playwright, just FetchError."""
    dns_exc = httpx.ConnectError("connect")
    dns_exc.__cause__ = OSError("Name or service not known")
    with (
        patch("fetchquest.fetchers.make_simple", _mock_factory_exc("simple", dns_exc)),
        patch("fetchquest.fetchers.make_ua_spoof", _mock_factory_exc("ua_spoof", dns_exc)),
    ):
        result = await fetch("https://example.com", strategy="smart", config=_CONFIG, no_log=True)
    assert isinstance(result, FetchError)
