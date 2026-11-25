"""Parse the pages saved by serp_probe.py and google_copy.py. Offline: makes no requests."""

import base64
import json
import re
import sys
from pathlib import Path
from urllib.parse import parse_qs, parse_qsl, unquote, urlencode, urlsplit

from bs4 import BeautifulSoup

OUT = Path("output/serp_probe")
GOOGLE = Path("output/google_copy")


def text(node):
    return " ".join(node.get_text(" ", strip=True).split()) if node else None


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
    """Two URLs with the same canonical form count as the same result."""
    p = urlsplit(url)
    drop = {"gclid", "gbraid", "wbraid", "msclkid", "fbclid"}
    query = [(k, v) for k, v in parse_qsl(p.query) if not k.startswith("utm_") and k not in drop]
    host = p.netloc.lower().removeprefix("www.")
    return host + p.path.rstrip("/") + ("?" + urlencode(sorted(query)) if query else "")


def row(link, title, snippet, is_ad=False):
    return {
        "title": text(title),
        "url": unwrap(link["href"]),
        "snippet": text(snippet),
        "is_ad": is_ad,
    }


def duckduckgo(soup):
    for a in soup.select('article[data-testid="result"], article[data-testid="ad"]'):
        link = a.select_one('a[data-testid="result-title-a"]')
        snippet = a.select_one('[data-result="snippet"]')
        yield row(link, link, snippet, a["data-testid"] == "ad")


def bing(soup):
    for tag in soup(["style", "script", "svg"]):
        tag.decompose()
    for ad in soup.select(".sb_adTA"):
        link = ad.select_one("h2 a")
        yield row(link, link, ad.select_one(".b_caption p, p"), True)
    for a in soup.select("li.b_algo"):
        link = a.select_one("h2 a")
        yield row(link, link, a.select_one(".b_caption p, p"))


def yahoo(soup):
    for a in soup.select("div.algo, div.ads"):
        link = a.select_one(".compTitle a[href], h3 a[href]")
        if link:
            yield row(link, a.h3 or link, a.select_one(".compText p"), "ads" in a["class"])


def google(soup):
    results = [h for h in soup.select("a[href] h3")]
    for h3 in results:
        link = h3.find_parent("a")
        ad = "/aclk" in link["href"] or link.find_parent(id=re.compile("^(tads|tadsb|bottomads)$"))
        if urlsplit(link["href"]).netloc.endswith("google.com") and not ad:
            continue
        box = link  # the largest block that still holds only this result
        while box.parent and len(box.parent.select("a[href] h3")) == 1:
            box = box.parent
        r = row(link, h3, box.select_one("[data-sncf]"), bool(ad))
        if not r["snippet"]:  # video results keep it elsewhere: take the longest plain text
            plain = [d for d in box.select("div") if not d.select("div, h3, cite")]
            r["snippet"] = max((text(d) for d in plain), key=len, default=None)
        r["snippet"] = re.sub(r"\s*(Read more|Missing:).*$", "", r["snippet"] or "") or None
        yield r


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    results = {}
    for parse in (duckduckgo, bing, yahoo):
        html = (OUT / f"{parse.__name__}.html").read_text(encoding="utf-8")
        results[parse.__name__] = list(parse(BeautifulSoup(html, "lxml")))
    results["google"] = []
    for path in sorted(GOOGLE.glob("page*.html")):
        copied = path.read_text(encoding="utf-8")
        results["google"] += google(BeautifulSoup(copied[copied.index("<") :], "lxml"))
    (OUT / "results.json").write_text(
        json.dumps(results, indent=1, ensure_ascii=False), encoding="utf-8"
    )

    organic = {}
    for engine, rows in results.items():
        org = [r for r in rows if not r["is_ad"]]
        missing = {f: sum(not r[f] for r in org) for f in ("title", "url", "snippet")}
        print(f"{engine}: organic={len(org)} ads={len(rows) - len(org)} missing={missing}")
        for rank, r in enumerate(org, 1):
            organic.setdefault(r["url"].rstrip("/"), {})[engine] = rank
    total = sum(len(v) for v in organic.values())
    print(f"\norganic rows: {total}, unique URLs: {len(organic)}")
    for url, ranks in sorted(organic.items(), key=lambda x: (-len(x[1]), min(x[1].values()))):
        print(len(ranks), ranks, url[:95])


if __name__ == "__main__":
    main()
