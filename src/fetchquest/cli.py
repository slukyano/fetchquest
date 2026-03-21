"""CLI entry point for fetchquest."""

from __future__ import annotations

import asyncio
import logging
import sys

import click

from fetchquest.fetchers import fetch
from fetchquest.result import FetchError


@click.command()
@click.argument("url")
@click.option("-v", "--verbose", is_flag=True, help="Enable debug logging.")
@click.option(
    "-o",
    "--output",
    type=click.Path(),
    default=None,
    help="Write body to file instead of stdout.",
)
@click.option(
    "--headers", is_flag=True, help="Print response headers before the body."
)
def main(url: str, verbose: bool, output: str | None, headers: bool) -> None:
    """Fetch a URL with automatic fallback strategies.

    Tries: simple request → UA spoofing → Playwright → Google cache.
    """
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.WARNING,
        format="%(levelname)s %(name)s: %(message)s",
    )

    result = asyncio.run(fetch(url))

    if isinstance(result, FetchError):
        click.echo(result.summary(), err=True)
        sys.exit(1)

    if verbose:
        click.echo(f"# Strategy: {result.strategy}", err=True)
        click.echo(f"# Status:   {result.status_code}", err=True)

    if headers:
        for k, v in result.headers.items():
            click.echo(f"{k}: {v}", err=True)

    if output:
        with open(output, "w") as f:
            f.write(result.body)
        click.echo(f"Wrote {len(result.body)} bytes to {output}", err=True)
    else:
        click.echo(result.body)
