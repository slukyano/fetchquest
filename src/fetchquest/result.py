from __future__ import annotations

from dataclasses import dataclass, field

import html2text

_HTML_CONTENT_TYPES = {"text/html", "application/xhtml+xml"}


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
    source: str
    strategy: str
    headers: dict[str, str] = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return 200 <= self.status_code < 400

    @property
    def content_type(self) -> str:
        """MIME type of the fetched content (e.g. 'text/html')."""
        ct = self.headers.get("content-type", "")
        return ct.split(";")[0].strip().lower() if ct else ""

    @property
    def is_html(self) -> bool:
        mime = self.content_type
        if mime in _HTML_CONTENT_TYPES:
            return True
        # No content-type or generic type — sniff the source
        if not mime or mime == "application/octet-stream":
            stripped = self.source.lstrip()
            return stripped.startswith("<!") or stripped.startswith("<html")
        return False

    def to_markdown(self) -> str:
        """Convert HTML source to markdown.

        Raises ValueError if the source content is not HTML.
        """
        if not self.is_html:
            raise ValueError(
                f"Cannot convert to markdown: source is {self.content_type or 'unknown'}, not HTML"
            )
        return _make_converter().handle(self.source).strip()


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
