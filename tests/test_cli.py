"""Tests for Playwright-specific CLI behavior."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

from click.testing import CliRunner

from fetchquest.cli import main
from fetchquest.result import FetchError, FetchResult


def test_playwright_wait_options_reach_config():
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
                "--wait-load",
                "--wait-networkidle",
                "--wait-selector",
                "#ready",
                "--render-timeout",
                "4",
                "--formats",
                "raw",
                "--no-log",
            ],
        )

    assert result.exit_code == 0
    config = fetch_mock.await_args.kwargs["config"]
    assert config.wait_for_load
    assert config.wait_for_network_idle
    assert config.wait_for_selector == "#ready"
    assert config.render_timeout == 4


def test_unmet_selector_exits_nonzero_and_names_selector():
    selector = "#units-table-body .unavailable"
    fetch_error = FetchError(
        url="https://example.com",
        errors=[
            (
                "playwright",
                RuntimeError(f"Playwright hard wait timed out after 1s: selector {selector!r}"),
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
                "--wait-selector",
                selector,
                "--timeout",
                "1",
                "--no-log",
            ],
        )

    assert result.exit_code == 1
    assert "hard wait timed out" in result.output
    assert repr(selector) in result.output


def test_help_documents_hard_and_soft_waits():
    result = CliRunner().invoke(main, ["--help"])

    assert result.exit_code == 0
    assert "Every Playwright fetch first hard-waits for DOMContentLoaded" in result.output
    assert "--wait-load" in result.output
    assert "--wait-networkidle" in result.output
    assert "--wait-selector CSS" in result.output
    assert "--render-timeout" in result.output
    assert "soft timeout" in result.output.lower()
    assert "still succeeds" in result.output


def test_version_option_reports_package_version():
    result = CliRunner().invoke(main, ["--version"])

    assert result.exit_code == 0
    assert result.output == "fetchquest, version 0.1.0\n"
