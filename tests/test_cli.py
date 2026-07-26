"""Tests for Playwright-specific CLI behavior."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

from click.testing import CliRunner

from fetchquest.cli import main
from fetchquest.result import FetchError, FetchResult


def test_wait_for_selector_reaches_playwright_config():
    fetch_result = FetchResult(
        url="https://example.com",
        status_code=200,
        source="<html><body><div id='ready'>done</div></body></html>",
        strategy="playwright",
    )
    fetch_mock = AsyncMock(return_value=fetch_result)

    with patch("fetchquest.cli.fetch", fetch_mock):
        result = CliRunner().invoke(
            main,
            [
                "https://example.com",
                "--strategy",
                "playwright",
                "--wait-for-selector",
                "#ready",
                "--formats",
                "raw",
                "--no-log",
            ],
        )

    assert result.exit_code == 0
    config = fetch_mock.await_args.kwargs["config"]
    assert config.wait_for_selector == "#ready"


def test_unmet_selector_exits_nonzero_and_names_selector():
    selector = "#units-table-body .unavailable"
    fetch_error = FetchError(
        url="https://example.com",
        errors=[
            (
                "playwright",
                RuntimeError(
                    f"Playwright render condition not met within 1s: "
                    f"selector {selector!r}"
                ),
            )
        ],
    )

    with patch("fetchquest.cli.fetch", AsyncMock(return_value=fetch_error)):
        result = CliRunner().invoke(
            main,
            [
                "https://example.com",
                "--strategy",
                "playwright",
                "--wait-for-selector",
                selector,
                "--timeout",
                "1",
                "--no-log",
            ],
        )

    assert result.exit_code == 1
    assert "render condition not met" in result.output
    assert repr(selector) in result.output
