"""Tests for the fetch logging module."""

from __future__ import annotations

import json

from fetchquest.fetchlog import get_strategy_params, log_attempt
from fetchquest.fetchers import fetch
from fetchquest.result import FetchResult


_REAL_BODY = "<html><body><p>" + "Hello world. " * 20 + "</p></body></html>"


async def _succeed(url: str) -> FetchResult:
    return FetchResult(url=url, status_code=200, source=_REAL_BODY, strategy="mock_succeed")


async def _fail(url: str) -> FetchResult:
    raise ConnectionError("boom")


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


def test_get_strategy_params_annotated():
    async def my_strategy(url: str) -> FetchResult: ...
    my_strategy._fetchquest_params = {"user_agent": "test-ua"}
    assert get_strategy_params(my_strategy) == {"user_agent": "test-ua"}


def test_get_strategy_params_unannotated():
    async def my_strategy(url: str) -> FetchResult: ...
    assert get_strategy_params(my_strategy) == {}


async def test_fetch_chain_logs_success(tmp_path, monkeypatch):
    monkeypatch.setenv("FETCHQUEST_LOG_DIR", str(tmp_path))
    await fetch("https://example.com", chain=[_succeed])
    log_file = tmp_path / "fetch.log"
    assert log_file.exists()
    entry = json.loads(log_file.read_text().strip())
    assert entry["strategy"] == "_succeed"
    assert entry["outcome"] == "success"
    assert entry["status_code"] == 200
    assert entry["duration_ms"] >= 0


async def test_fetch_chain_logs_failure(tmp_path, monkeypatch):
    monkeypatch.setenv("FETCHQUEST_LOG_DIR", str(tmp_path))
    await fetch("https://example.com", chain=[_fail])
    entry = json.loads((tmp_path / "fetch.log").read_text().strip())
    assert entry["strategy"] == "_fail"
    assert entry["outcome"] == "error"
    assert "boom" in entry["error"]


async def test_fetch_chain_logs_all_attempts(tmp_path, monkeypatch):
    monkeypatch.setenv("FETCHQUEST_LOG_DIR", str(tmp_path))
    await fetch("https://example.com", chain=[_fail, _fail, _succeed])
    lines = (tmp_path / "fetch.log").read_text().strip().split("\n")
    assert len(lines) == 3
    entries = [json.loads(line) for line in lines]
    assert entries[0]["outcome"] == "error"
    assert entries[1]["outcome"] == "error"
    assert entries[2]["outcome"] == "success"
