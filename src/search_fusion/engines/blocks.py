"""Recognize challenge and consent pages. They are reported, never worked around."""

MARKERS = [  # text that only appears on such pages
    "unusual traffic",
    "bots use duckduckgo too",
    "verify you are human",
    "one last step",
    "please solve the challenge",
    "before you continue",
]


NO_RESULTS = [  # what each engine says when nothing matches
    "did not match any documents",   # Google
    "we did not find results for",   # Yahoo
    "there are no results for",      # Bing
    "no results found for",          # DuckDuckGo
]


def says_no_results(text):
    low = text.lower()
    return any(m in low for m in NO_RESULTS)


def find_block(url, status, text):
    """Why this page is not a results page, or None."""
    if "/sorry/" in url or "consent." in url:
        return f"redirected to {url[:80]}"
    if status in (202, 403, 429, 503):
        return f"HTTP {status}"
    low = text.lower()
    return next((m for m in MARKERS if m in low), None)
