"""CLI entry point for fetchquest."""

from __future__ import annotations

import asyncio
import logging
import sys
from datetime import datetime, timezone
import click

from fetchquest.fetchers import fetch
from fetchquest.output import save_result, VALID_FORMATS
from fetchquest.report import FetchRecord, write_report
from fetchquest.result import FetchError
from fetchquest.strategies import FetchConfig

_STRATEGIES = [
    "smart", "smart-cache", "simple", "ua-spoof",
    "playwright", "cache",
]


def _parse_formats(value: str) -> tuple[str, ...]:
    """Parse comma-separated format string."""
    fmts = tuple(f.strip() for f in value.split(",") if f.strip())
    bad = set(fmts) - VALID_FORMATS
    if bad:
        raise click.UsageError(
            f"Unknown format(s): {', '.join(sorted(bad))}. Valid: {', '.join(sorted(VALID_FORMATS))}"
        )
    return fmts


def _apply_plain_http(url: str, mode: str) -> str:
    """Apply --plain-http policy to a URL."""
    if url.startswith("http://"):
        if mode == "upgrade":
            return "https://" + url[7:]
        elif mode == "deny":
            raise click.UsageError(f"Plain HTTP denied: {url}")
    return url


def _parse_input_file(path: str) -> list[tuple[str, str]]:
    """Parse input file. Returns list of (url, prefix) tuples."""
    source = sys.stdin if path == "-" else open(path)
    try:
        entries = []
        for line in source:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split(None, 1)
            url = parts[0]
            prefix = parts[1] if len(parts) > 1 else ""
            entries.append((url, prefix))
        return entries
    finally:
        if path != "-":
            source.close()


async def _async_main(
    urls: list[tuple[str, str]],
    *,
    strategy: str,
    formats: tuple[str, ...],
    output_dir: str | None,
    no_groups: bool,
    no_report: bool,
    no_log: bool,
    config: FetchConfig,
    verbose: bool,
) -> int:
    """Fetch all URLs, save results, write report. Returns exit code."""
    started_at = datetime.now(timezone.utc)
    records: list[FetchRecord] = []
    failures = 0

    for url, prefix in urls:
        result = await fetch(url, strategy=strategy, config=config, no_log=no_log)

        if isinstance(result, FetchError):
            click.echo(result.summary(), err=True)
            records.append(FetchRecord(url=url))
            failures += 1
            continue

        if verbose:
            click.echo(f"# {url} → {result.strategy} (status {result.status_code})", err=True)

        if output_dir:
            try:
                paths = save_result(
                    result,
                    output_dir=output_dir,
                    file_prefix=prefix,
                    formats=formats,
                    no_groups=no_groups,
                )
            except ValueError as exc:
                click.echo(f"Error saving {url}: {exc}", err=True)
                records.append(FetchRecord(url=url))
                failures += 1
                continue

            rel_paths = [str(p.relative_to(output_dir)) for p in paths]
            for p in paths:
                click.echo(str(p))
            records.append(FetchRecord(url=url, strategy=result.strategy, files=rel_paths))
        else:
            # stdout mode: single URL, single format
            fmt = formats[0]
            if fmt == "text":
                try:
                    click.echo(result.to_text())
                except ValueError as exc:
                    click.echo(f"Error: {exc}", err=True)
                    return 1
            elif fmt == "text-trim":
                try:
                    click.echo(result.to_text_trim())
                except ValueError as exc:
                    click.echo(f"Error: {exc}", err=True)
                    return 1
            else:
                click.echo(result.source)
            records.append(FetchRecord(url=url, strategy=result.strategy))

    # Summary for multi-URL runs
    total = len(urls)
    if total > 1:
        click.echo(f"Fetched {total - failures}/{total} URLs, {failures} failed", err=True)

    # Report
    if output_dir and not no_report and records:
        write_report(
            output_dir,
            records=records,
            strategy_name=strategy,
            formats=formats,
            started_at=started_at,
        )

    return 1 if failures else 0


