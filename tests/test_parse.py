"""The parsers on small hand-written pages, and on the real pages saved during the tests, if present."""

from pathlib import Path

import pytest
from bs4 import BeautifulSoup

from search_fusion import clean
from search_fusion.engines import parse
from search_fusion.engines.blocks import says_no_results

PAGES = Path("output/pages")  # saved by the experiments, not in git


def rows(name, html):
    return list(getattr(parse, name)(BeautifulSoup(html, "lxml")))


def test_google():
    html = """
    <div id="tads"><div><a href="https://www.googleadservices.com/pagead/aclk?sa=L"><h3>Ad title</h3></a></div></div>
    <div id="rso">
      <div><a href="https://example.org/a"><h3>Title A</h3></a><div data-sncf="1">Snippet A</div></div>
      <div><a href="https://www.google.com/search?q=more"><h3>People also ask</h3></a></div>
    </div>"""
    assert rows("google", html) == [
        {"title": "Ad title", "url": "https://www.googleadservices.com/pagead/aclk?sa=L", "snippet": None, "is_ad": True},
        {"title": "Title A", "url": "https://example.org/a", "snippet": "Snippet A", "is_ad": False},
    ]


def test_yahoo():
    html = """
    <div class="ads"><div class="compTitle"><h3><a href="https://example.com/ad">Ad</a></h3></div></div>
    <div class="algo"><div class="compTitle"><h3><a href="https://r.search.yahoo.com/_ylt=x/RU=https%3a%2f%2fexample.org%2fy/RK=2/RS=z">Title Y</a></h3></div>
      <div class="compText"><p>Snippet Y</p></div></div>"""
    assert [(r["url"], r["is_ad"]) for r in rows("yahoo", html)] == [
        ("https://example.com/ad", True), ("https://example.org/y", False)
    ]


def test_bing():
    html = """
    <ol><li class="b_ad"><div class="sb_adTA"><h2><a href="https://example.com/ad">Ad</a></h2><p>Buy</p></div></li>
    <li class="b_algo"><h2><a href="https://example.org/b">Title B</a></h2><div class="b_caption"><p>Snippet B</p></div></li></ol>"""
    assert rows("bing", html)[1] == {"title": "Title B", "url": "https://example.org/b", "snippet": "Snippet B", "is_ad": False}
    assert rows("bing", html)[0]["is_ad"]


def test_duckduckgo():
    html = """
    <article data-testid="ad"><a data-testid="result-title-a" href="https://example.com/ad">Ad</a></article>
    <article data-testid="result"><a data-testid="result-title-a" href="https://example.org/d">Title D</a>
      <div data-result="snippet">Snippet D</div></article>"""
    assert [r["is_ad"] for r in rows("duckduckgo", html)] == [True, False]
    assert rows("duckduckgo", html)[1]["snippet"] == "Snippet D"


def test_no_results_page():
    assert says_no_results('No results found for Childhood cancer "Latin countries"')
    assert not says_no_results("Childhood cancer treatment best hospitals")


@pytest.mark.skipif(not PAGES.exists(), reason="the saved pages are only on the test machine")
def test_saved_pages_give_92_urls():
    """The earlier tests: 50 raw results per engine, 33 ads, 92 URLs after merging."""
    order = {"google": 1, "yahoo": 3, "bing": 2, "duckduckgo": 4}
    by_engine, ads = [], 0
    for name, source_id in order.items():
        found = []
        for path in sorted(PAGES.glob(f"{name}[0-9]*.html"), key=lambda p: int(p.stem[len(name):])):
            html = path.read_text(encoding="utf-8")
            found += rows(name, html[html.index("<"):])
        found = found[:50]
        assert len(found) == 50, name
        ads += sum(r["is_ad"] for r in found)
        by_engine.append((source_id, found))
    merged = clean.merge(by_engine)
    assert ads == 33
    assert len(merged) == 92
    per_engine = {sid: sum(sid in c["by"] for c in merged) for sid in order.values()}
    assert per_engine == {1: 49, 3: 34, 2: 31, 4: 50}
