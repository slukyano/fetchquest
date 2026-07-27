# FetchQuest

The web fetcher that always finds a way.

Automatically tries multiple strategies until one succeeds: plain HTTP, browser-like headers, and headless Chromium. An opt-in cache strategy can recover archived copies of resources that are gone from their original server. Detects JS-rendered pages and escalates to a real browser when needed.

## Prerequisites

- [uv](https://docs.astral.sh/uv/) (recommended package manager)
- Python 3.14+
- Playwright Chromium (one-time install):
  ```bash
  uvx playwright install chromium
  ```

## Quick start

### CLI

```bash
# Fetch a page as readable text
uvx --from git+https://github.com/slukyano/fetchquest fetchquest https://example.com

# Save both raw HTML and text to a directory
uvx --from git+https://github.com/slukyano/fetchquest fetchquest https://example.com --output pages/ --formats raw,text

# Bulk fetch from a file
uvx --from git+https://github.com/slukyano/fetchquest fetchquest --input urls.txt --output data/
```

### Claude Code plugin

FetchQuest is a [Claude Code plugin](https://docs.anthropic.com/en/docs/claude-code/plugins) that acts as a reliable replacement for WebFetch. Install it once and Claude will use it automatically when WebFetch fails, pages are JS-rendered, or raw HTML needs to be preserved.

```bash
claude plugin marketplace add slukyano/fetchquest
claude plugin install fetchquest@fetchquest
```

## How it works

Many websites block simple HTTP requests — returning 403s, CAPTCHAs, or empty JS shells instead of content. FetchQuest handles this automatically with a **smart strategy chain**:

1. **Try a plain request.** Fast and lightweight. Works for most pages.
2. **Try with browser-like headers.** Spoofs a real browser's User-Agent and security headers. Gets past basic bot detection.
3. **Check for JS shells.** If the response is HTML but has no visible text (just `<div id="root">` and script tags), the page is a single-page app that needs JavaScript to render.
4. **Fall back to headless Chromium.** Launches a real browser via Playwright, waits for the page to render, and returns the fully-loaded HTML.

The Internet Archive Wayback Machine is available through `--strategy smart-cache`. It is consulted only when the original resource returns 404 or 410, not for blocked or transient requests.

Each strategy retries on transient errors (429, 503, timeouts) with exponential backoff before giving up.

## CLI reference

### Strategies

| Strategy | Behavior |
|----------|----------|
| `smart` (default) | Try simple → ua-spoof; detect JS shells and fall back to Playwright |
| `smart-cache` | Same as smart, plus Wayback lookup for resources returning 404 or 410 |
| `simple` | Plain httpx GET |
| `ua-spoof` | httpx GET with browser-like headers |
| `playwright` | Headless Chromium |
| `cache` | Internet Archive Wayback Machine |

### Formats

| Format | Behavior |
|--------|----------|
| `text` (default) | HTML → readable text via html2text; plain text/JSON → pass through; binary → error |
| `text-trim` | Main content via trafilatura, without navigation, footers, ads, or other boilerplate |
| `raw` | Original response body as-is |

### Options

| Flag | Default | Description |
|------|---------|-------------|
| `--strategy` | `smart` | Fetch strategy |
| `--formats` | `text` | Comma-separated combination of `raw`, `text`, and `text-trim` |
| `--output DIR` | — | Save to directory (required for multi-URL or multi-format) |
| `--file-prefix` | — | Prefix for auto-named file (single URL only) |
| `--input FILE` | — | Read URLs from file (`-` for stdin); per-line: `<url> [prefix]` |
| `--no-groups` | off | All files in output dir instead of per-format subdirs |
| `--no-report` | off | Skip writing `report.md` |
| `--plain-http` | `upgrade` | Handle `http://` URLs: `upgrade`, `allow`, or `deny` |
| `--max-redirects` | `10` | Maximum redirects to follow |
| `--timeout` | `30` | Hard per-URL deadline across strategies, waits, and capture |
| `--wait-load` | off | Playwright hard wait for the window `load` event |
| `--wait-networkidle` | off | Playwright hard wait for unfiltered network idle |
| `--wait-selector CSS` | — | Playwright hard wait for a visible CSS selector |
| `--render-timeout` | `3` | Best-effort automatic render-settling budget; `0` disables |
| `--retries` | `2` | Max retries per strategy on transient errors |
| `--backoff` | `1.0` | Initial backoff delay in seconds (doubles each retry) |
| `--no-log` | off | Disable fetch logging |
| `-v` | off | Log strategy decisions to stderr |

### Examples

```bash
# Readable text to stdout
fetchquest https://example.com

# Raw HTML to stdout
fetchquest https://example.com --formats raw

# Extract only the main article content
fetchquest https://example.com --formats text-trim

# Save to a specific file
fetchquest https://example.com > page.md

# Save both formats with a prefix
fetchquest https://example.com --output pages/ --formats raw,text --file-prefix pricing

# Force Playwright
fetchquest https://example.com --strategy playwright

# Wait for JavaScript-rendered content
fetchquest https://example.com --strategy playwright --wait-selector '#results tr'

# Bulk fetch with cache fallback
fetchquest --input urls.txt --output data/ --formats raw,text --strategy smart-cache

# Pipe URLs inline
cat <<EOF | fetchquest --input - --output data/
https://example.com/a page-a
https://example.com/b page-b
EOF
```

## Fetch log

Every fetch attempt is logged to `~/.local/fetchquest/fetch.log` as JSONL. Log rotates at 50 MB (configurable via `FETCHQUEST_LOG_MAX_MB`). Override the directory with `FETCHQUEST_LOG_DIR`. Disable per-run with `--no-log`.

## Development

```bash
uv sync --all-groups          # install deps
uv run pytest -v              # run tests
uv run ruff check .           # lint
```

Tests use mock strategies with no network calls. See `docs/cli-spec.md` for the full specification.
