"""Tests for the MCP server tool."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

from fetchquest.mcp_server import fetch_url
from fetchquest.result import FetchError, FetchResult


async def test_successful_fetch_returns_body_and_metadata():
    mock_result = FetchResult(
        url="https://example.com",
        status_code=200,
        body="<html>Hello</html>",
        strategy="simple_request",
    )
    with patch("fetchquest.mcp_server.fetch", new_callable=AsyncMock, return_value=mock_result):
        text = await fetch_url("https://example.com")

    assert "Strategy: simple_request" in text
    assert "Status: 200" in text
    assert "<html>Hello</html>" in text


async def test_failed_fetch_returns_error_summary():
    mock_error = FetchError(
        url="https://example.com",
        errors=[("simple_request", ConnectionError("refused"))],
    )
    with patch("fetchquest.mcp_server.fetch", new_callable=AsyncMock, return_value=mock_error):
        text = await fetch_url("https://example.com")

    assert text.startswith("Error:")
    assert "refused" in text


async def test_url_included_in_response():
    mock_result = FetchResult(
        url="https://example.com/page",
        status_code=200,
        body="content",
        strategy="ua_spoof_request",
    )
    with patch("fetchquest.mcp_server.fetch", new_callable=AsyncMock, return_value=mock_result):
        text = await fetch_url("https://example.com/page")

    assert "URL: https://example.com/page" in text
