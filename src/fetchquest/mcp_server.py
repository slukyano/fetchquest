"""MCP server exposing fetchquest as a tool."""

from __future__ import annotations

from mcp.server.fastmcp import FastMCP

from fetchquest.fetchers import fetch, DEFAULT_CHAIN
from fetchquest.output import save_result, VALID_FORMATS
from fetchquest.result import FetchError
from fetchquest.strategies import google_cache_request

mcp = FastMCP("fetchquest")


@mcp.tool()
async def fetch_url(
    url: str,
    output_dir: str,
    file_prefix: str,
    use_cache: bool = False,
    formats: str = "source",
) -> str:
    """Fetch a web page using resilient fallback strategies.

    Tries multiple strategies in order until one succeeds:
    simple httpx → UA spoofing → headless browser (Playwright).
    Set use_cache=true to also try Google's web cache as a last resort.

    The fetched content is saved to a file rather than returned inline,
    keeping tool responses small.  The file path is returned so you can
    read it with your normal file-reading tools.

    Args:
        url: The URL to fetch (must include scheme, e.g. https://example.com).
        output_dir: Directory to save the fetched file in (created if missing).
        file_prefix: Descriptive prefix for the filename (e.g. "pricing-page").
        use_cache: Include Google web cache as a fallback strategy (default false).
        formats: Comma-separated output formats: "source", "markdown", or
            "source,markdown" for both. Markdown requires HTML source content.
    """
    fmt_tuple = tuple(f.strip() for f in formats.split(","))
    bad = set(fmt_tuple) - VALID_FORMATS
    if bad:
        return f"Error: invalid format(s): {', '.join(sorted(bad))}. Valid: {', '.join(sorted(VALID_FORMATS))}"

    chain = [*DEFAULT_CHAIN, google_cache_request] if use_cache else DEFAULT_CHAIN
    result = await fetch(url, chain=chain)

    if isinstance(result, FetchError):
        return f"Error: {result.summary()}"

    try:
        paths = save_result(
            result, output_dir=output_dir, file_prefix=file_prefix, formats=fmt_tuple,
        )
    except ValueError as exc:
        return f"Error: {exc}"

    lines = [
        f"Strategy: {result.strategy}",
        f"Status: {result.status_code}",
        f"URL: {result.url}",
        f"Size: {len(result.source)} bytes",
    ]
    for p in paths:
        lines.append(f"File: {p}")
    return "\n".join(lines)


def main() -> None:
    """Entry point for the MCP server."""
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
