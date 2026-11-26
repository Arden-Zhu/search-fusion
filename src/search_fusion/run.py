"""The script that runs one search of one term. Flask starts it; it also runs on its own.

python -m search_fusion.run "search term"                     Internet search and AI search
python -m search_fusion.run "search term" --ais none          Internet search only
python -m search_fusion.run "search term" --engines none      AI search only
python -m search_fusion.run "search term" --engines bing --ais claude,chatgpt
python -m search_fusion.run --search-id 12                    a search that the GUI created

Order: Google and Yahoo use Chrome first. Claude, ChatGPT and Copilot call their APIs at the same
time. When Chrome is free, Bing, DuckDuckGo and Gemini open Playwright windows. Then the summary,
and the citation check of the URLs the AIs gave.
Only one search can run at a time: the database refuses a second one.
"""

import argparse
import os
import sys
import threading
from datetime import datetime

import pyodbc

from . import aisearch, citations, internet, similar, summary
from .ai import prompt as ai_prompt
from .config import CONFIG
from .db import connect, insert
from .terms import clean_term, find_term, meaningful_words, search_form, term_problem

ENGINES = CONFIG["internet"]["engines"]
AIS = CONFIG["ai"]["assistants"]


class SearchRefused(Exception):
    pass


def create_search(conn, term, engines, ais):
    """Save the term, the search, one row per engine and AI, and the user's action: all or nothing."""
    term = clean_term(term)
    if problem := term_problem(term):
        raise SearchRefused(problem)
    if not engines and not ais:
        raise SearchRefused("Choose Internet search, AI search, or both.")
    conn.autocommit = False
    try:
        cur = conn.cursor()
        row = find_term(cur, term)  # the same term when punctuation is ignored: its first form is kept
        term_id = row[0] if row else insert(
            cur, "search_term", term_text=term, meaningful_words=len(meaningful_words(term))
        )
        if row is None:
            try:
                similar.save_embedding(cur, term_id, term)
            except Exception:  # no model files: no suggestions for this term, the search still runs
                pass
        prompt = ai_prompt(search_form(term)) if ais else None
        search_id = insert(cur, "search", term_id=term_id, prompt=prompt)
        for name in [*engines, *ais]:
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
    term, prompt = cur.execute(
        "SELECT t.term_text, s.prompt FROM search s JOIN search_term t ON t.term_id = s.term_id "
        "WHERE s.search_id = ?", search_id,
    ).fetchone()  # fmt: skip
    term = search_form(term)  # the engines get it without quotes and other punctuation
    sources = dict(cur.execute(
        "SELECT x.name, s.search_source_id FROM search_source s JOIN source x ON x.source_id = s.source_id "
        "WHERE s.search_id = ?", search_id,
    ).fetchall())  # fmt: skip
    engines = {n: sources[n] for n in ENGINES if n in sources}
    ais = {n: sources[n] for n in AIS if n in sources}
    log(f"search {search_id}: {term} | {', '.join(sources)}")

    chrome_free = threading.Event()
    if not ("google" in engines or "yahoo" in engines):
        chrome_free.set()
    threads = [
        threading.Thread(target=aisearch.run_one, daemon=True,
                         args=(search_id, n, i, prompt, chrome_free if n == "gemini" else None))
        for n, i in ais.items()
    ]  # fmt: skip
    for t in threads:
        t.start()

    def chrome_done():
        chrome_free.set()
        log("Chrome is free again")

    error = None
    try:
        if engines:
            n = internet.run(cur, search_id, term, engines, chrome_done=chrome_done)
            log(f"clean URLs: {n}")
    except Exception as e:
        error = f"{type(e).__name__}: {e}"[:4000]
        log(f"stopped: {error}")
    finally:
        chrome_free.set()
        for t in threads:
            t.join()
        if ais:
            log("AI answers are in")
            summary.run(conn, search_id, log)
            try:
                citations.check(conn, search_id, log)
            except Exception as e:  # the answers and the summary stay
                log(f"citation check stopped: {type(e).__name__}: {e}")
        finish(cur, search_id, error)
    report(cur, search_id, log)
    return search_id


def finish(cur, search_id, error):
    cur.execute(
        "UPDATE search_source SET status = 'failed', error = COALESCE(error, 'Not run: the search stopped'), "
        "finished_at = COALESCE(finished_at, SYSDATETIME()) WHERE search_id = ? AND status IN ('waiting', 'running')",
        search_id,
    )  # fmt: skip
    done = cur.execute(
        "SELECT COUNT(*) FROM search_source WHERE search_id = ? AND status = 'done'", search_id
    ).fetchone()[0]
    cur.execute(
        "UPDATE search SET status = ?, error = COALESCE(?, error), finished_at = SYSDATETIME() WHERE search_id = ?",
        "done" if done else "failed", error, search_id,
    )  # fmt: skip


def report(cur, search_id, log):
    for r in cur.execute(
        "SELECT x.name, s.status, s.progress, s.error FROM search_source s JOIN source x ON x.source_id = s.source_id "
        "WHERE s.search_id = ? ORDER BY s.search_source_id", search_id,
    ).fetchall():  # fmt: skip
        log(f"  {r.name}: {r.status}, {r.progress}" + (f" | {r.error}" if r.error else ""))
    status, error = cur.execute("SELECT status, error FROM search WHERE search_id = ?", search_id).fetchone()
    log(f"search {search_id}: {status}" + (f" | {error}" if error else ""))


def names(text, allowed):
    chosen = [] if text.strip().lower() == "none" else [n.strip() for n in text.split(",") if n.strip()]
    if unknown := set(chosen) - set(allowed):
        sys.exit(f"Unknown: {', '.join(unknown)}. Choose from: {', '.join(allowed)}, or none")
    return [n for n in allowed if n in chosen]


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("term", nargs="?")
    ap.add_argument("--search-id", type=int)
    ap.add_argument("--engines", default=",".join(ENGINES), help="comma-separated, or none")
    ap.add_argument("--ais", default=",".join(AIS), help="comma-separated, or none")
    args = ap.parse_args()
    conn = connect()
    log = lambda text: print(f"{datetime.now():%H:%M:%S} {text}", flush=True)  # noqa: E731
    try:
        if args.search_id:
            search_id = args.search_id
        elif args.term:
            search_id = create_search(conn, args.term, names(args.engines, ENGINES), names(args.ais, AIS))
        else:
            sys.exit(ap.format_help())
        run_search(conn, search_id, log)
    except SearchRefused as e:
        sys.exit(str(e))
    finally:
        conn.close()


if __name__ == "__main__":
    main()
