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
) -> Path:
    """Save a FetchResult body to an auto-named file and return the path."""
    dir_path = Path(output_dir)
    dir_path.mkdir(parents=True, exist_ok=True)

    ext = extension_from_result(result)
    h = url_hash(result.url)

    parts = [p for p in (file_prefix, h) if p]
    filename = "-".join(parts) + ext

    file_path = dir_path / filename
    file_path.write_text(result.body, encoding="utf-8")
    return file_path
