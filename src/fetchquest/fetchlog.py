"""Structured fetch-attempt logging to ~/.local/fetchquest/fetch.log (JSONL)."""

from __future__ import annotations

import json
import logging
import os
import time
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

log = logging.getLogger("fetchquest")

_MAX_MB_DEFAULT = 50


def _log_dir() -> Path:
    env = os.environ.get("FETCHQUEST_LOG_DIR")
    if env:
        return Path(env)
    return Path.home() / ".local" / "fetchquest"


def _log_path() -> Path:
    d = _log_dir()
    d.mkdir(parents=True, exist_ok=True)
    return d / "fetch.log"


def _maybe_rotate(path: Path) -> None:
    """Rotate log file if it exceeds FETCHQUEST_LOG_MAX_MB."""
    max_bytes = int(os.environ.get("FETCHQUEST_LOG_MAX_MB", _MAX_MB_DEFAULT)) * 1024 * 1024
    try:
        if path.exists() and path.stat().st_size >= max_bytes:
            backup = path.with_name("fetch.log.1")
            path.rename(backup)
    except OSError:
        pass


def log_attempt(
    *,
    url: str,
    strategy: str,
    params: dict[str, Any],
    outcome: str,
    status_code: int | None = None,
    error: str | None = None,
    duration_ms: float,
    enabled: bool = True,
) -> None:
    """Append a single JSONL entry to the fetch log.

    Parameters
    ----------
    url: The target URL.
    strategy: Strategy function name (e.g. "simple_request").
    params: Strategy-specific configuration (UA string, browser flags, …).
    outcome: One of "success", "error", "unrendered_js", "non_200".
    status_code: HTTP status when available.
    error: Error description when the attempt failed.
    duration_ms: Wall-clock time for this attempt.
    enabled: If False, skip logging (for --no-log).
    """
    if not enabled:
        return
    entry = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "url": url,
        "strategy": strategy,
        "params": params,
        "outcome": outcome,
        "status_code": status_code,
        "error": error,
        "duration_ms": round(duration_ms, 1),
    }
    try:
        path = _log_path()
        _maybe_rotate(path)
        with open(path, "a") as f:
            f.write(json.dumps(entry, separators=(",", ":")) + "\n")
    except OSError:
        log.debug("Failed to write fetch log entry", exc_info=True)


@contextmanager
def timed():
    """Context manager that yields a callable returning elapsed ms."""
    t0 = time.monotonic()

    class _Timer:
        @property
        def ms(self) -> float:
            return (time.monotonic() - t0) * 1000

    yield _Timer()


def get_strategy_params(strategy: Any) -> dict[str, Any]:
    """Return the log-relevant params attached to a strategy, or {}."""
    return dict(getattr(strategy, "_fetchquest_params", {}))
