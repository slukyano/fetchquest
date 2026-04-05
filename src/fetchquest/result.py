from __future__ import annotations

from dataclasses import dataclass, field

import html2text


def _make_converter() -> html2text.HTML2Text:
    h = html2text.HTML2Text()
    h.body_width = 0  # no line wrapping
    h.ignore_images = True
    h.ignore_links = False
    return h


@dataclass
class FetchResult:
    """Result of a successful fetch."""

    url: str
    status_code: int
    body: str
    strategy: str
    headers: dict[str, str] = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return 200 <= self.status_code < 400

    def to_markdown(self) -> str:
        """Convert HTML body to markdown."""
        return _make_converter().handle(self.body).strip()


@dataclass
class FetchError:
    """Aggregated errors from all strategies."""

    url: str
    errors: list[tuple[str, Exception]]

    def summary(self) -> str:
        lines = [f"All strategies failed for {self.url}:"]
        for strategy, exc in self.errors:
            lines.append(f"  [{strategy}] {type(exc).__name__}: {exc}")
        return "\n".join(lines)
