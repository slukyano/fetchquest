# FetchQuest

Resilient web fetcher with a fallback chain: simple httpx → UA spoofing → Playwright. Google cache available as opt-in.

## Structure

```
src/fetchquest/
  __init__.py      # public API: fetch()
  result.py        # FetchResult / FetchError dataclasses
  strategies.py    # individual fetch strategies
  fetchers.py      # chain orchestrator
  fetchlog.py      # JSONL fetch-attempt logging (~/.local/fetchquest/fetch.log)
  cli.py           # click CLI
  mcp_server.py    # MCP server for Claude Code integration
tests/
  test_fetchers.py # chain logic tests (mock strategies, no network)
  test_fetchlog.py # fetch log tests (tmp dir, no network)
  test_mcp_server.py # MCP tool tests (mock fetch, no network)
```

## Build & dev

- **Package manager**: uv
- **Python**: >=3.14
- **Build backend**: uv_build

```bash
uv sync --all-groups      # install all deps
uv run pytest -v          # run tests
uv run fetchquest <URL>   # run CLI
uv run ruff check .       # lint
uv run fetchquest-mcp     # run MCP server (stdio)
```

## MCP integration

The MCP server exposes a `fetch_url` tool over stdio. To use with Claude Code:

```bash
# from GitHub (any machine)
claude mcp add fetchquest -- uvx --from git+https://github.com/slukyano/fetchquest fetchquest-mcp

# from source checkout
claude mcp add fetchquest -- uv --directory /path/to/fetchquest run fetchquest-mcp
```

## Commits

[Conventional Commits](https://www.conventionalcommits.org/) format: `<type>(<optional scope>): <subject>`

Types: `feat`, `fix`, `docs`, `refactor`, `test`, `chore`, `perf`, `style`

- Scopes match top-level directories or logical components; omit for cross-cutting changes
- No Claude attribution unless Claude helped write code in that commit
- If Claude helped, add: `Co-Authored-By: Claude <model> <version> <noreply@anthropic.com>`

## Scratchpad

When you need to run exploratory/throwaway scripts, create files under `.scratchpad/claude/` and run them with `uv run python .scratchpad/claude/<script>.py`. Do NOT inline large scripts as bash -c parameters.

## Testing changes

Always test end-to-end through **all three user-facing surfaces**, not just unit tests:

1. **Unit tests**: `uv run pytest -v`
2. **API**: call `fetch()` / `result.to_markdown()` directly in a `.scratchpad/claude/` script
3. **CLI**: `uv run fetchquest <URL>` (and with `-f markdown`, `--output-dir`, etc.)
4. **MCP**: use `.scratchpad/claude/` script with `mcp.ClientSession` to call `fetch_url` and verify the saved file(s)

When verifying output, **read the actual content and check it by meaning** — assert on expected headings, keywords, and structure, not just byte lengths. For example, assert that the markdown contains "Growing your career" rather than just `len(md) > 0`.

When changing strategies or the fetch chain, compare outputs across strategies to make sure the chain picks the best result.

## Key conventions

- Async throughout — strategies are `async def(url) -> FetchResult`
- The chain is pluggable: pass `chain=` to `fetch()` to customize strategy order
- Tests use mock strategies (no network calls) to test chain logic
- Playwright must be installed separately: `uv run playwright install chromium`
