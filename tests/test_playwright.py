"""End-to-end tests for the Playwright strategy using a local HTTP server."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from types import SimpleNamespace

import pytest

from fetchquest.fetchers import fetch
from fetchquest.result import FetchError
from fetchquest.strategies import (
    FetchConfig,
    _is_render_relevant_request,
    make_playwright,
)

_DYNAMIC_PAGE = """\
<!doctype html>
<html>
  <body>
    <table><tbody id="units-table-body"></tbody></table>
    <img src="/broken">
    <script>
      console.error("console exploded");
      setTimeout(() => { throw new Error("page exploded"); }, 50);
      fetch("/units")
        .then(response => response.json())
        .then(unit => {
          setTimeout(() => {
            document.querySelector("#units-table-body").innerHTML =
              `<tr><td>${unit.size}</td><td>${unit.price}</td></tr>`;
          }, 750);
        });
    </script>
  </body>
</html>
"""


def test_render_request_filter_keeps_app_apis_and_ignores_noise():
    app_api = SimpleNamespace(
        resource_type="xhr",
        url="https://admin.localocker.com/location/64/",
    )
    tracker = SimpleNamespace(
        resource_type="fetch",
        url="https://www.google.com/ccm/collect?tid=123",
    )
    image = SimpleNamespace(
        resource_type="image",
        url="https://example.com/hero.jpg",
    )

    assert _is_render_relevant_request(app_api)
    assert not _is_render_relevant_request(tracker)
    assert not _is_render_relevant_request(image)


@asynccontextmanager
async def _dynamic_page_server() -> AsyncIterator[str]:
    async def handle_request(
        reader: asyncio.StreamReader,
        writer: asyncio.StreamWriter,
    ) -> None:
        try:
            request_line = await reader.readline()
            path = request_line.decode().split(" ", 2)[1]
            headers = await reader.readuntil(b"\r\n\r\n")
            if path == "/broken":
                return

            if path == "/units":
                if b"upgrade-insecure-requests:" in headers.lower():
                    body = b'{"error":"navigation header leaked into fetch"}'
                    status = b"400 Bad Request"
                else:
                    body = b'{"size":"10 x 10","price":"$100"}'
                    status = b"200 OK"
                content_type = b"application/json"
            else:
                body = _DYNAMIC_PAGE.encode()
                status = b"200 OK"
                content_type = b"text/html; charset=utf-8"

            writer.write(
                b"HTTP/1.1 " + status + b"\r\n"
                b"Content-Type: " + content_type + b"\r\n"
                b"Connection: close\r\n"
                + f"Content-Length: {len(body)}\r\n\r\n".encode()
                + body
            )
            await writer.drain()
        finally:
            writer.close()
            await writer.wait_closed()

    server = await asyncio.start_server(handle_request, "127.0.0.1", 0)
    port = server.sockets[0].getsockname()[1]
    async with server:
        yield f"http://127.0.0.1:{port}/"


async def test_default_render_wait_captures_delayed_content(
    caplog: pytest.LogCaptureFixture,
):
    async with _dynamic_page_server() as url:
        strategy = make_playwright(FetchConfig(timeout=5))
        with caplog.at_level(logging.DEBUG, logger="fetchquest"):
            result = await strategy(url)

    assert "10 x 10" in result.source
    assert "$100" in result.source
    assert "console error: console exploded" in caplog.text
    assert "uncaught page exception: page exploded" in caplog.text
    assert "request failed: GET" in caplog.text
    assert "/broken" in caplog.text
    assert "render settled" in caplog.text


async def test_additive_hard_waits_all_succeed():
    async with _dynamic_page_server() as url:
        strategy = make_playwright(
            FetchConfig(
                timeout=5,
                render_timeout=0,
                wait_for_load=True,
                wait_for_network_idle=True,
                wait_for_selector="#units-table-body tr",
            )
        )
        result = await strategy(url)

    assert "10 x 10" in result.source


async def test_render_timeout_zero_captures_after_domcontentloaded():
    async with _dynamic_page_server() as url:
        strategy = make_playwright(FetchConfig(timeout=5, render_timeout=0))
        result = await strategy(url)

    assert '<tbody id="units-table-body"></tbody>' in result.source


async def test_soft_render_timeout_captures_best_effort(
    caplog: pytest.LogCaptureFixture,
):
    async with _dynamic_page_server() as url:
        strategy = make_playwright(
            FetchConfig(timeout=5, render_timeout=0.1)
        )
        with caplog.at_level(logging.DEBUG, logger="fetchquest"):
            result = await strategy(url)

    assert '<tbody id="units-table-body"></tbody>' in result.source
    assert "render did not settle within 0.1s" in caplog.text
    assert "capturing best effort" in caplog.text


async def test_wait_for_selector_failure_names_unmet_selector():
    selector = "#units-table-body .unavailable"
    async with _dynamic_page_server() as url:
        result = await fetch(
            url,
            strategy="playwright",
            config=FetchConfig(
                timeout=1.5,
                retries=0,
                wait_for_selector=selector,
            ),
            no_log=True,
        )

    assert isinstance(result, FetchError)
    assert "hard wait timed out" in result.summary()
    assert repr(selector) in result.summary()
