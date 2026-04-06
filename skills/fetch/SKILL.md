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
| `-f raw` | Original HTML |
| `-f markdown` | Markdown (**default**) |
| `-f raw -f markdown` | Both (requires `--output-dir`) |
| `--output-dir DIR` | Auto-named files in `DIR/raw/` and `DIR/markdown/` |
| `--file-prefix PREFIX` | Prefix for auto-named files |
| `-o FILE` | Exact file path (single format) |
| `--cache` | Add Google web cache as last-resort fallback |
| `-v` | Show which strategy succeeded (stderr) |

## Single fetch

```bash
# Markdown to stdout
uvx --from 'git+https://github.com/slukyano/fetchquest' fetchquest https://example.com

# Save both formats
uvx --from 'git+https://github.com/slukyano/fetchquest' fetchquest https://example.com --output-dir data/ --file-prefix example -f raw -f markdown
```

Exit code 1 = all strategies failed (error on stderr). Do not fall back to WebFetch or curl.

## Bulk fetch

Run fetchquest for each URL sequentially. One failure should not abort the batch — log and continue. Check for existing files before fetching to avoid duplicates.
