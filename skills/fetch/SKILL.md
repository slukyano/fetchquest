---
name: fetch
description: >
  Resilient web fetcher with automatic fallback strategies.
  Use instead of WebFetch when WebFetch fails, for JS-rendered pages, or when need to fetch in multiple formats.
---

# Fetch

```bash
uvx --from 'git+https://github.com/slukyano/fetchquest' fetchquest <url> [options]
```

| Flag | Effect |
|------|--------|
| `--formats` | Comma-separated combination of `text` (default), `text-trim`, and `raw` |
| `--output DIR` | Save to directory (per-format subdirs: `DIR/raw/`, `DIR/text/`) |
| `--file-prefix` | Prefix for auto-named files (single URL) |
| `--input FILE` | Read URLs from file (`-` for stdin); per-line: `<url> [prefix]` |
| `--strategy` | `smart` (default), `smart-cache`, `simple`, `ua-spoof`, `playwright`, `cache` |
| `--wait-load` | Playwright hard wait for the window `load` event |
| `--wait-networkidle` | Playwright hard wait for unfiltered network idle |
| `--wait-selector` | Playwright hard wait for a visible CSS selector |
| `--render-timeout` | Best-effort automatic render-settling budget; `0` disables |
| `--no-groups` | All files in output dir (no subdirs) |
| `--no-report` | Skip report.md |
| `--plain-http` | `upgrade` (default), `allow`, `deny` |
| `-v` | Show strategy decisions (stderr) |

## Single fetch

Direct replacement for WebFetch. Use when you need to read or save one page — especially when WebFetch returns blocked/empty content, the page is JS-rendered, or you need the raw HTML preserved alongside readable text.

```bash
# Readable text to stdout (like WebFetch, but more reliable)
uvx --from 'git+https://github.com/slukyano/fetchquest' fetchquest https://example.com

# Wait for JavaScript-rendered content
uvx --from 'git+https://github.com/slukyano/fetchquest' fetchquest https://example.com --strategy playwright --wait-selector '#results tr'

# Extract only the main article content
uvx --from 'git+https://github.com/slukyano/fetchquest' fetchquest https://example.com --formats text-trim

# Save both formats
uvx --from 'git+https://github.com/slukyano/fetchquest' fetchquest https://example.com --output data/ --formats raw,text --file-prefix example
```

Exit code 1 = all strategies failed (error on stderr). Do not fall back to WebFetch or curl.

## Bulk fetch

Use when downloading many pages at once (e.g., a list of URLs from a search task). Handles errors per-URL without aborting, and writes a `report.md` summarizing results.

```bash
cat <<EOF | uvx --from 'git+https://github.com/slukyano/fetchquest' fetchquest --input - --output data/ --formats raw,text
https://example.com/a page-a
https://example.com/b page-b
EOF
```

One failure does not abort the batch. Exit code 1 if any URL failed, 0 if all succeeded.
