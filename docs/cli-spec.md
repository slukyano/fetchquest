# CLI Specification

## Usage

```
fetchquest <url> [options]
fetchquest --input FILE [options]
```

Single URL as a positional argument, or multiple URLs via `--input`.

## URL input

**Single URL** — positional argument:
```bash
fetchquest https://example.com
```

**Multiple URLs** — read from a file (or `-` for stdin), one entry per line:
```bash
fetchquest --input urls.txt --output data/
```

Each line is `<url>` or `<url> <file-prefix>`:
```
https://example.com/pricing pricing-page
https://example.com/about
https://example.com/docs/api api-docs
```

If `<file-prefix>` is omitted, the filename is inferred from the URL / response headers. Blank lines and lines starting with `#` are ignored.

## Strategies

`--strategy` selects the fetch strategy. The following strategies are available:

| Strategy | Behavior |
|----------|----------|
| `smart` (default) | Smart chain without cache fallback (see below) |
| `smart-cache` | Smart chain with Wayback lookup for resources returning 404 or 410 |
| `simple` | Plain httpx GET, default UA (`python-httpx/...`) |
| `ua-spoof` | httpx GET with browser-like UA and headers |
| `playwright` | Headless Chromium with browser UA |
| `cache` | Internet Archive Wayback Machine only |

### Smart chain logic

The `smart` and `smart-cache` strategies follow this decision tree:

1. Try `simple`. If not HTTP 200 → try `ua-spoof`.
2. If `ua-spoof` also does not return 200:
   - If the HTTP strategies encountered a TLS failure, try `playwright`.
   - With `smart-cache`, if either HTTP strategy returned 404 or 410, try the
     Wayback `cache` strategy.
   - Otherwise, or if the applicable fallback fails, fail with an error.
3. If 200 was returned (by either `simple` or `ua-spoof`):
   - If response is **not HTML** (based on Content-Type) → succeed, return the result.
   - If response **is HTML** → convert with html2text and apply the size heuristic (visible text < 50 chars after stripping tags/scripts = likely JS shell).
     - If heuristic says content looks rendered → succeed, return the result.
     - If heuristic says JS shell → fall back to `playwright` (always uses browser UA).
     - Return whatever Playwright gets (no further fallback).

### Individual strategies

When a non-smart strategy is selected, only that one strategy runs. No chain, no fallback. This is useful when the caller already knows which strategy will succeed (e.g., a bulk fetch where the first URL already determined the working strategy).


## Formats

Three output formats are available: `raw`, `text`, and `text-trim`.

| Content-Type | `raw` | `text` | `text-trim` |
|---|---|---|---|
| HTML | Original HTML | Converted to readable text via html2text | Main content extracted via trafilatura (strips nav, footer, ads, boilerplate) |
| Plain text, JSON, XML | Original content | Passed through as-is (already readable) | Passed through as-is |
| Binary (PDF, images, etc.) | Original bytes | **Error** | **Error** |

`text` is the default format. `text-trim` is useful when you want only the article/main content without surrounding boilerplate.

## Options

| Flag | Default | Description |
|------|---------|-------------|
| `--strategy` | `smart` | Strategy to use (see above) |
| `--formats` | `text` | Comma-separated list of formats: `raw`, `text`, `text-trim` |
| `--output DIR` | (none) | Output directory; each format gets a subdirectory (`DIR/raw/`, `DIR/text/`) |
| `--file-prefix PREFIX` | (none) | Prefix for auto-named file (single URL only; requires `--output`) |
| `--input FILE` | (none) | Read URLs from file (`-` for stdin); per-line format: `<url> [prefix]` |
| `--no-groups` | off | Place all output files directly in `DIR/` instead of per-format subdirectories |
| `--no-report` | off | Skip writing `report.md` to the output directory |
| `--plain-http` | `upgrade` | Plain HTTP handling: `upgrade`, `allow`, or `deny` |
| `--max-redirects` | `10` | Maximum redirects to follow (0 = disable) |
| `--timeout` | `30` | Hard per-URL deadline across strategies, waits, and capture |
| `--wait-load` | off | Playwright hard wait for the window `load` event |
| `--wait-networkidle` | off | Playwright hard wait for unfiltered network idle |
| `--wait-selector CSS` | (none) | Playwright hard wait for a visible CSS selector |
| `--render-timeout` | `3` | Best-effort automatic render-settling budget; `0` disables |
| `--retries` | `2` | Max retry attempts per strategy on transient errors |
| `--backoff` | `1.0` | Initial backoff delay in seconds (doubles each retry) |
| `--no-log` | off | Disable fetch logging for this invocation |
| `-v`, `--verbose` | off | Log strategy decisions to stderr |
| `--version` | — | Print the installed FetchQuest version and exit |

## Output behavior

**Without `--output`** (stdout mode):
- Only allowed with a single URL and a single format.
- Prints the fetched content to stdout.

**With `--output DIR`** (file mode):
- Required when using `--input` or requesting multiple formats.
- Each format gets its own subdirectory: `DIR/raw/`, `DIR/text/`, `DIR/text-trim/`. With `--no-groups`, all files go directly into `DIR/`.
- File naming:
  - **With explicit prefix** (`--file-prefix` or per-line prefix in input file): `<prefix>.<ext>`. If a file with that name already exists, append a hash: `<prefix>-<hash>.<ext>`.
  - **Without prefix** (inferred from URL / response headers): `<name>.<ext>`. If a file with that name already exists, append a hash: `<name>-<hash>.<ext>`.
  - `<hash>` is a short SHA256 of the URL, appended only to resolve collisions.
- `<ext>` for `raw`: inferred from Content-Type (e.g., `.html`, `.json`), falling back to URL path, falling back to `.html`.
- `<ext>` for `text`: always `.md`.
  - `<ext>` for `text-trim`: always `.md`.
