"""Check the table design with the results saved so far. Nothing is kept.

Creates the tables of sql/schema.sql in tempdb inside one transaction, loads the saved test
results, runs the query behind every feature, and rolls everything back.
"""

import json
import os
import re
import sys
from pathlib import Path

os.environ["HF_HUB_OFFLINE"] = "1"

import pyodbc  # noqa: E402
import serp_parse as sp  # noqa: E402
from bs4 import BeautifulSoup  # noqa: E402
from embed_test import MODEL as EMBED_MODEL  # noqa: E402
from embed_test import NEAR, SAME, SAVED, UNRELATED  # noqa: E402
from fastembed import TextEmbedding  # noqa: E402

CONNECT = (
    "DRIVER={ODBC Driver 18 for SQL Server};SERVER=localhost;DATABASE=tempdb;"
    "Trusted_Connection=yes;TrustServerCertificate=yes"
)
TERM = "Childhood cancer early diagnosis methods"
ENGINES = {"google": 1, "bing": 2, "yahoo": 3, "duckduckgo": 4}
AIS = {
    "claude": (11, "output/ai/claude.json", "api"),
    "chatgpt": (12, "output/ai/chatgpt.json", "api"),
    "gemini": (13, "output/ai_web/gemini_answer.json", "web"),
    "copilot": (14, "output/ai/copilot.json", "api"),
}
NAMES = {"Claude": 11, "ChatGPT": 12, "Gemini": 13, "Copilot (Azure OpenAI gpt-5-mini)": 14}


def key(term):
    """What is saved: extra spaces removed. The column ignores upper and lower case."""
    return " ".join(term.split())


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    conn = pyodbc.connect(CONNECT, autocommit=False)
    cur = conn.cursor()
    try:
        assert not cur.execute("SELECT OBJECT_ID('search_term')").fetchone()[0], "tempdb has the tables"
        cur.execute(Path("sql/schema.sql").read_text(encoding="utf-8"))
        while cur.nextset():
            pass
        load(cur)
        queries(cur)
    finally:
        conn.rollback()
    left = cur.execute("SELECT OBJECT_ID('search_term')").fetchone()[0]
    print("\nrolled back, tables left in tempdb:", "none" if left is None else "SOME")
    conn.close()


def new_id(cur, sql, *args):
    table = re.search(r"INSERT INTO (\w+) \(", sql)
    assert table
    sql = sql.replace(") VALUES", f") OUTPUT INSERTED.{ID[table[1]]} VALUES", 1)
    return cur.execute(sql, *args).fetchone()[0]


ID = {
    "search_term": "term_id", "search": "search_id", "search_source": "search_source_id",
    "page_capture": "page_id", "raw_result": "raw_id", "clean_url": "clean_id",
    "ai_answer": "answer_id", "cited_url": "cited_id", "summary": "summary_id", "claim": "claim_id",
}  # fmt: skip


