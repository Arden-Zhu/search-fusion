"""What the GUI shows: combined rank and claim classes, without a database."""

from datetime import datetime
from decimal import Decimal

from search_fusion.web import create_app
from search_fusion.web.queries import claim_class, rank_urls


def row(clean_id, engine, rank):
    return {"clean_id": clean_id, "url": f"https://example.org/{clean_id}", "title": "t", "snippet": "s",
            "engine": engine, "rank": rank}  # fmt: skip


def test_rank_urls_with_reciprocal_rank_fusion():
    found = [row(1, "Google", 1), row(2, "Google", 2), row(2, "Bing", 1), row(3, "Bing", 2), row(3, "Yahoo", 3)]
    urls = rank_urls(found, k=60)
    assert [u["url"][-1] for u in urls] == ["2", "3", "1"]  # two engines beat one first place
    assert urls[0]["ranks"] == {"Google": 2, "Bing": 1}
    assert urls[0]["score"] == round(1 / 62 + 1 / 61, 6)


def test_claim_classes():
    s, c = {"stance": "support", "quote_found": True}, {"stance": "contradict", "quote_found": True}
    lost = {"stance": "contradict", "quote_found": False}
    assert claim_class([s, s, s, s], 4) == "agreement"
    assert claim_class([s, s, s], 3) == "agreement"  # one AI failed: all answers that came agree
    assert claim_class([s, s, s, c], 4) == "disagreement"
    assert claim_class([s, s, s, lost], 4) == "partly"  # a quote that is not found counts for nothing
    assert claim_class([s, s], 4) == "partly"


def test_json_dates_are_local_iso_text():
    app = create_app()
    with app.app_context():
        text = app.json.dumps({"at": datetime(2026, 11, 25, 18, 5, 21), "usd": Decimal("0.0457")})
    assert text == '{"at": "2026-11-25T18:05:21", "usd": 0.0457}'
