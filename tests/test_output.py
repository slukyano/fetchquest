"""Tests for the output/file-save module."""

from __future__ import annotations

import pytest

from fetchquest.output import extension_from_result, save_result, url_hash
from fetchquest.result import FetchResult


def _result(url: str = "https://example.com", headers: dict | None = None, source: str | None = None) -> FetchResult:
    return FetchResult(
        url=url,
        status_code=200,
        source=source or "<html><body>hello</body></html>",
        strategy="test",
        headers=headers or {},
    )


# --- url_hash ---

def test_url_hash_deterministic():
    assert url_hash("https://example.com") == url_hash("https://example.com")


def test_url_hash_different_urls():
    assert url_hash("https://a.com") != url_hash("https://b.com")


def test_url_hash_length():
    assert len(url_hash("https://example.com")) == 10


# --- extension_from_result ---

def test_extension_html_content_type():
    r = _result(headers={"content-type": "text/html; charset=utf-8"})
    assert extension_from_result(r) == ".html"


def test_extension_json_content_type():
    r = _result(headers={"content-type": "application/json"})
    assert extension_from_result(r) == ".json"


def test_extension_plain_text():
    r = _result(headers={"content-type": "text/plain"})
    assert extension_from_result(r) == ".txt"


def test_extension_from_url_path():
    r = _result(url="https://example.com/data.csv")
    assert extension_from_result(r) == ".csv"


def test_extension_default_html():
    r = _result(url="https://example.com/page")
    assert extension_from_result(r) == ".html"


def test_extension_content_type_wins_over_url():
    r = _result(url="https://example.com/file.txt", headers={"content-type": "application/json"})
    assert extension_from_result(r) == ".json"


# --- save_result ---

def test_save_result_creates_file(tmp_path):
    r = _result(headers={"content-type": "text/html"})
    paths = save_result(r, output_dir=str(tmp_path), file_prefix="my-page")
    assert len(paths) == 1
    assert paths[0].exists()
    assert paths[0].read_text() == r.source
    assert paths[0].parent == tmp_path / "raw"


def test_save_result_filename_format(tmp_path):
    r = _result()
    paths = save_result(r, output_dir=str(tmp_path), file_prefix="test")
    h = url_hash(r.url)
    assert paths[0].name == f"test-{h}.html"


def test_save_result_no_prefix(tmp_path):
    r = _result()
    paths = save_result(r, output_dir=str(tmp_path))
    h = url_hash(r.url)
    assert paths[0].name == f"{h}.html"


def test_save_result_creates_dir(tmp_path):
    nested = tmp_path / "a" / "b"
    r = _result()
    paths = save_result(r, output_dir=str(nested), file_prefix="x")
    assert paths[0].exists()
    assert paths[0].parent == nested / "raw"


def test_save_result_json_extension(tmp_path):
    r = _result(headers={"content-type": "application/json"})
    paths = save_result(r, output_dir=str(tmp_path), file_prefix="api")
    assert paths[0].suffix == ".json"


def test_save_result_both_formats(tmp_path):
    r = _result(headers={"content-type": "text/html"})
    paths = save_result(r, output_dir=str(tmp_path), file_prefix="pg", formats=("raw", "markdown"))
    assert len(paths) == 2
    assert paths[0].suffix == ".html"
    assert paths[1].suffix == ".md"
    assert paths[0].read_text() == r.source
    assert "<html>" not in paths[1].read_text()
    assert "hello" in paths[1].read_text()


def test_save_result_markdown_only(tmp_path):
    r = _result(headers={"content-type": "text/html"})
    paths = save_result(r, output_dir=str(tmp_path), file_prefix="pg", formats=("markdown",))
    assert len(paths) == 1
    assert paths[0].suffix == ".md"
    assert "hello" in paths[0].read_text()


def test_save_result_markdown_rejects_non_html(tmp_path):
    r = _result(headers={"content-type": "application/json"}, source='{"key": "value"}')
    with pytest.raises(ValueError, match="not HTML"):
        save_result(r, output_dir=str(tmp_path), formats=("markdown",))
