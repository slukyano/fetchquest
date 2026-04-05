"""CLI entry point for fetchquest."""

from __future__ import annotations

import asyncio
import logging
import sys

import click

from fetchquest.fetchers import fetch, DEFAULT_CHAIN
from fetchquest.output import save_result, VALID_FORMATS
from fetchquest.result import FetchError
from fetchquest.strategies import google_cache_request


@click.command()
@click.argument("url")
@click.option("-v", "--verbose", is_flag=True, help="Enable debug logging.")
@click.option(
    "-o",
    "--output",
    type=click.Path(),
    default=None,
    help="Write body to this exact file path.",
)
@click.option(
    "--output-dir",
    type=click.Path(),
    default=None,
    help="Save to an auto-named file in this directory (file mode).",
)
@click.option(
    "--file-prefix",
    default="",
    help="Descriptive prefix for the auto-named file (used with --output-dir).",
)
@click.option(
    "-f",
    "--format",
    "formats",
    multiple=True,
    type=click.Choice(sorted(VALID_FORMATS)),
    help="Output format(s). Repeatable with --output-dir (e.g. -f source -f markdown).",
)
@click.option(
    "--headers", is_flag=True, help="Print response headers before the body."
)
@click.option(
    "--cache", is_flag=True, help="Include Google cache as a fallback strategy."
)
def main(
    url: str,
    verbose: bool,
    output: str | None,
    output_dir: str | None,
    file_prefix: str,
    formats: tuple[str, ...],
    headers: bool,
    cache: bool,
) -> None:
    """Fetch a URL with automatic fallback strategies.

    Tries: simple request → UA spoofing → Playwright.
    Add --cache to also try Google's web cache.

    \b
    Output modes:
      (default)      Print body to stdout (inline mode).
      -o FILE        Write body to an exact file path.
      --output-dir   Save to an auto-named file in a directory (file mode).

    \b
    Formats (-f):
      source         Original fetched content (default).
      markdown       Convert HTML to markdown.
      Multiple -f flags allowed with --output-dir to save both.
    """
    if output and output_dir:
        raise click.UsageError("Cannot use both -o/--output and --output-dir.")

    if not formats:
        formats = ("markdown",)

    if not output_dir and len(formats) > 1:
        raise click.UsageError(
            "Multiple formats require --output-dir (stdout and -o support only one)."
        )

    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.WARNING,
        format="%(levelname)s %(name)s: %(message)s",
    )

    chain = [*DEFAULT_CHAIN, google_cache_request] if cache else DEFAULT_CHAIN
    result = asyncio.run(fetch(url, chain=chain))

    if isinstance(result, FetchError):
        click.echo(result.summary(), err=True)
        sys.exit(1)

    if verbose:
        click.echo(f"# Strategy: {result.strategy}", err=True)
        click.echo(f"# Status:   {result.status_code}", err=True)

    if headers:
        for k, v in result.headers.items():
            click.echo(f"{k}: {v}", err=True)

    if output_dir:
        paths = save_result(
            result, output_dir=output_dir, file_prefix=file_prefix, formats=formats,
        )
        for p in paths:
            click.echo(str(p))
    elif output:
        fmt = formats[0]
        content = result.to_markdown() if fmt == "markdown" else result.source
        with open(output, "w") as f:
            f.write(content)
        click.echo(f"Wrote {len(content)} bytes to {output}", err=True)
    else:
        fmt = formats[0]
        content = result.to_markdown() if fmt == "markdown" else result.source
        click.echo(content)
