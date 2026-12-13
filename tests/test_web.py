"""What the GUI shows: combined rank and claim classes, without a database."""

from datetime import datetime
from decimal import Decimal

from search_fusion.web import create_app
from search_fusion.web.queries import claim_class, domain, jaccard, overlap_matrix, rank_urls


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


def test_domain_and_jaccard():
    assert domain("example.com/a/b?x=1") == "example.com"
    assert domain("example.com") == "example.com"
    assert domain("") == ""
    assert jaccard(set(), set()) == 0.0  # both empty: no overlap, no error
    assert jaccard({1, 2, 3}, {2, 3, 4}) == 2 / 4
    assert jaccard({1}, {2}) == 0.0


def test_overlap_matrix_diagonal_and_symmetry():
    sets = {"Google": {"a", "b"}, "Bing": {"b", "c", "d"}}
    m = overlap_matrix(sets, ["Google", "Bing"])
    assert m[0][0] == {"jaccard": None, "shared": 2, "count": 2}  # diagonal: own count, no ratio
    assert m[1][1]["count"] == 3
    assert m[0][1]["shared"] == 1 and m[1][0]["shared"] == 1       # one shared key, symmetric
    assert m[0][1]["jaccard"] == round(1 / 4, 2)                   # |{b}| / |{a,b,c,d}|


def test_json_dates_are_local_iso_text():
    app = create_app()
    with app.app_context():
        text = app.json.dumps({"at": datetime(2026, 11, 25, 18, 5, 21), "usd": Decimal("0.0457")})
    assert text == '{"at": "2026-11-25T18:05:21", "usd": 0.0457}'
