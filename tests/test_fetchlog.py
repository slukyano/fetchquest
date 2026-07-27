"""Tests for the fetch logging module."""

from __future__ import annotations

import json

from fetchquest.fetchlog import get_strategy_params, log_attempt


def test_log_attempt_writes_jsonl(tmp_path, monkeypatch):
    monkeypatch.setenv("FETCHQUEST_LOG_DIR", str(tmp_path))
    log_attempt(
        url="https://example.com",
        strategy="simple_request",
        params={"user_agent": "test"},
        outcome="success",
        status_code=200,
        duration_ms=42.1,
    )
    log_file = tmp_path / "fetch.log"
    assert log_file.exists()
    entry = json.loads(log_file.read_text().strip())
    assert entry["url"] == "https://example.com"
    assert entry["strategy"] == "simple_request"
    assert entry["params"] == {"user_agent": "test"}
    assert entry["outcome"] == "success"
    assert entry["status_code"] == 200
    assert entry["error"] is None
    assert entry["duration_ms"] == 42.1
    assert "timestamp" in entry


def test_log_attempt_appends(tmp_path, monkeypatch):
    monkeypatch.setenv("FETCHQUEST_LOG_DIR", str(tmp_path))
    for i in range(3):
        log_attempt(
            url=f"https://example.com/{i}",
            strategy="s",
            params={},
            outcome="success",
            duration_ms=0,
        )
    lines = (tmp_path / "fetch.log").read_text().strip().split("\n")
    assert len(lines) == 3


def test_log_attempt_error_entry(tmp_path, monkeypatch):
    monkeypatch.setenv("FETCHQUEST_LOG_DIR", str(tmp_path))
    log_attempt(
        url="https://example.com",
        strategy="simple_request",
        params={},
        outcome="error",
        error="ConnectionError: boom",
        duration_ms=10.0,
    )
    entry = json.loads((tmp_path / "fetch.log").read_text().strip())
    assert entry["outcome"] == "error"
    assert entry["error"] == "ConnectionError: boom"
    assert entry["status_code"] is None


def test_log_attempt_enabled_false(tmp_path, monkeypatch):
    monkeypatch.setenv("FETCHQUEST_LOG_DIR", str(tmp_path))
    log_attempt(
        url="https://example.com",
        strategy="s",
        params={},
        outcome="success",
        duration_ms=0,
        enabled=False,
    )
    log_file = tmp_path / "fetch.log"
    assert not log_file.exists()


def test_log_rotation(tmp_path, monkeypatch):
    monkeypatch.setenv("FETCHQUEST_LOG_DIR", str(tmp_path))
    monkeypatch.setenv("FETCHQUEST_LOG_MAX_MB", "0")  # 0 MB = always rotate
    # Write first entry
    log_attempt(url="https://a.com", strategy="s", params={}, outcome="success", duration_ms=0)
    assert (tmp_path / "fetch.log").exists()
    # Write second entry — triggers rotation since max is 0
    log_attempt(url="https://b.com", strategy="s", params={}, outcome="success", duration_ms=0)
    assert (tmp_path / "fetch.log").exists()
    assert (tmp_path / "fetch.log.1").exists()
    # The backup should have the first entry
    backup = json.loads((tmp_path / "fetch.log.1").read_text().strip())
    assert backup["url"] == "https://a.com"
    # The current log should have the second entry
    current = json.loads((tmp_path / "fetch.log").read_text().strip())
    assert current["url"] == "https://b.com"


def test_get_strategy_params_annotated():
    async def my_strategy(url: str): ...

    my_strategy._fetchquest_params = {"user_agent": "test-ua"}
    assert get_strategy_params(my_strategy) == {"user_agent": "test-ua"}


def test_get_strategy_params_unannotated():
    async def my_strategy(url: str): ...

    assert get_strategy_params(my_strategy) == {}
