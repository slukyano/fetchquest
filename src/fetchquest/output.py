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


VALID_FORMATS = {"raw", "markdown"}


def save_result(
    result: FetchResult,
    *,
    output_dir: str,
    file_prefix: str = "",
    formats: tuple[str, ...] = ("raw",),
) -> list[Path]:
    """Save a FetchResult to auto-named file(s) and return the paths.

    *formats* controls which files are written:
      - ``"raw"``      — original fetched content (HTML, JSON, etc.)
      - ``"markdown"`` — HTML converted to markdown (raises ValueError
        if the source content is not HTML)

    Multiple formats may be requested; one file per format is written.
    Each format is saved in its own subdirectory under *output_dir*.
    """
    dir_path = Path(output_dir)

    h = url_hash(result.url)
    parts = [p for p in (file_prefix, h) if p]
    stem = "-".join(parts)

    paths: list[Path] = []

    if "raw" in formats:
        ext = extension_from_result(result)
        fmt_dir = dir_path / "raw"
        fmt_dir.mkdir(parents=True, exist_ok=True)
        src_path = fmt_dir / (stem + ext)
        src_path.write_text(result.source, encoding="utf-8")
        paths.append(src_path)

    if "markdown" in formats:
        fmt_dir = dir_path / "markdown"
        fmt_dir.mkdir(parents=True, exist_ok=True)
        md_path = fmt_dir / (stem + ".md")
        md_path.write_text(result.to_markdown(), encoding="utf-8")
        paths.append(md_path)

    return paths
