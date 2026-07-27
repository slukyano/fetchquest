# Contributing to FetchQuest

Bug reports, documentation improvements, new test cases, and focused code
changes are welcome through GitHub issues and pull requests.

## Getting started

FetchQuest uses Python 3.14, uv, pytest, and Ruff.

```bash
uv sync --all-groups
uv run fetchquest --help
```

The Playwright strategy also needs Chromium:

```bash
uv run playwright install chromium
```

## Repository map

- `src/fetchquest/` — strategies, fallback chains, result types, CLI, output,
  reporting, and fetch logging.
- `tests/` — deterministic unit tests plus explicitly marked network tests.
- `docs/cli-spec.md` — authoritative product-level CLI behavior.
- `.claude-plugin/` and `skills/fetch/` — Claude Code plugin surfaces.
- `scripts/` — release and project-metadata checks.

## Before submitting

Run the same deterministic gates as CI:

```bash
uv run ruff format --check .
uv run ruff check .
uv run pytest -v
uv run python scripts/check_release.py
uv build --no-sources
uv run --isolated --no-project --with dist/*.whl tests/smoke_test.py
uv run --isolated --no-project --with dist/*.tar.gz tests/smoke_test.py
```

Use `uv run ruff format .` and `uv run ruff check --fix .` to apply safe
formatting and lint fixes.

## Network and browser verification

The default test suite makes no network calls. Real-network tests are kept
separate because public sites change and can be temporarily unavailable:

```bash
FETCHQUEST_LOG_DIR=.scratchpad/fetch-log uv run pytest -m network -v
```

Changes to strategies or the smart chain should also be exercised through the
CLI. Read the fetched content and check expected headings, keywords, and
structure; byte length alone is not sufficient. Compare relevant strategies and
confirm that the chain selects the best result.

## Documentation

- Update `docs/cli-spec.md` whenever CLI behavior changes. A test checks that
  every long CLI option appears in the specification.
- Keep the README focused on installation, core behavior, and common usage.
- Update `skills/fetch/SKILL.md` when an option materially affects agent use.
- Add user-visible changes to `CHANGELOG.md` under `Unreleased`. Internal-only
  refactors, tests, and CI changes do not require entries.

## Commits and pull requests

Use Conventional Commits:
`<type>(<optional scope>): <subject>`.

Allowed types are `feat`, `fix`, `docs`, `refactor`, `test`, `chore`, `perf`,
and `style`. Keep pull requests focused, explain user-visible behavior changes,
and keep all gates green.

## Releases

Maintainers should follow [`docs/releasing.md`](docs/releasing.md). Contributors
do not need to update version fields or create tags.
