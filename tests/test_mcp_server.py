"""Tests for the MCP server tool."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

from fetchquest.mcp_server import fetch_url
from fetchquest.result import FetchError, FetchResult


async def test_successful_fetch_saves_file(tmp_path):
    mock_result = FetchResult(
        url="https://example.com",
        status_code=200,
        source="<html>Hello</html>",
        strategy="simple_request",
        headers={"content-type": "text/html"},
    )
    with patch("fetchquest.mcp_server.fetch", new_callable=AsyncMock, return_value=mock_result):
        text = await fetch_url("https://example.com", str(tmp_path), "my-page")

    assert "Strategy: simple_request" in text
    assert "Status: 200" in text
    assert "File:" in text
    assert "my-page-" in text
    assert ".html" in text
    # Body should NOT be in the response
    assert "<html>Hello</html>" not in text
    # File should exist on disk in the raw/ subdirectory
    raw_dir = tmp_path / "raw"
    assert raw_dir.is_dir()
    files = list(raw_dir.iterdir())
    assert len(files) == 1
    assert files[0].read_text() == "<html>Hello</html>"


async def test_fetch_url_invalid_format(tmp_path):
    text = await fetch_url("https://example.com", str(tmp_path), "x", formats="bogus")
    assert text.startswith("Error:")
    assert "invalid format" in text


async def test_failed_fetch_returns_error_summary():
    mock_error = FetchError(
        url="https://example.com",
        errors=[("simple_request", ConnectionError("refused"))],
    )
    with patch("fetchquest.mcp_server.fetch", new_callable=AsyncMock, return_value=mock_error):
        text = await fetch_url("https://example.com", "/tmp", "x")

    assert text.startswith("Error:")
    assert "refused" in text


async def test_response_includes_url_and_size(tmp_path):
    mock_result = FetchResult(
        url="https://example.com/page",
        status_code=200,
        source="content",
        strategy="ua_spoof_request",
    )
    with patch("fetchquest.mcp_server.fetch", new_callable=AsyncMock, return_value=mock_result):
        text = await fetch_url("https://example.com/page", str(tmp_path), "pg")

    assert "URL: https://example.com/page" in text
    assert "Size: 7 bytes" in text
