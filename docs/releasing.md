# Releasing FetchQuest

FetchQuest publishes to PyPI and GitHub from an annotated `vX.Y.Z` tag.
The 0.1.0 bootstrap release used a manual TestPyPI rehearsal and production
upload before the tag-triggered workflow was enabled.

## One-time setup

1. Create a protected GitHub environment named `pypi`.
2. Configure a pending PyPI trusted publisher (or a project publisher after the
   first release) for:
   - Owner: `slukyano`
   - Repository: `fetchquest`
   - Workflow: `release.yml`
   - Environment: `pypi`
3. After CI has run on the default branch, require the CI quality and platform
   test checks in the branch protection rules for `main`.

No PyPI API token is stored in GitHub.

## Release checklist

1. Update the version in:
   - `pyproject.toml`
   - `.claude-plugin/plugin.json`
   - `.claude-plugin/marketplace.json`
2. Move the relevant `CHANGELOG.md` entries from `Unreleased` into
   `## [X.Y.Z] - YYYY-MM-DD` and update comparison links.
3. Run:

   ```bash
   uv run ruff format --check .
   uv run ruff check .
   uv run pytest -v
   uv run python scripts/check_release.py
   uv build --no-sources
   ```

4. Merge the release preparation to `main` and confirm CI is green.
5. Create and push an annotated tag:

   ```bash
   git tag -a vX.Y.Z -m "vX.Y.Z"
   git push origin vX.Y.Z
   ```

The release workflow verifies the tag, versions, changelog, tests, source
distribution, and wheel. It then publishes to PyPI and creates the GitHub
Release. Do not create the GitHub Release manually.
