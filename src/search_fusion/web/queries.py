"""What the GUI shows, read from the database. Ranks and classes are worked out here, not stored."""

from ..config import CONFIG
from ..terms import clean_term, find_term, meaningful_words, term_problem

RRF_K = CONFIG["ranking"]["rrf_k"]


def rows(cur, sql, *args):
    cur.execute(sql, *args)
    names = [c[0] for c in cur.description]
    return [dict(zip(names, r)) for r in cur.fetchall()]


def one(cur, sql, *args):
    found = rows(cur, sql, *args)
    return found[0] if found else None


# ---------- pure functions, tested without a database ----------


def rank_urls(found, k=RRF_K):
    """found: rows of (clean_id, url, title, snippet, engine, rank). One entry per URL, best first.

    The combined score is the sum over the engines of 1 / (k + rank): reciprocal rank fusion."""
    urls = {}
    for r in found:
        u = urls.setdefault(r["clean_id"], {"url": r["url"], "title": r["title"], "snippet": r["snippet"], "ranks": {}})
        u["ranks"][r["engine"]] = r["rank"]
    for u in urls.values():
        u["score"] = round(sum(1 / (k + n) for n in u["ranks"].values()), 6)
    return sorted(urls.values(), key=lambda u: (-u["score"], min(u["ranks"].values()), u["url"]))


def domain(url_key):
    """The site of a canonical URL key: everything before the first slash."""
    return url_key.split("/")[0] if url_key else ""


def jaccard(a, b):
    """|a and b| / |a or b| for two sets, and 0 when both are empty."""
    return len(a & b) / len(a | b) if (a or b) else 0.0


def overlap_matrix(sets, order):
    """A square matrix of Jaccard similarity and shared count for the engines in order.

    sets: {engine: set of keys}. The diagonal carries the engine's own count instead of 1.0."""
    matrix = []
    for a in order:
        line = []
        for b in order:
            if a == b:
                line.append({"jaccard": None, "shared": len(sets[a]), "count": len(sets[a])})
            else:
                line.append({"jaccard": round(jaccard(sets[a], sets[b]), 2), "shared": len(sets[a] & sets[b])})
        matrix.append(line)
    return matrix


def citation_label(check_result, in_results, compared):
    """in_results, not_in_results, opens (nothing to compare with), not_found, unverified, unchecked."""
    if check_result is None:
        return "unchecked"
    if check_result != "opens":
        return check_result
    if not compared:
        return "opens"
    return "in_results" if in_results else "not_in_results"


def host(key):
    return key.split("/")[0] if key else ""


def claim_class(positions, answers):
    """disagreement: a found quote contradicts it; agreement: every answer supports it with a found
    quote; otherwise partly mentioned. A quote that is not found counts for nothing."""
    counted = [p["stance"] for p in positions if p["quote_found"]]
    if "contradict" in counted:
        return "disagreement"
    if counted.count("support") == answers:
        return "agreement"
    return "partly"


# ---------- reads ----------


def check_term(cur, text):
    """What the Home page shows while typing, and whether this term was searched before."""
    term = clean_term(text)
    found = find_term(cur, term)  # the same term when punctuation is ignored
    saved = found and one(cur, """
        SELECT TOP 1 s.search_id, s.started_at FROM search s WHERE s.term_id = ? AND EXISTS (
            SELECT 1 FROM search_source x WHERE x.search_id = s.search_id AND x.status = 'done')
        ORDER BY s.started_at DESC""", found[0])  # fmt: skip
    return {"term": term, "words": len(meaningful_words(term)), "problem": term_problem(term), "saved": saved or None}


