"""MCP server exposing fetchquest as a tool."""

from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from fetchquest.fetchers import fetch
from fetchquest.result import FetchError

mcp = FastMCP("fetchquest")


@mcp.tool()
async def fetch_url(url: str) -> str:
    """Fetch a web page using resilient fallback strategies.

    Tries multiple strategies in order until one succeeds:
    simple httpx → UA spoofing → headless browser (Playwright) → Google cache.

    Use this tool when you need to retrieve content from URLs that may be
    blocked, rate-limited, or require browser-like access.

    Args:
        url: The URL to fetch (must include scheme, e.g. https://example.com).
    """
    result = await fetch(url)

    if isinstance(result, FetchError):
        return f"Error: {result.summary()}"

    return "\n".join([
        f"Strategy: {result.strategy}",
        f"Status: {result.status_code}",
        f"URL: {result.url}",
        "",
        result.body,
    ])


def main() -> None:
    """Entry point for the MCP server."""
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
