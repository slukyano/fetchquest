# FetchQuest

Resilient web fetcher with a fallback chain: simple httpx → UA spoofing → Playwright → Google cache.

## Structure

```
src/fetchquest/
  __init__.py      # public API: fetch()
  result.py        # FetchResult / FetchError dataclasses
  strategies.py    # individual fetch strategies
  fetchers.py      # chain orchestrator
  cli.py           # click CLI
tests/
  test_fetchers.py # chain logic tests (mock strategies, no network)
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
```

## Key conventions

- Async throughout — strategies are `async def(url) -> FetchResult`
- The chain is pluggable: pass `chain=` to `fetch()` to customize strategy order
- Tests use mock strategies (no network calls) to test chain logic
- Playwright must be installed separately: `uv run playwright install chromium`
