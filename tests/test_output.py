"""Tests for the output/file-save module."""

from __future__ import annotations

from fetchquest.output import extension_from_result, save_result, url_hash
from fetchquest.result import FetchResult


def _result(url: str = "https://example.com", headers: dict | None = None) -> FetchResult:
    return FetchResult(
        url=url,
        status_code=200,
        body="<html><body>hello</body></html>",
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
    path = save_result(r, output_dir=str(tmp_path), file_prefix="my-page")
    assert path.exists()
    assert path.read_text() == r.body
    assert path.parent == tmp_path


def test_save_result_filename_format(tmp_path):
    r = _result()
    path = save_result(r, output_dir=str(tmp_path), file_prefix="test")
    h = url_hash(r.url)
    assert path.name == f"test-{h}.html"


def test_save_result_no_prefix(tmp_path):
    r = _result()
    path = save_result(r, output_dir=str(tmp_path))
    h = url_hash(r.url)
    assert path.name == f"{h}.html"


def test_save_result_creates_dir(tmp_path):
    nested = tmp_path / "a" / "b"
    r = _result()
    path = save_result(r, output_dir=str(nested), file_prefix="x")
    assert path.exists()
    assert path.parent == nested


def test_save_result_json_extension(tmp_path):
    r = _result(headers={"content-type": "application/json"})
    path = save_result(r, output_dir=str(tmp_path), file_prefix="api")
    assert path.suffix == ".json"
