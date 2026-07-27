"""Checks that durable documentation follows the executable CLI."""

import click

from fetchquest.cli import main


def test_cli_spec_mentions_every_long_option():
    cli_spec = open("docs/cli-spec.md").read()
    long_options = {
        option
        for parameter in main.params
        if isinstance(parameter, click.Option)
        for option in (*parameter.opts, *parameter.secondary_opts)
        if option.startswith("--")
    }

    missing = sorted(option for option in long_options if f"`{option}" not in cli_spec)
    assert not missing, f"docs/cli-spec.md is missing CLI options: {', '.join(missing)}"
