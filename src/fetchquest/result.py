from __future__ import annotations

from dataclasses import dataclass, field

import html2text
import trafilatura

_HTML_CONTENT_TYPES = {"text/html", "application/xhtml+xml"}
_TEXT_LIKE_TYPES = {"application/json", "application/xml", "application/xhtml+xml"}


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

    @property
    def is_text_like(self) -> bool:
        """True for text/*, application/json, application/xml, etc."""
        mime = self.content_type
        if mime.startswith("text/"):
            return True
        return mime in _TEXT_LIKE_TYPES

    @property
    def is_binary(self) -> bool:
        """True for known non-text content types (images, PDFs, etc.)."""
        mime = self.content_type
        if not mime:
            return False
        return not self.is_html and not self.is_text_like

    def to_text(self) -> str:
        """Convert to readable text.

        HTML is converted via html2text. Plain text, JSON, XML are passed
        through as-is. Binary content types raise ValueError.
        """
        if self.is_html:
            return _make_converter().handle(self.source).strip()
        if self.is_binary:
            raise ValueError(
                f"cannot convert `{self.content_type}` to text"
            )
        return self.source

    def to_text_trim(self) -> str:
        """Convert to trimmed readable text.

        HTML is processed via trafilatura to extract main content,
        stripping boilerplate (nav, footer, ads, etc.). Non-HTML text
        is passed through. Binary content types raise ValueError.
        """
        if self.is_html:
            result = trafilatura.extract(
                self.source,
                output_format="markdown",
                include_links=True,
                include_tables=True,
            )
            return result.strip() if result else ""
        if self.is_binary:
            raise ValueError(
                f"cannot convert `{self.content_type}` to text-trim"
            )
        return self.source

    def to_markdown(self) -> str:
        """Alias for to_text() (backward compat)."""
        return self.to_text()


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