def load(cur):
    model = TextEmbedding(EMBED_MODEL, cache_dir="output/models", local_files_only=True)
    terms = {}
    for t, v in zip(SAVED, model.embed(SAVED)):
        terms[t] = new_id(
            cur,
            "INSERT INTO search_term (term_text, meaningful_words, embedding, embedding_model) "
            "VALUES (?, ?, CAST(CAST(? AS NVARCHAR(MAX)) AS VECTOR(384)), ?)",
            key(t), len(t.split()), json.dumps([float(x) for x in v]), EMBED_MODEL,
        )  # fmt: skip
    load.model = model

    # Internet search: two runs of the same term, so that history has a choice of dates
    for _ in range(2):
        run = new_id(
            cur, "INSERT INTO search (term_id, status) VALUES (?, 'done')",
            terms[TERM],
        )  # fmt: skip
        clean = {}
        for name, sid in ENGINES.items():
            srun = new_id(
                cur, "INSERT INTO search_source (search_id, source_id, status) VALUES (?, ?, 'done')", run, sid
            )
            position = rank = 0
            files = Path("output/pages").glob(f"{name}[0-9]*.html")
            for path in sorted(files, key=lambda p: int(p.stem[len(name) :])):
                if position >= 50:
                    break
                page = new_id(
                    cur,
                    "INSERT INTO page_capture (search_source_id, page_no, page_url, screenshot_path, html_path) "
                    "VALUES (?, ?, ?, ?, ?)",
                    srun, int(path.stem[len(name) :]), "https://example.invalid/",
                    str(path.with_suffix(".png")), str(path),
                )  # fmt: skip
                html = path.read_text(encoding="utf-8")
                for r in getattr(sp, name)(BeautifulSoup(html[html.index("<") :], "lxml")):
                    if position >= 50:
                        break
                    position += 1
                    raw = new_id(
                        cur,
                        "INSERT INTO raw_result (page_id, raw_position, title, url, snippet, is_ad) "
                        "VALUES (?, ?, ?, ?, ?, ?)",
                        page, position, r["title"], r["url"], r["snippet"], r["is_ad"],
                    )  # fmt: skip
                    k = sp.canonical(r["url"])
                    if r["is_ad"] or name in clean.get(k, {}).get("by", {}):
                        continue
                    rank += 1
                    if k not in clean:
                        clean[k] = {"by": {}, "id": new_id(
                            cur,
                            "INSERT INTO clean_url (search_id, url, url_key, title, snippet) VALUES (?, ?, ?, ?, ?)",
                            run, r["url"], k, r["title"], r["snippet"],
                        )}  # fmt: skip
                    clean[k]["by"][name] = rank
                    cur.execute(
                        "INSERT INTO clean_url_source VALUES (?, ?, ?, ?)",
                        clean[k]["id"], sid, rank, raw,
                    )  # fmt: skip

    # A failed engine in another run: the error is kept, the run goes on
    run = new_id(
        cur, "INSERT INTO search (term_id, status) VALUES (?, 'done')",
        terms[SAVED[2]],
    )  # fmt: skip
    cur.execute(
        "INSERT INTO search_source (search_id, source_id, status, error) VALUES (?, 1, 'failed', 'CAPTCHA page')", run
    )
    cur.execute("INSERT INTO search_source (search_id, source_id, status) VALUES (?, 2, 'done')", run)

    # What the user did: every search above was new, and one old result was looked at again
    cur.execute("INSERT INTO search_history (action, search_id) SELECT 'new_search', search_id FROM search")
    cur.execute("INSERT INTO search_history (action, search_id) SELECT 'view_result', MIN(search_id) FROM search")

    # AI search
    run = new_id(
        cur, "INSERT INTO search (term_id, status, prompt) VALUES (?, 'done', ?)",
        terms[TERM], json.loads(Path(AIS["claude"][1]).read_text(encoding="utf-8"))["prompt"],
    )  # fmt: skip
    answers, cited = {}, {}
    checks = {
        c["url"]: c["opens"]
        for c in json.loads(Path(AIS["gemini"][1]).read_text(encoding="utf-8"))["checks"]
    }
    for name, (sid, path, method) in AIS.items():
        r = json.loads(Path(path).read_text(encoding="utf-8"))
        srun = new_id(
            cur, "INSERT INTO search_source (search_id, source_id, status) VALUES (?, ?, 'done')", run, sid
        )
        answers[sid] = new_id(
            cur,
            "INSERT INTO ai_answer (search_source_id, method, model, answer_text, raw_json, cost_usd) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            srun, method, r.get("model"), r["answer"], json.dumps(r),
            r["usd"] if isinstance(r.get("usd"), float) else None,
        )  # fmt: skip
        text = {u.rstrip(".,"): 1 for u in re.findall(r"https?://[^\s)\]>]+", r["answer"])}
        api = r.get("sources") or {}
        by_key = {}
        for u in [*text, *api]:
            by_key.setdefault(sp.canonical(u), u)
        for k, u in by_key.items():
            if k not in cited:
                opens = checks.get(u, "")
                status = int(m[1]) if (m := re.search(r"HTTP (\d+)", opens)) else None
                final = re.sub(
                    r"www\.ncbi\.nlm\.nih\.gov/pmc/articles/", "pmc.ncbi.nlm.nih.gov/articles/", u
                )  # what the site's own redirect does
                result = {200: "opens", 404: "not_found", None: None}.get(status, "unverified")
                cited[k] = new_id(
                    cur,
                    "INSERT INTO cited_url (search_id, url, url_key, title, final_url, final_key, http_status, "
                    "check_result) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                    run, u, k, (api.get(u) or {}).get("title"), final, sp.canonical(final), status, result,
                )  # fmt: skip
            cur.execute(
                "INSERT INTO answer_citation VALUES (?, ?, ?)", answers[sid], cited[k],
                k in {sp.canonical(x) for x in api},
            )  # fmt: skip

    s = json.loads(Path("output/ai/summary_conflict_test.json").read_text(encoding="utf-8"))
    sid = new_id(
        cur,
        "INSERT INTO summary (search_id, model, overall_summary, raw_json, cost_usd) VALUES (?, ?, ?, ?, ?)",
        run, s["model"], s["overall_summary"], json.dumps(s["returned"]), s["usd"],
    )  # fmt: skip
    for ai, text in s["single_summaries"].items():
        cur.execute("INSERT INTO answer_summary VALUES (?, ?, ?)", sid, answers[NAMES[ai]], text)
    for no, c in enumerate(s["claims"], 1):
        cid = new_id(
            cur, "INSERT INTO claim (summary_id, claim_no, claim_text) VALUES (?, ?, ?)", sid, no, c["claim"]
        )
        for ai, p in c["positions"].items():
            cur.execute(
                "INSERT INTO claim_position VALUES (?, ?, ?, ?, ?)", cid, answers[NAMES[ai]],
                p["stance"], p["quote"], p["quote_found"],
            )  # fmt: skip