@click.command()
@click.argument("url", required=False)
@click.option("--input", "input_file", type=click.Path(), default=None,
              help="Read URLs from file (- for stdin); per-line: <url> [prefix].")
@click.option("--strategy", type=click.Choice(_STRATEGIES), default="smart",
              help="Fetch strategy.")
@click.option("--formats", default="text",
              help="Comma-separated formats: raw, text, text-trim.")
@click.option("--output", "output_dir", type=click.Path(), default=None,
              help="Output directory.")
@click.option("--file-prefix", default=None,
              help="Prefix for auto-named file (single URL only).")
@click.option("--no-groups", is_flag=True,
              help="Place all files in output dir instead of per-format subdirs.")
@click.option("--no-report", is_flag=True,
              help="Skip writing report.md.")
@click.option("--no-log", is_flag=True,
              help="Disable fetch logging.")
@click.option("--plain-http", type=click.Choice(["upgrade", "allow", "deny"]),
              default="upgrade", help="How to handle http:// URLs.")
@click.option("--max-redirects", type=int, default=10,
              help="Maximum redirects to follow.")
@click.option("--timeout", type=float, default=30,
              help="Request timeout in seconds (per strategy attempt).")
@click.option("--wait-for-selector", default=None,
              help="Playwright CSS selector that must appear before capture.")
@click.option("--retries", type=int, default=2,
              help="Max retries per strategy on transient errors.")
@click.option("--backoff", type=float, default=1.0,
              help="Initial backoff delay in seconds.")
@click.option("-v", "--verbose", is_flag=True,
              help="Log strategy decisions to stderr.")
def main(
    url: str | None,
    input_file: str | None,
    strategy: str,
    formats: str,
    output_dir: str | None,
    file_prefix: str | None,
    no_groups: bool,
    no_report: bool,
    no_log: bool,
    plain_http: str,
    max_redirects: int,
    timeout: float,
    wait_for_selector: str | None,
    retries: int,
    backoff: float,
    verbose: bool,
) -> None:
    """Fetch URLs with automatic fallback strategies."""
    # Parse formats
    parsed_formats = _parse_formats(formats)

    # Validate: must have URL or --input, not both
    if url and input_file:
        raise click.UsageError("Cannot use both a URL argument and --input.")
    if not url and not input_file:
        raise click.UsageError("Provide a URL argument or --input.")

    # Validate: --input requires --output
    if input_file and not output_dir:
        raise click.UsageError("--input requires --output.")

    # Validate: multiple formats require --output
    if len(parsed_formats) > 1 and not output_dir:
        raise click.UsageError("Multiple formats require --output.")

    # Validate: --file-prefix requires --output and single URL
    if file_prefix is not None:
        if not output_dir:
            raise click.UsageError("--file-prefix requires --output.")
        if input_file:
            raise click.UsageError("--file-prefix cannot be used with --input. Use per-line prefixes instead.")

    # Build URL list
    if input_file:
        urls = _parse_input_file(input_file)
    else:
        urls = [(url, file_prefix or "")]

    # Apply --plain-http
    urls = [(_apply_plain_http(u, plain_http), prefix) for u, prefix in urls]

    # Stdout mode validation
    if not output_dir and len(urls) > 1:
        raise click.UsageError("Multiple URLs require --output.")

    # Build config
    config = FetchConfig(
        timeout=timeout,
        max_redirects=max_redirects,
        retries=retries,
        backoff=backoff,
        wait_for_selector=wait_for_selector,
    )

    # Logging
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.WARNING,
        format="%(levelname)s %(name)s: %(message)s",
    )

    # Run
    exit_code = asyncio.run(_async_main(
        urls,
        strategy=strategy,
        formats=parsed_formats,
        output_dir=output_dir,
        no_groups=no_groups,
        no_report=no_report,
        no_log=no_log,
        config=config,
        verbose=verbose,
    ))
    sys.exit(exit_code)
