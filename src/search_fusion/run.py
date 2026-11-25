"""The script that runs one search of one term. Flask starts it; it also runs on its own.

python -m search_fusion.run "search term"                    Internet search (AI search: not yet)
python -m search_fusion.run "search term" --engines bing,duckduckgo
python -m search_fusion.run --search-id 12                   a search that the GUI created

Only one search can run at a time: the database refuses a second one.
"""

import argparse
import os
import sys
from datetime import datetime

import pyodbc

from . import internet
from .config import CONFIG
from .db import connect, insert
from .terms import clean_term, meaningful_words, term_problem

ENGINES = CONFIG["internet"]["engines"]


class SearchRefused(Exception):
    pass


def create_search(conn, term, engines):
    """Save the term, the search, one row per engine, and the user's action, all or nothing."""
    term = clean_term(term)
    if problem := term_problem(term):
        raise SearchRefused(problem)
    conn.autocommit = False
    try:
        cur = conn.cursor()
        row = cur.execute("SELECT term_id FROM search_term WHERE term_text = ?", term).fetchone()
        term_id = row[0] if row else insert(
            cur, "search_term", term_text=term, meaningful_words=len(meaningful_words(term))
        )
        search_id = insert(cur, "search", term_id=term_id)
        for name in engines:
            source_id = cur.execute("SELECT source_id FROM source WHERE name = ?", name).fetchone()[0]
            insert(cur, "search_source", search_id=search_id, source_id=source_id)
        insert(cur, "search_history", action="new_search", search_id=search_id)
        conn.commit()
    except pyodbc.IntegrityError as e:
        conn.rollback()
        if "ux_one_running" in str(e):
            raise SearchRefused("Another search is running. Wait until it finishes.") from None
        raise
    except BaseException:
        conn.rollback()
        raise
    finally:
        conn.autocommit = True
    return search_id


def run_search(conn, search_id, log=print):
    """Run a search that exists in the database, and always leave it finished."""
    cur = conn.cursor()
    cur.execute("UPDATE search SET process_id = ? WHERE search_id = ?", os.getpid(), search_id)
    term = cur.execute(
        "SELECT t.term_text FROM search s JOIN search_term t ON t.term_id = s.term_id WHERE s.search_id = ?",
        search_id,
    ).fetchone()[0]
    sources = dict(cur.execute(
        "SELECT x.name, s.search_source_id FROM search_source s JOIN source x ON x.source_id = s.source_id "
        "WHERE s.search_id = ?", search_id,
    ).fetchall())  # fmt: skip
    engines = {n: i for n, i in sources.items() if n in ENGINES}
    error = None
    log(f"search {search_id}: {term} | {', '.join(sources)}")
    try:
        if engines:
            n = internet.run(cur, search_id, term, engines, chrome_done=lambda: log("Chrome is free again"))
            log(f"clean URLs: {n}")
    except Exception as e:
        error = f"{type(e).__name__}: {e}"[:4000]
        log(f"stopped: {error}")
    finally:
        cur.execute(
            "UPDATE search_source SET status = 'failed', error = COALESCE(error, 'Not run: the search stopped'), "
            "finished_at = COALESCE(finished_at, SYSDATETIME()) WHERE search_id = ? AND status IN ('waiting', 'running')",
            search_id,
        )  # fmt: skip
        done = cur.execute(
            "SELECT COUNT(*) FROM search_source WHERE search_id = ? AND status = 'done'", search_id
        ).fetchone()[0]
        cur.execute(
            "UPDATE search SET status = ?, error = ?, finished_at = SYSDATETIME() WHERE search_id = ?",
            "done" if done else "failed", error, search_id,
        )  # fmt: skip
    for r in cur.execute(
        "SELECT x.name, s.status, s.progress, s.error FROM search_source s JOIN source x ON x.source_id = s.source_id "
        "WHERE s.search_id = ? ORDER BY s.search_source_id", search_id,
    ).fetchall():  # fmt: skip
        log(f"  {r.name}: {r.status}, {r.progress}" + (f" | {r.error}" if r.error else ""))
    return search_id


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("term", nargs="?")
    ap.add_argument("--search-id", type=int)
    ap.add_argument("--engines", default=",".join(ENGINES), help="comma-separated, from: " + ", ".join(ENGINES))
    args = ap.parse_args()
    conn = connect()
    log = lambda text: print(f"{datetime.now():%H:%M:%S} {text}", flush=True)  # noqa: E731
    try:
        if args.search_id:
            search_id = args.search_id
        elif args.term:
            engines = [e.strip() for e in args.engines.split(",") if e.strip()]
            if unknown := set(engines) - set(ENGINES):
                sys.exit(f"Unknown engines: {', '.join(unknown)}")
            search_id = create_search(conn, args.term, engines)
        else:
            sys.exit(ap.format_help())
        run_search(conn, search_id, log)
    except SearchRefused as e:
        sys.exit(str(e))
    finally:
        conn.close()


if __name__ == "__main__":
    main()