def show(cur, title, sql, *args, limit=6):
    rows = cur.execute(sql, *args).fetchall()
    print(f"\n## {title}: {len(rows)} rows")
    for r in rows[:limit]:
        print("  ", " | ".join("-" if x is None else str(x)[:70] for x in r))
    return rows


def queries(cur):
    for t in ("search_term", "source", "search", "search_history", "search_source", "page_capture", "raw_result",
              "clean_url", "clean_url_source", "ai_answer", "cited_url", "answer_citation", "summary",
              "answer_summary", "claim", "claim_position"):  # fmt: skip
        print(f"{t}: {cur.execute(f'SELECT COUNT(*) FROM {t}').fetchone()[0]}", end="  ")
    print()

    show(cur, "History of a term, newest first", """
        SELECT r.search_id, (SELECT STRING_AGG(q.kind, ', ') FROM (SELECT DISTINCT x.kind FROM search_source s JOIN source x ON x.source_id = s.source_id WHERE s.search_id = r.search_id) q), r.started_at, r.status,
               (SELECT COUNT(*) FROM search_source s WHERE s.search_id = r.search_id AND s.status = 'done'),
               (SELECT COUNT(*) FROM search_source s WHERE s.search_id = r.search_id AND s.status = 'failed')
        FROM search r JOIN search_term t ON t.term_id = r.term_id
        WHERE t.term_text = ? ORDER BY r.search_id DESC""", key("  childhood CANCER early diagnosis  methods "))

    show(cur, "What the user did", """
        SELECT h.history_id, h.action, h.search_id, t.term_text, (SELECT STRING_AGG(q.kind, ', ') FROM (SELECT DISTINCT x.kind FROM search_source s JOIN source x ON x.source_id = s.source_id WHERE s.search_id = s.search_id) q), h.occurred_at
        FROM search_history h JOIN search s ON s.search_id = h.search_id
        JOIN search_term t ON t.term_id = s.term_id ORDER BY h.history_id""")

    new = [SAME[1][0], NEAR[4][0], UNRELATED[0][0]]
    for text, v in zip(new, load.model.embed(new)):
        show(cur, f"Similar past searches for {text!r}", """
            DECLARE @v VECTOR(384) = CAST(CAST(? AS NVARCHAR(MAX)) AS VECTOR(384));
            WITH d AS (SELECT term_id, term_text, 1 - VECTOR_DISTANCE('cosine', embedding, @v) AS similarity
                       FROM search_term WHERE embedding_model = ?)
            SELECT TOP (5) CAST(d.similarity AS DECIMAL(4, 2)), d.term_text, h.last_day, h.modes
            FROM d CROSS APPLY (
                SELECT CAST(MAX(r.started_at) AS DATE) AS last_day,
                    (SELECT STRING_AGG(k.kind, ', ') FROM (SELECT DISTINCT x.kind FROM search r2
                     JOIN search_source s ON s.search_id = r2.search_id JOIN source x ON x.source_id = s.source_id
                     WHERE r2.term_id = d.term_id AND s.status = 'done') k) AS modes
                FROM search r WHERE r.term_id = d.term_id AND EXISTS
                    (SELECT 1 FROM search_source s WHERE s.search_id = r.search_id AND s.status = 'done')) h
            WHERE d.similarity >= 0.80 AND h.last_day IS NOT NULL ORDER BY d.similarity DESC""",
            json.dumps([float(x) for x in v]), EMBED_MODEL)  # fmt: skip

    run = cur.execute(
        "SELECT MAX(search_id) FROM search r JOIN search_term t ON t.term_id = r.term_id "
        "WHERE r.prompt IS NULL AND t.term_text = ?", TERM).fetchone()[0]  # fmt: skip
    rows = show(cur, "Internet search, combined rank (RRF, 60)", """
        SELECT CAST(SUM(1.0 / (60 + s.engine_rank)) AS DECIMAL(7, 5)) AS score,
               STRING_AGG(CONCAT(x.display_name, ' #', s.engine_rank), ', ') WITHIN GROUP (ORDER BY x.source_id),
               c.url, c.title
        FROM clean_url c JOIN clean_url_source s ON s.clean_id = c.clean_id
        JOIN source x ON x.source_id = s.source_id
        WHERE c.search_id = ? GROUP BY c.clean_id, c.url, c.title ORDER BY score DESC""", run)
    print("   at least 50 URLs:", len(rows) >= 50)
    show(cur, "Raw list with engine, page and ads", """
        SELECT x.display_name, COUNT(*), SUM(CAST(w.is_ad AS INT)), COUNT(DISTINCT p.page_id), MIN(p.screenshot_path)
        FROM raw_result w JOIN page_capture p ON p.page_id = w.page_id
        JOIN search_source s ON s.search_source_id = p.search_source_id JOIN source x ON x.source_id = s.source_id
        WHERE s.search_id = ? GROUP BY x.source_id, x.display_name ORDER BY x.source_id""", run)
    show(cur, "Errors kept", """
        SELECT t.term_text, x.display_name, s.error FROM search_source s JOIN source x ON x.source_id = s.source_id
        JOIN search r ON r.search_id = s.search_id JOIN search_term t ON t.term_id = r.term_id
        WHERE s.status = 'failed'""")

    ai = cur.execute("SELECT search_id FROM search WHERE prompt IS NOT NULL").fetchone()[0]
    show(cur, "AI answers", """
        SELECT x.display_name, a.method, a.model, LEN(a.answer_text), a.cost_usd FROM ai_answer a
        JOIN search_source s ON s.search_source_id = a.search_source_id JOIN source x ON x.source_id = s.source_id
        WHERE s.search_id = ? ORDER BY x.source_id""", ai)
    show(cur, "Summary of each AI", """
        SELECT x.display_name, y.single_summary, m.model, m.cost_usd FROM summary m
        JOIN answer_summary y ON y.summary_id = m.summary_id JOIN ai_answer a ON a.answer_id = y.answer_id
        JOIN search_source s ON s.search_source_id = a.search_source_id JOIN source x ON x.source_id = s.source_id
        WHERE m.search_id = ? ORDER BY x.source_id""", ai)
    show(cur, "Answers the summary did not use", """
        SELECT a.answer_id FROM summary m JOIN search_source s ON s.search_id = m.search_id
        JOIN ai_answer a ON a.search_source_id = s.search_source_id
        WHERE m.search_id = ? AND NOT EXISTS (SELECT 1 FROM answer_summary y
            WHERE y.summary_id = m.summary_id AND y.answer_id = a.answer_id)""", ai)
    show(cur, "Agreement and disagreement", """
        SELECT CASE WHEN SUM(IIF(p.stance = 'contradict' AND p.quote_found = 1, 1, 0)) > 0 THEN 'disagreement'
                    WHEN SUM(IIF(p.stance = 'support' AND p.quote_found = 1, 1, 0)) =
                         (SELECT COUNT(*) FROM ai_answer a JOIN search_source s ON s.search_source_id = a.search_source_id
                          WHERE s.search_id = m.search_id) THEN 'agreement' ELSE 'partly mentioned' END AS class,
               c.claim_no, c.claim_text
        FROM claim c JOIN claim_position p ON p.claim_id = c.claim_id
        JOIN summary m ON m.summary_id = c.summary_id WHERE m.search_id = ?
        GROUP BY m.search_id, c.claim_no, c.claim_text
        ORDER BY MIN(IIF(p.stance = 'contradict', 0, 1)), c.claim_no""", ai, limit=4)
    label = """
        SELECT u.cited_id, u.url, u.title, u.http_status, u.check_result, u.final_hash, u.final_key,
               (SELECT STRING_AGG(CONCAT(x.display_name, ' #', s.engine_rank), ', ') FROM clean_url c
                JOIN clean_url_source s ON s.clean_id = c.clean_id JOIN source x ON x.source_id = s.source_id
                WHERE c.search_id = ? AND c.url_hash = u.final_hash) AS engines,
               IIF(EXISTS (SELECT 1 FROM clean_url c WHERE c.search_id = ? AND LEFT(c.url_key, CHARINDEX('/', c.url_key + '/') - 1)
                   = LEFT(u.final_key, CHARINDEX('/', u.final_key + '/') - 1)), 1, 0) AS same_site
        FROM cited_url u WHERE u.search_id = ?"""
    show(cur, "Citations, one row per URL", f"""
        WITH l AS ({label})
        SELECT l.url, (SELECT STRING_AGG(x.name, ', ') FROM answer_citation k JOIN ai_answer a ON a.answer_id = k.answer_id
                       JOIN search_source s ON s.search_source_id = a.search_source_id JOIN source x ON x.source_id = s.source_id
                       WHERE k.cited_id = l.cited_id) AS cited_by,
               CASE WHEN l.check_result = 'opens' AND l.engines IS NOT NULL THEN 'Also in search results'
                    WHEN l.check_result = 'opens' THEN 'Exists, not in search results'
                    WHEN l.check_result = 'not_found' THEN 'Not found'
                    WHEN l.check_result = 'unverified' THEN 'Couldn''t verify' ELSE '(not checked yet)' END AS label,
               l.engines, l.same_site, l.http_status
        FROM l ORDER BY IIF(l.check_result IS NULL, 1, 0), l.cited_id""", run, run, ai, limit=8)  # fmt: skip
    show(cur, "Citations, one row per AI: sources, same page, same site only, none, marked by the API", f"""
        WITH l AS ({label})
        SELECT x.display_name, COUNT(*), SUM(IIF(l.engines IS NOT NULL, 1, 0)),
               SUM(IIF(l.engines IS NULL AND l.same_site = 1, 1, 0)), SUM(IIF(l.engines IS NULL AND l.same_site = 0, 1, 0)),
               SUM(CAST(k.is_api_citation AS INT))
        FROM l JOIN answer_citation k ON k.cited_id = l.cited_id JOIN ai_answer a ON a.answer_id = k.answer_id
        JOIN search_source s ON s.search_source_id = a.search_source_id JOIN source x ON x.source_id = s.source_id
        GROUP BY x.source_id, x.display_name ORDER BY x.source_id""", run, run, ai)  # fmt: skip

    try:
        cur.execute("SAVE TRANSACTION two")
        cur.execute("INSERT INTO search_term (term_text, meaningful_words) VALUES (?, 5)", TERM.upper())
        print("\n## The same term in capitals: A SECOND ROW (wrong)")
    except pyodbc.IntegrityError:
        print("\n## The same term in capitals: refused, the first row is used again")
    cur.execute("UPDATE search SET status = 'running' WHERE search_id = ?", run)
    try:
        cur.execute("SAVE TRANSACTION one; UPDATE search SET status = 'running' WHERE search_id = ?", ai)
        print("\n## Two runs at the same time: ALLOWED (wrong)")
    except pyodbc.IntegrityError:
        print("\n## Two runs at the same time: refused by the database")


if __name__ == "__main__":
    main()
