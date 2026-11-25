"""URL rules shared by the search engines and the citation check."""

import base64
from urllib.parse import parse_qs, parse_qsl, unquote, urlencode, urlsplit

TRACKING = {"gclid", "gbraid", "wbraid", "msclkid", "fbclid"}


def unwrap(url):
    """Return the real target of a search engine redirect link."""
    parts = urlsplit(url)
    if parts.netloc.endswith("bing.com") and parts.path.startswith("/ck/a"):
        u = parse_qs(parts.query).get("u", [""])[0]
        if u.startswith("a1"):
            raw = u[2:]
            return base64.urlsafe_b64decode(raw + "=" * (-len(raw) % 4)).decode("utf-8")
    if parts.netloc == "r.search.yahoo.com" and "/RU=" in parts.path:
        return unquote(parts.path.split("/RU=")[1].split("/RK=")[0])
    if parts.netloc.endswith("duckduckgo.com") and parts.path == "/l/":
        return parse_qs(parts.query).get("uddg", [url])[0]
    return url


def canonical(url):
    """Two URLs with the same canonical form count as the same page.

    No scheme, no www, no last slash, no utm_ or click-tracking parameters, other parameters sorted.
    """
    p = urlsplit(url)
    query = [(k, v) for k, v in parse_qsl(p.query) if not k.startswith("utm_") and k not in TRACKING]
    host = p.netloc.lower().removeprefix("www.")
    return host + p.path.rstrip("/") + ("?" + urlencode(sorted(query)) if query else "")
