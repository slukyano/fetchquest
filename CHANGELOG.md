# Changelog

All notable changes to FetchQuest are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and releases follow
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.1.0] - 2026-07-26

### Added

- Resilient fetch chains that escalate from plain HTTP to browser-like headers
  and Playwright when a page requires JavaScript or TLS fallback.
- An opt-in Wayback Machine strategy for resources returning 404 or 410.
- Raw, readable-text, and main-content extraction formats.
- Single-URL and bulk CLI modes with reports, deterministic output naming,
  redirects, retries, timeouts, and fetch logging.
- Bounded Playwright readiness controls for load, network-idle, selectors, and
  automatic render settling.
- A Claude Code plugin and fetch skill.

[Unreleased]: https://github.com/slukyano/fetchquest/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/slukyano/fetchquest/releases/tag/v0.1.0
