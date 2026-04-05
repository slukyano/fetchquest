"""FetchQuest — resilient web fetcher with fallback chain."""

from fetchquest.fetchers import fetch
from fetchquest.result import FetchResult

__all__ = ["fetch", "FetchResult"]
