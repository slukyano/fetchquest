"""Output helpers for saving fetch results to files."""

from __future__ import annotations

import hashlib
import mimetypes
import re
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


def _sanitize(name: str) -> str:
    """Sanitize a string for use as a filename."""
    name = re.sub(r"[^\w\-.]", "-", name)
    name = re.sub(r"-{2,}", "-", name)
    return name.strip("-")[:100] or "page"


def infer_name(result: FetchResult) -> str:
    """Infer a filename stem from response headers or URL."""
    cd = result.headers.get("content-disposition", "")
    if "filename=" in cd:
        match = re.search(r'filename="?([^";]+)"?', cd)
        if match:
            stem = match.group(1).rsplit(".", 1)[0]
            if stem:
                return _sanitize(stem)

    path = urlparse(result.url).path.rstrip("/")
    segment = path.rsplit("/", 1)[-1] if path else ""
    if segment:
        stem = segment.rsplit(".", 1)[0] if "." in segment else segment
        if stem:
            return _sanitize(stem)

    return _sanitize(urlparse(result.url).netloc.replace(".", "-"))


def _collision_safe(directory: Path, stem: str, ext: str, url: str) -> Path:
    """Return a path, appending a hash only if the base name already exists."""
    candidate = directory / (stem + ext)
    if not candidate.exists():
        return candidate
    h = url_hash(url)
    return directory / (f"{stem}-{h}{ext}")


VALID_FORMATS = {"raw", "text", "text-trim"}


def save_result(
    result: FetchResult,
    *,
    output_dir: str,
    file_prefix: str = "",
    formats: tuple[str, ...] = ("text",),
    no_groups: bool = False,
) -> list[Path]:
    """Save a FetchResult to file(s) and return the paths.

    *formats* controls which files are written:
      - ``"raw"``  — original fetched content (HTML, JSON, etc.)
      - ``"text"`` — readable text (HTML converted via html2text,
        plain text passed through, binary raises ValueError)

    Each format is saved in its own subdirectory under *output_dir*
    unless *no_groups* is True, in which case all files go directly
    into *output_dir*.
    """
    dir_path = Path(output_dir)
    stem = file_prefix if file_prefix else infer_name(result)
    paths: list[Path] = []

    if "raw" in formats:
        ext = extension_from_result(result)
        fmt_dir = dir_path if no_groups else dir_path / "raw"
        fmt_dir.mkdir(parents=True, exist_ok=True)
        out = _collision_safe(fmt_dir, stem, ext, result.url)
        out.write_text(result.source, encoding="utf-8")
        paths.append(out)

    if "text" in formats:
        fmt_dir = dir_path if no_groups else dir_path / "text"
        fmt_dir.mkdir(parents=True, exist_ok=True)
        out = _collision_safe(fmt_dir, stem, ".md", result.url)
        out.write_text(result.to_text(), encoding="utf-8")
        paths.append(out)

    if "text-trim" in formats:
        fmt_dir = dir_path if no_groups else dir_path / "text-trim"
        fmt_dir.mkdir(parents=True, exist_ok=True)
        out = _collision_safe(fmt_dir, stem, ".md", result.url)
        out.write_text(result.to_text_trim(), encoding="utf-8")
        paths.append(out)

    return paths
