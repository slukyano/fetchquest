# FetchQuest

Resilient web fetcher with a fallback chain. When one method fails, it automatically tries the next:

**simple httpx → UA spoofing → Playwright → Google cache**

## Install

Requires Python 3.14+.

```bash
uv sync --all-groups
uv run playwright install chromium  # needed for the Playwright strategy
```

## CLI usage

```bash
uv run fetchquest https://example.com
```

Options:

| Flag | Description |
|------|-------------|
| `-v`, `--verbose` | Debug logging, shows which strategy succeeded |
| `-o`, `--output FILE` | Write body to a file instead of stdout |
| `--headers` | Print response headers to stderr |

## Library usage

```python
import asyncio
from fetchquest import fetch

result = asyncio.run(fetch("https://example.com"))

if result.ok:
    print(result.body)
    print(result.strategy)   # which strategy succeeded
    print(result.status_code)
    print(result.headers)
```

### Custom strategy chain

```python
from fetchquest.fetchers import fetch
from fetchquest.strategies import simple_request, playwright_request

result = await fetch(url, chain=[simple_request, playwright_request])
```

## Strategies

| # | Strategy | How it works |
|---|----------|--------------|
| 1 | `simple_request` | Plain `httpx` GET with default headers |
| 2 | `ua_spoof_request` | `httpx` GET with browser-like `User-Agent` and headers |
| 3 | `playwright_request` | Full headless Chromium via Playwright (waits for network idle) |
| 4 | `google_cache_request` | Fetches Google's cached version of the page |

Each strategy returns a `FetchResult` on success or raises on failure. The chain orchestrator collects all errors and returns a `FetchError` if every strategy fails.

## MCP server

FetchQuest can run as an [MCP](https://modelcontextprotocol.io/) server, letting Claude Code (or any MCP client) fetch web pages as a tool.

```bash
uv run fetchquest-mcp   # starts stdio server
```

### Claude Code setup

```bash
claude mcp add fetchquest -- uv --directory /path/to/fetchquest run fetchquest-mcp
```

The server exposes a single `fetch_url` tool that accepts a URL and returns the page content along with which strategy succeeded and the HTTP status code.

## Development

```bash
uv run pytest -v          # run tests
uv run ruff check .       # lint
```

Tests use mock strategies with no network calls.
