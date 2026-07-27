# 0001 — Publish Python releases through PyPI

- Status: Accepted
- Date: 2026-07-26

## Context

Installing directly from a Git repository is useful during development but does
not provide an immutable package index release, simple `uvx fetchquest` usage,
or a standard provenance path for Python users. FetchQuest also exposes a
Claude Code plugin whose manifest version must remain aligned with the Python
package.

## Decision

The 0.1.0 bootstrap release is rehearsed on TestPyPI and published manually with
maintainer-held credentials. Its exact wheel and source distribution are then
attached to a GitHub Release, followed by a clean production-PyPI install smoke
test.

Subsequent version tags publish the source distribution and wheel to PyPI
through GitHub Actions trusted publishing. After PyPI succeeds, the same
workflow creates a GitHub Release containing those artifacts and release notes
extracted from the changelog.

Release versions must agree across `pyproject.toml`,
`.claude-plugin/plugin.json`, and `.claude-plugin/marketplace.json`.

## Consequences

- Released users can run `uvx fetchquest`.
- The first release proves the complete index/install path before automation is
  enabled.
- Publishing requires a protected `pypi` GitHub environment and a matching PyPI
  trusted-publisher configuration.
- A release tag fails before publication when versions or changelog entries are
  inconsistent.
- Development installs from Git remain available before the first release and
  for testing unreleased changes.
