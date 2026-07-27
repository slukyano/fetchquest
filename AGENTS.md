# FetchQuest

## Repository overview

FetchQuest is a resilient web fetcher with a fallback chain from plain httpx
through browser-like headers to Playwright. The opt-in cache strategy uses the
Internet Archive Wayback Machine for resources that return 404 or 410.

## Commands

```bash
uv sync --all-groups
uv run pytest -v
uv run ruff check .
uv run ruff format --check .
uv build --no-sources
uv run fetchquest <URL>
```

## Architecture

- `src/fetchquest/strategies.py` contains the individual HTTP, Playwright, and
  Wayback strategies.
- `src/fetchquest/fetchers.py` composes strategies into the smart fallback
  chains.
- `src/fetchquest/cli.py`, `output.py`, `report.py`, and `fetchlog.py` implement
  the command-line and output surfaces.
- `docs/cli-spec.md` is the product-level CLI specification.
- `CHANGELOG.md` tracks user-visible changes; `CONTRIBUTING.md` defines the
  contributor workflow and validation gates.
- `.claude-plugin/` and `skills/fetch/` expose FetchQuest as a Claude Code
  plugin.

## Constraints and gotchas

- The default pytest configuration excludes tests marked `network`; run
  `uv run pytest -v -m network` explicitly for those tests.
- `smart-cache` consults Wayback only after an original resource returns 404 or
  410. It is not a general fallback for blocked or transient requests.
- Use `.scratchpad/` for throwaway scripts and temporary files; it is ignored.

## Verification

Always test changes end to end:

1. Run `uv run pytest -v`.
2. Run `uv run ruff check .` and `uv run ruff format --check .`.
3. Exercise the CLI with `uv run fetchquest <URL>` and the affected options.
4. Read fetched content and check expected headings, keywords, and structure,
   rather than validating only byte lengths.
5. When changing strategies or the smart chain, compare results across
   strategies and confirm the chain selects the best result.
6. When changing packaging or project metadata, run `uv build --no-sources`
   and the package smoke test described in `CONTRIBUTING.md`.

## Stack

- Python 3.14
- uv package and environment management
- uv_build build backend
- Click CLI
- pytest
- Ruff
- `src/` package layout

## Commit and review conventions

Use Conventional Commits: `<type>(<optional scope>): <subject>`.

Allowed types: `feat`, `fix`, `docs`, `refactor`, `test`, `chore`, `perf`, and
`style`.
