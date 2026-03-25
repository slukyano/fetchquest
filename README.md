# FetchQuest

Resilient web fetcher with a fallback chain. When one method fails, it automatically tries the next:

**simple httpx → UA spoofing → Playwright** (Google cache available as opt-in)

## Install

Requires Python 3.14+.

### Run anywhere with uvx (no install)

```bash
uvx --from git+https://github.com/slukyano/fetchquest fetchquest https://example.com
```

For the Playwright strategy, install Chromium once per machine:

```bash
uvx playwright install chromium
```

### From source

```bash
uv sync --all-groups
uv run playwright install chromium
```

## CLI usage

```bash
# with uvx
uvx --from git+https://github.com/slukyano/fetchquest fetchquest https://example.com

# from source
uv run fetchquest https://example.com
```

Options:

| Flag | Description |
|------|-------------|
| `-v`, `--verbose` | Debug logging, shows which strategy succeeded |
| `-o`, `--output FILE` | Write body to a file instead of stdout |
| `--output-dir DIR` | Save to an auto-named file in this directory (file mode) |
| `--file-prefix PREFIX` | Descriptive prefix for the auto-named file |
| `--headers` | Print response headers to stderr |
| `--cache` | Include Google web cache as a fallback strategy |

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
| 4 | `google_cache_request` | Fetches Google's cached version of the page (**opt-in**: `--cache` in CLI, `use_cache` in MCP) |

Each strategy returns a `FetchResult` on success or raises on failure. The chain orchestrator collects all errors and returns a `FetchError` if every strategy fails.

## MCP server

FetchQuest can run as an [MCP](https://modelcontextprotocol.io/) server, letting Claude Code (or any MCP client) fetch web pages as a tool.

```bash
uv run fetchquest-mcp   # starts stdio server
```

### Claude Code setup

```bash
# from GitHub (works on any machine)
claude mcp add fetchquest -- uvx --from git+https://github.com/slukyano/fetchquest fetchquest-mcp

# from source checkout
claude mcp add fetchquest -- uv --directory /path/to/fetchquest run fetchquest-mcp
```

The server exposes a single `fetch_url` tool that accepts a URL and returns the page content along with which strategy succeeded and the HTTP status code.

## Fetch log

Every fetch attempt is logged to `~/.local/fetchquest/fetch.log` as JSONL. Each entry records the strategy, its parameters, the URL, outcome, HTTP status, error details, and duration in milliseconds.

```bash
cat ~/.local/fetchquest/fetch.log | python -m json.tool --no-ensure-ascii
```

Override the log directory with `FETCHQUEST_LOG_DIR`:

```bash
FETCHQUEST_LOG_DIR=/tmp/fq-logs fetchquest https://example.com
```

## Development

```bash
uv run pytest -v          # run tests
uv run ruff check .       # lint
```

Tests use mock strategies with no network calls.
