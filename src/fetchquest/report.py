"""Report generation for fetchquest batch runs."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path


@dataclass
class FetchRecord:
    """One row in the report table."""

    url: str
    strategy: str | None = None  # None means FAILED
    files: list[str] = field(default_factory=list)


def write_report(
    output_dir: str,
    *,
    records: list[FetchRecord],
    strategy_name: str,
    formats: tuple[str, ...],
    started_at: datetime,
) -> Path:
    """Write report.md with YAML frontmatter and results table."""
    dir_path = Path(output_dir)
    dir_path.mkdir(parents=True, exist_ok=True)

    successes = sum(1 for r in records if r.strategy is not None)
    total = len(records)

    lines = [
        "---",
        f"date: {started_at.isoformat(timespec='seconds')}",
        f"strategy: {strategy_name}",
        f"formats: {', '.join(formats)}",
        f"status: {successes}/{total}",
        "---",
        "",
        "# Fetch Report",
        "",
        "| URL | Strategy | Files |",
        "|-----|----------|-------|",
    ]

    for rec in records:
        strat = rec.strategy or "FAILED"
        files = ", ".join(rec.files) if rec.files else "\u2014"
        lines.append(f"| {rec.url} | {strat} | {files} |")

    report_path = dir_path / "report.md"
    report_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return report_path
