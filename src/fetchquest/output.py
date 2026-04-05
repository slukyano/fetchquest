"""Output helpers for saving fetch results to files."""

from __future__ import annotations

import hashlib
import mimetypes
from pathlib import Path
from urllib.parse import urlparse

from fetchquest.result import FetchResult


def url_hash(url: str) -> str:
    """Short hash of a URL for filename deduplication."""
    return hashlib.sha256(url.encode()).hexdigest()[:10]


def extension_from_result(result: FetchResult) -> str:
    """Guess a file extension from response headers and URL."""
    content_type = result.headers.get("content-type", "")
    if content_type:
        mime = content_type.split(";")[0].strip()
        ext = mimetypes.guess_extension(mime)
        if ext and ext not in (".bin", ".ksh"):
            return ".html" if ext == ".htm" else ext

    path = urlparse(result.url).path
    last_segment = path.rsplit("/", 1)[-1]
    if "." in last_segment:
        ext = "." + last_segment.rsplit(".", 1)[-1].lower()
        if 2 <= len(ext) <= 6:
            return ext

    return ".html"


def save_result(
    result: FetchResult,
    *,
    output_dir: str,
    file_prefix: str = "",
    markdown: bool = False,
) -> list[Path]:
    """Save a FetchResult to auto-named file(s) and return the paths.

    Always saves the original HTML.  When *markdown* is True, also saves
    a ``.md`` conversion alongside it.  Returns a list of all written paths.
    """
    dir_path = Path(output_dir)
    dir_path.mkdir(parents=True, exist_ok=True)

    h = url_hash(result.url)
    parts = [p for p in (file_prefix, h) if p]
    stem = "-".join(parts)

    ext = extension_from_result(result)
    html_path = dir_path / (stem + ext)
    html_path.write_text(result.body, encoding="utf-8")
    paths = [html_path]

    if markdown:
        md_path = dir_path / (stem + ".md")
        md_path.write_text(result.to_markdown(), encoding="utf-8")
        paths.append(md_path)

    return paths
