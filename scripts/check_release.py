"""Validate project version agreement and optional release-tag readiness."""

from __future__ import annotations

import argparse
import json
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def project_versions() -> dict[str, str]:
    pyproject = tomllib.loads((ROOT / "pyproject.toml").read_text())
    plugin = json.loads((ROOT / ".claude-plugin/plugin.json").read_text())
    marketplace = json.loads((ROOT / ".claude-plugin/marketplace.json").read_text())
    return {
        "pyproject.toml": pyproject["project"]["version"],
        ".claude-plugin/plugin.json": plugin["version"],
        ".claude-plugin/marketplace.json": marketplace["plugins"][0]["version"],
    }


def validate(tag: str | None = None) -> list[str]:
    versions = project_versions()
    expected = versions["pyproject.toml"]
    errors = [
        f"{path} has version {version}; expected {expected}"
        for path, version in versions.items()
        if version != expected
    ]

    if tag is not None:
        tag_version = tag.removeprefix("v")
        if tag_version != expected:
            errors.append(f"tag {tag} does not match project version {expected}")

        changelog = (ROOT / "CHANGELOG.md").read_text()
        if f"## [{expected}] -" not in changelog:
            errors.append(f"CHANGELOG.md has no dated section for {expected}")

    return errors


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--tag", help="Release tag to compare, for example v0.1.0")
    args = parser.parse_args()

    errors = validate(args.tag)
    if errors:
        for error in errors:
            print(f"error: {error}", file=sys.stderr)
        return 1

    version = project_versions()["pyproject.toml"]
    print(f"Project versions agree at {version}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
