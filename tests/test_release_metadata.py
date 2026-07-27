"""Checks for synchronized package and plugin release metadata."""

import subprocess
import sys


def test_release_metadata_is_synchronized():
    result = subprocess.run(
        [sys.executable, "scripts/check_release.py"],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stderr
