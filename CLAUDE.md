# FetchQuest

Resilient web fetcher with a fallback chain: simple httpx → UA spoofing → Playwright. Google cache available as opt-in.

## Structure

```
src/fetchquest/       # strategies, smart chain, result types, CLI, output, logging, report
docs/                 # CLI specification
tests/                # unit tests (mock strategies, no network)
.claude-plugin/       # Claude Code plugin manifest and marketplace
skills/fetch/         # Claude Code skill wrapping the CLI
.scratchpad/claude/   # throwaway scripts and temp files (not committed)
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

## Claude Code plugin

This repo is a Claude Code plugin. Consumer repos install it with:

```bash
claude plugin marketplace add slukyano/fetchquest
claude plugin install fetchquest@fetchquest
```

Then use `/fetchquest:fetch <url>` or let Claude auto-invoke the skill.

## Commits

[Conventional Commits](https://www.conventionalcommits.org/) format: `<type>: <subject>`

Types: `feat`, `fix`, `docs`, `refactor`, `test`, `chore`, `perf`, `style`

## Testing changes

Always test end-to-end, not just unit tests:

1. **Unit tests**: `uv run pytest -v`
2. **CLI**: `uv run fetchquest <URL>` (and with `--formats`, `--output`, `--strategy`, etc.)

When verifying output, **read the actual content and check it by meaning** — assert on expected headings, keywords, and structure, not just byte lengths.

When changing strategies or the fetch chain, compare outputs across strategies to make sure the chain picks the best result.