def search(cur, search_id):
    """The search and each of its engines and AIs, for the Progress page and the page headers."""
    s = one(cur, """
        SELECT s.search_id, s.term_id, t.term_text AS term, s.status, s.error, s.started_at, s.finished_at, s.prompt
        FROM search s JOIN search_term t ON t.term_id = s.term_id WHERE s.search_id = ?""", search_id)  # fmt: skip
    if s is None:
        return None
    s["sources"] = rows(cur, """
        SELECT x.name, x.display_name, x.kind, s.status, s.progress, s.error, s.started_at, s.finished_at
        FROM search_source s JOIN source x ON x.source_id = s.source_id
        WHERE s.search_id = ? ORDER BY s.search_source_id""", search_id)  # fmt: skip
    s["steps"] = _steps(cur, s)
    s["dates"] = {kind: dates(cur, s["term_id"], kind) for kind in ("engine", "ai")}
    return s


def _steps(cur, s):
    """The two steps that have no row of their own: removing ads and duplicates, and the summary."""
    steps = {}
    engines = [x for x in s["sources"] if x["kind"] == "engine"]
    ais = [x for x in s["sources"] if x["kind"] == "ai"]
    if engines:
        n = cur.execute("SELECT COUNT(*) FROM clean_url WHERE search_id = ?", s["search_id"]).fetchone()[0]
        steps["clean"] = _step(engines, s, f"{n} URLs" if n else None)
    if ais:
        made = cur.execute("SELECT COUNT(*) FROM summary WHERE search_id = ?", s["search_id"]).fetchone()[0]
        answers = sum(x["status"] == "done" for x in ais)
        note = "Done" if made else ("Fewer than 2 answers: no summary" if s["status"] != "running" and answers < 2 else None)
        steps["summary"] = _step(ais, s, note)
        if s["error"] and s["error"].startswith("Summary failed"):
            steps["summary"] = {"status": "failed", "progress": s["error"]}
        total, checked = cur.execute(
            "SELECT COUNT(*), COUNT(checked_at) FROM cited_url WHERE search_id = ?", s["search_id"]).fetchone()
        if any(x["status"] in ("waiting", "running") for x in ais):
            steps["citations"] = {"status": "waiting", "progress": "Waiting"}
        elif checked == total:
            steps["citations"] = {"status": "done", "progress": f"{total} URLs checked"}
        elif s["status"] == "running":
            steps["citations"] = {"status": "running" if made or note else "waiting", "progress": f"{checked} of {total} URLs"}
        else:
            steps["citations"] = {"status": "failed", "progress": f"{checked} of {total} URLs checked"}
    return steps


def _step(before, s, done_text):
    if any(x["status"] in ("waiting", "running") for x in before):
        return {"status": "waiting", "progress": "Waiting"}
    if done_text:
        return {"status": "done", "progress": done_text}
    return {"status": "running", "progress": "Working"} if s["status"] == "running" else {"status": "failed", "progress": "Not done"}


def dates(cur, term_id, kind):
    """Earlier searches of a term that have at least one result of this kind, newest first."""
    return rows(cur, """
        SELECT s.search_id, s.started_at FROM search s WHERE s.term_id = ? AND EXISTS (
            SELECT 1 FROM search_source x JOIN source y ON y.source_id = x.source_id
            WHERE x.search_id = s.search_id AND y.kind = ? AND x.status = 'done')
        ORDER BY s.started_at DESC""", term_id, kind)  # fmt: skip


def internet(cur, search_id):
    found = rows(cur, """
        SELECT c.clean_id, c.url, c.title, c.snippet, x.display_name AS engine, u.engine_rank AS rank
        FROM clean_url c JOIN clean_url_source u ON u.clean_id = c.clean_id JOIN source x ON x.source_id = u.source_id
        WHERE c.search_id = ? ORDER BY x.source_id""", search_id)  # fmt: skip
    urls = rank_urls(found)
    raw = one(cur, """
        SELECT COUNT(*) AS raw, COALESCE(SUM(CAST(w.is_ad AS INT)), 0) AS ads FROM raw_result w
        JOIN page_capture p ON p.page_id = w.page_id JOIN search_source s ON s.search_source_id = p.search_source_id
        WHERE s.search_id = ?""", search_id)  # fmt: skip
    engines = rows(cur, """
        SELECT x.display_name AS name, s.status, s.error,
               (SELECT COUNT(*) FROM clean_url_source u JOIN clean_url c ON c.clean_id = u.clean_id
                WHERE c.search_id = s.search_id AND u.source_id = s.source_id) AS urls
        FROM search_source s JOIN source x ON x.source_id = s.source_id
        WHERE s.search_id = ? AND x.kind = 'engine' ORDER BY x.source_id""", search_id)  # fmt: skip
    return {"urls": urls, "raw": raw["raw"], "ads": raw["ads"], "duplicates": raw["raw"] - raw["ads"] - len(urls),
            "engines": engines, "first": CONFIG["web"]["first_urls"]}  # fmt: skip


