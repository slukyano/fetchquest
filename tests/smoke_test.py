"""Smoke test that also runs against built wheel and source artifacts."""

from importlib.metadata import version

from click.testing import CliRunner

from fetchquest.cli import main


def package_smoke_test() -> None:
    package_version = version("fetchquest")
    result = CliRunner().invoke(main, ["--help"])
    assert result.exit_code == 0, result.output
    assert "Fetch URLs with automatic fallback strategies" in result.output
    assert "--strategy" in result.output
    assert "--render-timeout" in result.output

    version_result = CliRunner().invoke(main, ["--version"])
    assert version_result.exit_code == 0, version_result.output
    assert package_version in version_result.output


def test_package_smoke() -> None:
    package_smoke_test()


if __name__ == "__main__":
    package_smoke_test()
