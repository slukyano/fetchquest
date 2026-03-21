from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class FetchResult:
    """Result of a successful fetch."""

    url: str
    status_code: int
    body: str
    strategy: str
    headers: dict[str, str] = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return 200 <= self.status_code < 400


@dataclass
class FetchError:
    """Aggregated errors from all strategies."""

    url: str
    errors: list[tuple[str, Exception]]

    def summary(self) -> str:
        lines = [f"All strategies failed for {self.url}:"]
        for strategy, exc in self.errors:
            lines.append(f"  [{strategy}] {type(exc).__name__}: {exc}")
        return "\n".join(lines)
