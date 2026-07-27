"""Extract one released version's notes from CHANGELOG.md."""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def release_notes(version: str) -> str:
    changelog = (ROOT / "CHANGELOG.md").read_text()
    normalized = version.removeprefix("v")
    pattern = re.compile(
        rf"^## \[{re.escape(normalized)}\](?: - [^\n]+)?\n\n"
        r"(?P<body>.*?)(?=^## \[|^\[[^\]]+\]:|\Z)",
        re.MULTILINE | re.DOTALL,
    )
    match = pattern.search(changelog)
    if match is None:
        raise ValueError(f"no changelog section found for {normalized}")
    return match.group("body").strip()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("version", help="Version or tag, for example 0.1.0 or v0.1.0")
    args = parser.parse_args()

    try:
        print(release_notes(args.version))
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