def ai(cur, search_id):
    answers = rows(cur, """
        SELECT x.name, x.display_name, s.status, s.error, a.answer_id, a.method, a.model, a.created_at,
               y.single_summary
        FROM search_source s JOIN source x ON x.source_id = s.source_id
        LEFT JOIN ai_answer a ON a.search_source_id = s.search_source_id
        LEFT JOIN summary m ON m.search_id = s.search_id
        LEFT JOIN answer_summary y ON y.summary_id = m.summary_id AND y.answer_id = a.answer_id
        WHERE s.search_id = ? AND x.kind = 'ai' ORDER BY x.source_id""", search_id)  # fmt: skip
    summary = one(cur, "SELECT summary_id, model, overall_summary, created_at FROM summary WHERE search_id = ?", search_id)
    claims = []
    if summary:
        used = cur.execute("SELECT COUNT(*) FROM answer_summary WHERE summary_id = ?", summary["summary_id"]).fetchone()[0]
        by_id = {}
        for r in rows(cur, """
                SELECT k.claim_id, k.claim_no, k.claim_text, x.display_name, p.answer_id, p.stance, p.quote, p.quote_found
                FROM claim k LEFT JOIN claim_position p ON p.claim_id = k.claim_id
                LEFT JOIN ai_answer a ON a.answer_id = p.answer_id
                LEFT JOIN search_source s ON s.search_source_id = a.search_source_id
                LEFT JOIN source x ON x.source_id = s.source_id
                WHERE k.summary_id = ? ORDER BY k.claim_no""", summary["summary_id"]):  # fmt: skip
            c = by_id.setdefault(r["claim_id"], {"no": r["claim_no"], "text": r["claim_text"], "positions": {}})
            if r["answer_id"]:
                c["positions"][r["display_name"]] = {k: r[k] for k in ("answer_id", "stance", "quote", "quote_found")}
        order = {"disagreement": 0, "agreement": 1, "partly": 2}
        for c in by_id.values():
            c["class"] = claim_class(c["positions"].values(), used)
        claims = sorted(by_id.values(), key=lambda c: (order[c["class"]], c["no"]))
    error = one(cur, "SELECT error FROM search WHERE search_id = ?", search_id)["error"]
    return {"answers": answers, "summary": summary, "claims": claims, "error": error}


