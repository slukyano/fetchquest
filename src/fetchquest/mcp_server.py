"""MCP server exposing fetchquest as a tool."""

from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from fetchquest.fetchers import fetch
from fetchquest.output import save_result
from fetchquest.result import FetchError

mcp = FastMCP("fetchquest")


@mcp.tool()
async def fetch_url(url: str, output_dir: str, file_prefix: str) -> str:
    """Fetch a web page using resilient fallback strategies.

    Tries multiple strategies in order until one succeeds:
    simple httpx → UA spoofing → headless browser (Playwright) → Google cache.

    The fetched content is saved to a file rather than returned inline,
    keeping tool responses small.  The file path is returned so you can
    read it with your normal file-reading tools.

    Args:
        url: The URL to fetch (must include scheme, e.g. https://example.com).
        output_dir: Directory to save the fetched file in (created if missing).
        file_prefix: Descriptive prefix for the filename (e.g. "pricing-page").
    """
    result = await fetch(url)

    if isinstance(result, FetchError):
        return f"Error: {result.summary()}"

    path = save_result(result, output_dir=output_dir, file_prefix=file_prefix)

    return "\n".join([
        f"Strategy: {result.strategy}",
        f"Status: {result.status_code}",
        f"URL: {result.url}",
        f"File: {path}",
        f"Size: {len(result.body)} bytes",
    ])


def main() -> None:
    """Entry point for the MCP server."""
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
