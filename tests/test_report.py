"""Tests for report generation."""

from __future__ import annotations

from datetime import datetime, timezone

from fetchquest.report import FetchRecord, write_report


def test_write_report_creates_file(tmp_path):
    records = [
        FetchRecord(url="https://a.com", strategy="simple", files=["raw/a.html", "text/a.md"]),
        FetchRecord(url="https://b.com"),  # failed
    ]
    path = write_report(
        str(tmp_path),
        records=records,
        strategy_name="smart",
        formats=("raw", "text"),
        started_at=datetime(2026, 4, 5, 14, 30, 0, tzinfo=timezone.utc),
    )
    assert path.exists()
    content = path.read_text()
    assert "strategy: smart" in content
    assert "formats: raw, text" in content
    assert "status: 1/2" in content
    assert "https://a.com" in content
    assert "https://b.com" in content
    assert "FAILED" in content
    assert "raw/a.html" in content


def test_write_report_all_succeed(tmp_path):
    records = [
        FetchRecord(url="https://a.com", strategy="simple", files=["raw/a.html"]),
        FetchRecord(url="https://b.com", strategy="ua_spoof", files=["raw/b.html"]),
    ]
    path = write_report(
        str(tmp_path),
        records=records,
        strategy_name="smart",
        formats=("raw",),
        started_at=datetime(2026, 4, 5, 14, 30, 0, tzinfo=timezone.utc),
    )
    content = path.read_text()
    assert "status: 2/2" in content
    assert "FAILED" not in content
