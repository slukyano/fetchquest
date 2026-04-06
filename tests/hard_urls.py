"""URLs that resist naive HTTP fetching (403 / bot-block / JS-only).

Each entry is (url, expected_substring_in_body) — the substring is a
lightweight smoke-check that we got real content, not a block page.

Maintained manually; if a site changes its blocking behaviour the
corresponding entry should be updated or removed.
"""

HARD_URLS: list[tuple[str, str]] = [
    # UA-spoof wins — blocks plain httpx, passes with browser-like headers
    (
        "https://www.reuters.com/technology/",
        "reuters",
    ),
    (
        "https://scholar.google.com/scholar?q=large+language+models",
        "scholar",
    ),
    (
        "https://www.zillow.com/homes/for_sale/",
        "zillow",
    ),
]

# URLs that return 200 OK but are JS shells — need Playwright to render
JS_SHELL_URLS: list[tuple[str, str]] = [
    # React SPA — returns shell HTML with only JS bundle refs, no content
    (
        "https://web.whatsapp.com/",
        "whatsapp",
    ),
]

# URLs with broken TLS certificate chains (wrong/missing intermediate).
# On macOS/Windows the truststore SSL context handles these via AIA.
# On Linux the smart chain falls back to Playwright (Chromium does AIA).
TLS_URLS: list[tuple[str, str]] = [
    # Medium-hosted blog — server sends wrong Sectigo intermediate cert;
    # Python's ssl module cannot build the chain without AIA fetching.
    (
        "https://netflixtechblog.com/scaling-global-storytelling-modernizing-localization-analytics-at-netflix-816f47290641",
        "netflix",
    ),
]
