"""Read the results out of a saved results page. Makes no requests."""

import re
from urllib.parse import urlsplit

from ..urls import unwrap


def text(node):
    return " ".join(node.get_text(" ", strip=True).split()) if node else None


def row(link, title, snippet, is_ad=False):
    return {"title": text(title), "url": unwrap(link["href"]), "snippet": text(snippet), "is_ad": is_ad}


def google(soup):
    for h3 in soup.select("a[href] h3"):
        link = h3.find_parent("a")
        ad = "/aclk" in link["href"] or link.find_parent(id=re.compile("^(tads|tadsb|bottomads)$"))
        if urlsplit(link["href"]).netloc.endswith("google.com") and not ad:
            continue  # Google's own links, such as "People also ask"
        box = link  # the largest block that still holds only this result
        while box.parent and len(box.parent.select("a[href] h3")) == 1:
            box = box.parent
        r = row(link, h3, box.select_one("[data-sncf]"), bool(ad))
        if not r["snippet"]:  # video results keep it elsewhere: take the longest plain text
            plain = [d for d in box.select("div") if not d.select("div, h3, cite")]
            r["snippet"] = max((text(d) for d in plain), key=len, default=None)
        r["snippet"] = re.sub(r"\s*(Read more|Missing:).*$", "", r["snippet"] or "") or None
        yield r


def yahoo(soup):
    for a in soup.select("div.algo, div.ads"):
        link = a.select_one(".compTitle a[href], h3 a[href]")
        if link:
            yield row(link, a.h3 or link, a.select_one(".compText p"), "ads" in a["class"])


def bing(soup):
    for tag in soup(["style", "script", "svg"]):
        tag.decompose()
    for ad in soup.select(".sb_adTA"):
        link = ad.select_one("h2 a")
        if link:
            yield row(link, link, ad.select_one(".b_caption p, p"), True)
    for a in soup.select("li.b_algo"):
        link = a.select_one("h2 a")
        if link:
            yield row(link, link, a.select_one(".b_caption p, p"))


def duckduckgo(soup):
    for a in soup.select('article[data-testid="result"], article[data-testid="ad"]'):
        link = a.select_one('a[data-testid="result-title-a"]')
        if link:
            yield row(link, link, a.select_one('[data-result="snippet"]'), a["data-testid"] == "ad")
