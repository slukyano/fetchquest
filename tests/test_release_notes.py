"""Checks changelog extraction used by GitHub Releases."""

from scripts.release_notes import release_notes


def test_release_notes_excludes_changelog_link_definitions():
    notes = release_notes("v0.1.0")

    assert notes.startswith("### Added")
    assert "A Claude Code plugin and fetch skill." in notes
    assert "[Unreleased]:" not in notes
