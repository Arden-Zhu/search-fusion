"""AI search: ask one AI, and save its answer and the URLs it gave.

Each AI runs in its own thread with its own database connection. Claude, ChatGPT and Copilot only
call APIs, so they start at once; Gemini opens a Playwright window, so it waits until Chrome is free.
"""

import json

import pyodbc

from .ai import claude, gemini_web, openai_api, urls_in_text
from .db import connect, insert
from .urls import canonical

ASK = {
    "claude": claude.ask,
    "chatgpt": openai_api.chatgpt,
    "copilot": openai_api.copilot,
    "gemini": gemini_web.ask,
}


def run_one(search_id, name, search_source_id, prompt, wait=None):
    """Ask one AI and save its answer. Any error is saved, and stops only this AI."""
    conn = connect()
    cur = conn.cursor()
    try:
        if wait is not None and not wait.is_set():
            _progress(cur, search_source_id, "Waiting until Chrome is free")
            wait.wait()
        cur.execute(
            "UPDATE search_source SET status = 'running', started_at = SYSDATETIME(), progress = ? "
            "WHERE search_source_id = ?", "Waiting for the answer", search_source_id,
        )  # fmt: skip
        answer = ASK[name](prompt)
        n = save_answer(cur, search_id, search_source_id, answer)
        _progress(cur, search_source_id, f"{len(answer.text.split())} words, {n} sources", status="done")
    except Exception as e:
        _progress(cur, search_source_id, "Stopped", status="failed", error=f"{type(e).__name__}: {e}"[:4000])
    finally:
        conn.close()


def save_answer(cur, search_id, search_source_id, answer):
    """Save the answer, and every URL it gave: those the API marked as citations, and those that
    are only written in the text. Returns the number of URLs."""
    answer_id = insert(
        cur, "ai_answer", search_source_id=search_source_id, method=answer.method, model=answer.model,
        answer_text=answer.text, raw_json=json.dumps(answer.raw, ensure_ascii=False, default=str),
        cost_usd=answer.cost_usd,
    )  # fmt: skip
    cited = {}
    for url, title in answer.sources.items():
        cited.setdefault(_cited_id(cur, search_id, url, title), True)
    for url in urls_in_text(answer.text):
        cited.setdefault(_cited_id(cur, search_id, url, None), False)
    for cited_id, by_api in cited.items():
        cur.execute("INSERT INTO answer_citation VALUES (?, ?, ?)", answer_id, cited_id, by_api)
    return len(cited)


def _cited_id(cur, search_id, url, title):
    """The cited_url row of this URL in this search: found, or added. Other AIs may add it at the
    same moment, so a refused insert is looked up again."""
    key = canonical(url)[:2048]
    find = "SELECT cited_id, title FROM cited_url WHERE search_id = ? AND url_key = ?"
    row = cur.execute(find, search_id, key).fetchone()
    if row is None:
        try:
            return insert(cur, "cited_url", search_id=search_id, url=url[:2048], url_key=key,
                          title=(title or "")[:500] or None)  # fmt: skip
        except pyodbc.IntegrityError:
            row = cur.execute(find, search_id, key).fetchone()
    if title and not row.title:
        cur.execute("UPDATE cited_url SET title = ? WHERE cited_id = ?", title[:500], row.cited_id)
    return row.cited_id


def _progress(cur, search_source_id, text, **cols):
    sets = "".join(f", {k} = ?" for k in cols)
    if "status" in cols and cols["status"] in ("done", "failed"):
        sets += ", finished_at = SYSDATETIME()"
    cur.execute(f"UPDATE search_source SET progress = ?{sets} WHERE search_source_id = ?",
                text, *cols.values(), search_source_id)  # fmt: skip