- Prints saved file paths to stdout (one per line).
- Creates directories as needed.
- Writes `DIR/report.md` after all fetches complete (unless `--no-report`).

**Multiple URLs** (via `--input`):
- Fetched sequentially in the order given.
- On failure for a URL: prints error to stderr, continues with the next URL.
- At completion: prints summary to stderr (`Fetched N/M URLs, K failed`).

## Report

When using `--output`, fetchquest writes `DIR/report.md` after all fetches complete (suppress with `--no-report`).

```markdown
---
date: 2026-04-05T14:30:00
strategy: smart
formats: raw, text
status: 2/3
---

# Fetch Report

| URL | Strategy | Files |
|-----|----------|-------|
| https://example.com/pricing | ua-spoof | raw/pricing.html, text/pricing.md |
| https://example.com/about | simple | raw/about.html, text/about.md |
| https://example.com/broken | FAILED | — |
```

- **date**: ISO 8601 timestamp of when the run started.
- **strategy**: the `--strategy` value used for the run.
- **formats**: the `--formats` value used for the run.
- **status**: successes out of total (e.g., `2/3`, `15/15`).
- **Strategy** (column): which strategy returned the result, or `FAILED`.
- **Files**: paths relative to the output directory. `—` if failed.

## Hardening

### HTTP scheme handling

`--plain-http` controls how `http://` URLs are treated.

| Value | Behavior |
|-------|----------|
| `upgrade` (default) | Silently replace `http://` with `https://` before fetching |
| `allow` | Fetch `http://` URLs as-is |
| `deny` | Refuse to fetch `http://` URLs (exit with error) |

### Redirects

Follow redirects by default, up to a limit.

| Flag | Default | Description |
|------|---------|-------------|
| `--max-redirects` | `10` | Maximum number of redirects to follow. Set to `0` to disable redirects entirely. |

Redirect chains are followed across all httpx-based strategies (simple, ua-spoof, cache). Playwright handles redirects internally via the browser.

### Timeouts

| Flag | Default | Description |
|------|---------|-------------|
| `--timeout` | `30` | Hard per-URL deadline across all strategies, retries, waits, and capture |
| `--wait-load` | off | Additionally require Playwright's `load` state |
| `--wait-networkidle` | off | Additionally require Playwright's unfiltered `networkidle` state |
| `--wait-selector CSS` | — | Additionally require a visible CSS selector |
| `--render-timeout` | `3` | Soft automatic render budget after hard waits; `0` disables |

Every Playwright fetch hard-waits for `DOMContentLoaded`. The three optional
wait flags are additive hard conditions, share the remaining `--timeout`, and
fail the fetch if unmet. After they finish, FetchQuest uses up to
`--render-timeout` to wait for relevant requests and DOM mutations to remain
quiet and for visible loading markers to disappear. Known tracker traffic,
images, fonts, and media do not hold the soft wait open. A soft timeout captures
the best available HTML and still succeeds.

The soft wait never extends the hard deadline. If hard waits finish after 29
seconds with `--timeout 30 --render-timeout 3`, only one second remains for
automatic settling. Run `fetchquest --help` for the authoritative readiness
semantics and examples.

With `-v`, Playwright also reports browser console errors, uncaught page
exceptions, and failed browser requests.

### Retry and backoff

Fetchquest retries on transient errors (HTTP 429, 503, network timeouts) with exponential backoff.

| Flag | Default | Description |
|------|---------|-------------|
| `--retries` | `2` | Maximum retry attempts per strategy (0 = no retries) |
| `--backoff` | `1.0` | Initial backoff delay in seconds; doubles on each retry (1s → 2s → 4s) |

Retries apply per strategy attempt within the chain. If a strategy exhausts its retries, the chain moves to the next strategy. HTTP 429 responses with a `Retry-After` header use that value instead of the computed backoff (capped at 60s).

### Fetch log

Every fetch attempt is logged to `~/.local/fetchquest/fetch.log` as JSONL. Override the directory with `FETCHQUEST_LOG_DIR`.

| Setting | Default | Description |
|---------|---------|-------------|
| `FETCHQUEST_LOG_DIR` | `~/.local/fetchquest` | Directory for the log file |
| `FETCHQUEST_LOG_MAX_MB` | `50` | Maximum log file size in MB. When exceeded, the file is rotated: the current log is renamed to `fetch.log.1` (replacing any existing backup) and a new `fetch.log` is started. Only one backup is kept. |
| `--no-log` | off | Disable logging for this invocation |

## Constraints

- `--file-prefix` requires `--output` and a single URL (mutually exclusive with `--input`; use per-line prefixes in the input file instead).
- `--input` requires `--output`.
- Multiple formats require `--output`.

## Exit codes

- `0`: all URLs fetched successfully
- `1`: one or more URLs failed

## Examples

```bash
# Read a page as readable text (default)
fetchquest https://example.com

# Read raw HTML
fetchquest https://example.com --formats raw

# Save to a specific file
fetchquest https://example.com > page.md

# Save text to a directory
fetchquest https://example.com --output pages/

# Save both formats
fetchquest https://example.com --output pages/ --formats raw,text

# Save with a descriptive prefix
fetchquest https://example.com --output pages/ --file-prefix pricing

# Force Playwright
fetchquest https://example.com --strategy playwright

# Bulk fetch from a file
fetchquest --input urls.txt --output data/

# Bulk fetch with both formats and cache fallback
fetchquest --input urls.txt --output data/ --formats raw,text --strategy smart-cache

# Pipe URLs inline
cat <<EOF | fetchquest --input - --output data/
https://example.com/a page-a
https://example.com/b page-b
EOF
```
