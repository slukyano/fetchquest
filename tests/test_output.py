"""Tests for the output/file-save module."""

from __future__ import annotations

import pytest

from fetchquest.output import extension_from_result, infer_name, save_result, url_hash
from fetchquest.result import FetchResult


def _result(
    url: str = "https://example.com", headers: dict | None = None, source: str | None = None
) -> FetchResult:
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


# --- infer_name ---


def test_infer_name_from_url_path():
    r = _result(url="https://example.com/pricing")
    assert infer_name(r) == "pricing"


def test_infer_name_from_url_with_extension():
    r = _result(url="https://example.com/data.csv")
    assert infer_name(r) == "data"


def test_infer_name_from_domain():
    r = _result(url="https://example.com/")
    assert infer_name(r) == "example-com"


def test_infer_name_from_content_disposition():
    r = _result(headers={"content-disposition": 'attachment; filename="report.pdf"'})
    assert infer_name(r) == "report"


# --- save_result ---


def test_save_result_creates_file(tmp_path):
    r = _result(headers={"content-type": "text/html"})
    paths = save_result(r, output_dir=str(tmp_path), file_prefix="my-page", formats=("raw",))
    assert len(paths) == 1
    assert paths[0].exists()
    assert paths[0].read_text() == r.source
    assert paths[0].parent == tmp_path / "raw"


def test_save_result_filename_without_hash(tmp_path):
    """Without collision, no hash in filename."""
    r = _result()
    paths = save_result(r, output_dir=str(tmp_path), file_prefix="test", formats=("raw",))
    assert paths[0].name == "test.html"


def test_save_result_collision_adds_hash(tmp_path):
    """Second save with same prefix gets hash appended."""
    r1 = _result(url="https://a.com")
    r2 = _result(url="https://b.com")
    save_result(r1, output_dir=str(tmp_path), file_prefix="page", formats=("raw",))
    paths = save_result(r2, output_dir=str(tmp_path), file_prefix="page", formats=("raw",))
    h = url_hash("https://b.com")
    assert paths[0].name == f"page-{h}.html"


def test_save_result_no_prefix_infers_name(tmp_path):
    r = _result(url="https://example.com/pricing")
    paths = save_result(r, output_dir=str(tmp_path), formats=("raw",))
    assert paths[0].name == "pricing.html"


def test_save_result_creates_dir(tmp_path):
    nested = tmp_path / "a" / "b"
    r = _result()
    paths = save_result(r, output_dir=str(nested), file_prefix="x", formats=("raw",))
    assert paths[0].exists()
    assert paths[0].parent == nested / "raw"


def test_save_result_json_extension(tmp_path):
    r = _result(headers={"content-type": "application/json"})
    paths = save_result(r, output_dir=str(tmp_path), file_prefix="api", formats=("raw",))
    assert paths[0].suffix == ".json"


def test_save_result_both_formats(tmp_path):
    r = _result(headers={"content-type": "text/html"})
    paths = save_result(r, output_dir=str(tmp_path), file_prefix="pg", formats=("raw", "text"))
    assert len(paths) == 2
    assert paths[0].suffix == ".html"
    assert paths[1].suffix == ".md"
    assert paths[0].read_text() == r.source
    assert "<html>" not in paths[1].read_text()
    assert "hello" in paths[1].read_text()


def test_save_result_text_only(tmp_path):
    r = _result(headers={"content-type": "text/html"})
    paths = save_result(r, output_dir=str(tmp_path), file_prefix="pg", formats=("text",))
    assert len(paths) == 1
    assert paths[0].suffix == ".md"
    assert "hello" in paths[0].read_text()


def test_save_result_text_rejects_binary(tmp_path):
    r = _result(headers={"content-type": "image/png"}, source="binary data")
    with pytest.raises(ValueError, match="cannot convert"):
        save_result(r, output_dir=str(tmp_path), formats=("text",))


def test_save_result_text_passes_through_json(tmp_path):
    r = _result(headers={"content-type": "application/json"}, source='{"key": "value"}')
    paths = save_result(r, output_dir=str(tmp_path), file_prefix="api", formats=("text",))
    assert paths[0].read_text() == '{"key": "value"}'


def test_save_result_text_trim_format(tmp_path):
    html = "<html><body><nav>Menu</nav><article><h1>Title</h1><p>Main content here.</p></article><footer>Footer</footer></body></html>"
    r = _result(headers={"content-type": "text/html"}, source=html)
    paths = save_result(r, output_dir=str(tmp_path), file_prefix="pg", formats=("text-trim",))
    assert len(paths) == 1
    assert paths[0].suffix == ".md"
    assert paths[0].parent == tmp_path / "text-trim"


def test_save_result_text_trim_rejects_binary(tmp_path):
    r = _result(headers={"content-type": "image/png"}, source="binary data")
    with pytest.raises(ValueError, match="cannot convert"):
        save_result(r, output_dir=str(tmp_path), formats=("text-trim",))


def test_save_result_text_trim_passes_through_json(tmp_path):
    r = _result(headers={"content-type": "application/json"}, source='{"key": "value"}')
    paths = save_result(r, output_dir=str(tmp_path), file_prefix="api", formats=("text-trim",))
    assert paths[0].read_text() == '{"key": "value"}'


def test_save_result_all_three_formats(tmp_path):
    r = _result(headers={"content-type": "text/html"})
    paths = save_result(
        r, output_dir=str(tmp_path), file_prefix="pg", formats=("raw", "text", "text-trim")
    )
    assert len(paths) == 3
    assert paths[0].parent == tmp_path / "raw"
    assert paths[1].parent == tmp_path / "text"
    assert paths[2].parent == tmp_path / "text-trim"


def test_save_result_no_groups(tmp_path):
    r = _result(headers={"content-type": "text/html"})
    paths = save_result(
        r, output_dir=str(tmp_path), file_prefix="pg", formats=("raw", "text"), no_groups=True
    )
    assert len(paths) == 2
    assert all(p.parent == tmp_path for p in paths)