def citations(cur, search_id):
    """Every URL the AIs gave, with its label, compared with the Internet results of this search,
    or else of the term's latest search that has them."""
    s = one(cur, "SELECT search_id, term_id FROM search WHERE search_id = ?", search_id)
    if s is None:
        return None
    here = [d for d in dates(cur, s["term_id"], "engine") if d["search_id"] == search_id]
    compared = (here or dates(cur, s["term_id"], "engine") or [None])[0]
    clean = {}
    if compared:
        for r in rows(cur, """
                SELECT c.url_key, c.title, x.display_name AS engine, u.engine_rank AS rank
                FROM clean_url c JOIN clean_url_source u ON u.clean_id = c.clean_id JOIN source x ON x.source_id = u.source_id
                WHERE c.search_id = ? ORDER BY x.source_id""", compared["search_id"]):  # fmt: skip
            clean.setdefault(r["url_key"], {"title": r["title"], "ranks": {}})["ranks"][r["engine"]] = r["rank"]
    hosts = {host(k) for k in clean}
    cited_by = {}
    for r in rows(cur, """
            SELECT k.cited_id, x.display_name, k.is_api_citation FROM answer_citation k
            JOIN ai_answer a ON a.answer_id = k.answer_id JOIN search_source s ON s.search_source_id = a.search_source_id
            JOIN source x ON x.source_id = s.source_id WHERE s.search_id = ? ORDER BY x.source_id""", search_id):  # fmt: skip
        cited_by.setdefault(r["cited_id"], []).append({"ai": r["display_name"], "api": bool(r["is_api_citation"])})
    urls = []
    for u in rows(cur, """
            SELECT cited_id, url, url_key, title, final_url, final_key, http_status, check_result, check_error, checked_at
            FROM cited_url WHERE search_id = ? ORDER BY cited_id""", search_id):  # fmt: skip
        hit = clean.get(u["final_key"]) or clean.get(u["url_key"])
        label = citation_label(u["check_result"], hit is not None, compared is not None)
        urls.append({
            "url": u["url"], "final_url": u["final_url"], "title": u["title"] or (hit or {}).get("title"),
            "label": label, "note": u["check_error"], "http_status": u["http_status"], "checked_at": u["checked_at"],
            "same_site": label == "not_in_results" and host(u["final_key"] or u["url_key"]) in hosts,
            "ranks": (hit or {}).get("ranks", {}), "cited_by": cited_by.get(u["cited_id"], []),
        })  # fmt: skip
    per_ai = {}
    for u in urls:
        for c in u["cited_by"]:
            counts = per_ai.setdefault(c["ai"], {"ai": c["ai"], "sources": 0})
            counts["sources"] += 1
            counts[u["label"]] = counts.get(u["label"], 0) + 1
    return {"compared_with": compared, "urls": urls, "per_ai": list(per_ai.values())}


def answer(cur, answer_id):
    a = one(cur, """
        SELECT a.answer_id, a.answer_text AS text, a.method, a.model, a.created_at, x.display_name, s.search_id
        FROM ai_answer a JOIN search_source s ON s.search_source_id = a.search_source_id
        JOIN source x ON x.source_id = s.source_id WHERE a.answer_id = ?""", answer_id)  # fmt: skip
    if a:
        a["others"] = rows(cur, """
            SELECT a.answer_id, x.display_name FROM ai_answer a JOIN search_source s ON s.search_source_id = a.search_source_id
            JOIN source x ON x.source_id = s.source_id WHERE s.search_id = ? ORDER BY x.source_id""", a["search_id"])  # fmt: skip
    return a


def history(cur):
    """One row per term: its latest Internet and AI results, newest term first."""
    found = rows(cur, """
        SELECT s.search_id, t.term_id, t.term_text AS term, s.started_at, y.kind
        FROM search s JOIN search_term t ON t.term_id = s.term_id
        JOIN search_source x ON x.search_id = s.search_id AND x.status = 'done' JOIN source y ON y.source_id = x.source_id
        GROUP BY s.search_id, t.term_id, t.term_text, s.started_at, y.kind ORDER BY s.started_at DESC""")  # fmt: skip
    terms = {}
    for r in found:
        t = terms.setdefault(r["term_id"], {"term_id": r["term_id"], "term": r["term"], "latest": r["started_at"],
                                            "engine": None, "ai": None, "engine_count": 0, "ai_count": 0})  # fmt: skip
        t[f"{r['kind']}_count"] += 1
        if t[r["kind"]] is None:
            t[r["kind"]] = {"search_id": r["search_id"], "started_at": r["started_at"]}
    for t in terms.values():
        if t["engine"]:
            t["engine"]["urls"] = cur.execute(
                "SELECT COUNT(*) FROM clean_url WHERE search_id = ?", t["engine"]["search_id"]).fetchone()[0]
        if t["ai"]:
            t["ai"]["answers"] = cur.execute(
                "SELECT COUNT(*) FROM ai_answer a JOIN search_source s ON s.search_source_id = a.search_source_id "
                "WHERE s.search_id = ?", t["ai"]["search_id"]).fetchone()[0]  # fmt: skip
    return list(terms.values())


