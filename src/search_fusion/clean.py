"""Transform: remove ads, remove repeats within each engine, and merge the engines into one list."""

from .urls import canonical


def merge(rows_by_engine):
    """rows_by_engine: [(source_id, raw rows in their order)], engines in the configured order.

    Returns one entry per page: its URL, title and snippet as the first engine showed them, and for
    each engine that found it, its rank after ads and repeats are removed and the raw row.
    """
    clean = {}
    for source_id, rows in rows_by_engine:
        rank = 0
        for r in rows:
            if r["is_ad"]:
                continue
            key = canonical(r["url"])
            entry = clean.setdefault(
                key, {"key": key, "url": r["url"], "title": r["title"], "snippet": r["snippet"], "by": {}}
            )
            if source_id in entry["by"]:
                continue  # the same page again in this engine
            rank += 1
            entry["by"][source_id] = (rank, r.get("raw_id"))
    return list(clean.values())


def save(cur, search_id, engine_order):
    """Build clean_url and clean_url_source from the raw results of one search. Can be run again."""
    rows = cur.execute(
        """SELECT x.name, s.source_id, w.raw_id, w.url, w.title, w.snippet, w.is_ad
           FROM raw_result w JOIN page_capture p ON p.page_id = w.page_id
           JOIN search_source s ON s.search_source_id = p.search_source_id
           JOIN source x ON x.source_id = s.source_id
           WHERE s.search_id = ? ORDER BY w.raw_position""",
        search_id,
    ).fetchall()
    by_engine = {}
    for r in rows:
        by_engine.setdefault(r.name, (r.source_id, []))[1].append(
            {"raw_id": r.raw_id, "url": r.url, "title": r.title, "snippet": r.snippet, "is_ad": r.is_ad}
        )
    merged = merge([by_engine[n] for n in engine_order if n in by_engine])
    cur.execute(
        "DELETE u FROM clean_url_source u JOIN clean_url c ON c.clean_id = u.clean_id WHERE c.search_id = ?",
        search_id,
    )
    cur.execute("DELETE FROM clean_url WHERE search_id = ?", search_id)
    for c in merged:
        clean_id = cur.execute(
            "INSERT INTO clean_url (search_id, url, url_key, title, snippet) OUTPUT INSERTED.clean_id "
            "VALUES (?, ?, ?, ?, ?)",
            search_id, c["url"], c["key"], c["title"], c["snippet"],
        ).fetchone()[0]  # fmt: skip
        for source_id, (rank, raw_id) in c["by"].items():
            cur.execute("INSERT INTO clean_url_source VALUES (?, ?, ?, ?)", clean_id, source_id, rank, raw_id)
    return len(merged)