def activity(cur, limit=200):
    return rows(cur, f"""
        SELECT TOP ({int(limit)}) h.history_id, h.action, h.occurred_at, h.search_id, t.term_text AS term,
               (SELECT STRING_AGG(k.kind, ', ') FROM (SELECT DISTINCT y.kind FROM search_source x
                JOIN source y ON y.source_id = x.source_id WHERE x.search_id = s.search_id) k) AS kinds
        FROM search_history h JOIN search s ON s.search_id = h.search_id JOIN search_term t ON t.term_id = s.term_id
        ORDER BY h.history_id DESC""")  # fmt: skip


def running(cur):
    return one(cur, """
        SELECT s.search_id, t.term_text AS term, s.started_at FROM search s
        JOIN search_term t ON t.term_id = s.term_id WHERE s.status = 'running'""")  # fmt: skip


def contribution(cur, search_id):
    """What each engine contributed to one Internet search, and how much the engines overlap.

    Everything is worked out here from the raw and clean results, nothing is stored. For each engine:
    its raw links split into ads, within-engine duplicates and the distinct URLs that were kept; how
    many of those URLs and sites only it found; and its share of all URLs. The two matrices give the
    Jaccard overlap of the engines by page (URL) and by site (domain)."""
    engines = rows(cur, """
        SELECT x.display_name AS name FROM search_source s JOIN source x ON x.source_id = s.source_id
        WHERE s.search_id = ? AND x.kind = 'engine' ORDER BY x.source_id""", search_id)  # fmt: skip
    if not engines:
        return None
    order = [e["name"] for e in engines]
    raw = {r["name"]: r for r in rows(cur, """
        SELECT x.display_name AS name, COUNT(*) AS links, COALESCE(SUM(CAST(w.is_ad AS INT)), 0) AS ads
        FROM raw_result w JOIN page_capture p ON p.page_id = w.page_id
        JOIN search_source s ON s.search_source_id = p.search_source_id JOIN source x ON x.source_id = s.source_id
        WHERE s.search_id = ? AND x.kind = 'engine' GROUP BY x.display_name""", search_id)}  # fmt: skip
    found = rows(cur, """
        SELECT c.clean_id, c.url_key, x.display_name AS name
        FROM clean_url c JOIN clean_url_source u ON u.clean_id = c.clean_id JOIN source x ON x.source_id = u.source_id
        WHERE c.search_id = ?""", search_id)  # fmt: skip
    urls_of = {n: set() for n in order}          # engine -> its distinct URL keys
    sites_of = {n: set() for n in order}         # engine -> its distinct domains
    engines_of_url, engines_of_site = {}, {}     # key/domain -> the engines that found it
    for r in found:
        site = domain(r["url_key"])
        urls_of[r["name"]].add(r["url_key"])
        sites_of[r["name"]].add(site)
        engines_of_url.setdefault(r["url_key"], set()).add(r["name"])
        engines_of_site.setdefault(site, set()).add(r["name"])
    total_urls, total_sites = len(engines_of_url), len(engines_of_site)
    stats = []
    for n in order:
        links = raw[n]["links"] if n in raw else 0
        ads = raw[n]["ads"] if n in raw else 0
        distinct = len(urls_of[n])
        stats.append({
            "engine": n, "links": links, "ads": ads, "distinct": distinct,
            "duplicates": max(0, links - ads - distinct),
            "only": sum(engines_of_url[k] == {n} for k in urls_of[n]),
            "share": round(distinct / total_urls, 3) if total_urls else 0,
            "sites": len(sites_of[n]),
            "only_sites": sum(engines_of_site[d] == {n} for d in sites_of[n]),
            "ad_share": round(ads / links, 3) if links else 0,
        })  # fmt: skip
    return {"order": order, "engines": stats, "total_urls": total_urls, "total_sites": total_sites,
            "page_overlap": overlap_matrix(urls_of, order), "site_overlap": overlap_matrix(sites_of, order)}  # fmt: skip
