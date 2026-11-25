"""Extract and load: run the search engines, save every page and its raw results, then clean.

Google and Yahoo run first in Chrome. Bing and DuckDuckGo run after them in a Playwright window,
which could otherwise take the focus away from Chrome while keys are sent.
"""

from playwright.sync_api import sync_playwright

from . import clean
from .config import CONFIG, data_dir
from .db import insert
from .urls import canonical

CHROME = ("google", "yahoo")
LIMIT = CONFIG["internet"]["results_per_engine"]
IDLE = CONFIG["internet"]["idle_pages"]


def run(cur, search_id, term, sources, chrome_done=None):
    """sources: {engine name: search_source_id}. chrome_done is called when Chrome is free again."""
    folder = data_dir() / f"search_{search_id}"
    folder.mkdir(parents=True, exist_ok=True)
    order = [n for n in CONFIG["internet"]["engines"] if n in sources]
    in_chrome = [n for n in order if n in CHROME]
    if in_chrome:
        from .engines import chrome  # Windows only: keyboard, clipboard and screen

        for name in in_chrome:
            run_engine(cur, name, sources[name], folder, chrome.pages(name, term))
    if chrome_done:
        chrome_done()
    rest = [n for n in order if n not in CHROME]
    if rest:
        from .engines import browser

        with sync_playwright() as p:
            edge = p.chromium.launch(channel="msedge", headless=False)
            try:
                for name in rest:
                    run_engine(cur, name, sources[name], folder, browser.pages(name, term, edge))
            finally:
                edge.close()
    return clean.save(cur, search_id, order)


def progress(cur, search_source_id, text, **cols):
    sets = "".join(f", {k} = ?" for k in cols)
    cur.execute(
        f"UPDATE search_source SET progress = ?{sets} WHERE search_source_id = ?",
        text, *cols.values(), search_source_id,
    )  # fmt: skip


def run_engine(cur, name, search_source_id, folder, pages):
    """Save each page and its raw results, up to LIMIT raw results. Any error stops only this engine."""
    cur.execute(
        "UPDATE search_source SET status = 'running', started_at = SYSDATETIME(), progress = ? "
        "WHERE search_source_id = ?", "Opening the first page", search_source_id,
    )  # fmt: skip
    raw = ads = n_pages = idle = 0
    seen, nothing = set(), False
    try:
        for page in pages:
            n_pages += 1
            nothing = nothing or page.no_results
            stem = folder / f"{name}_{page.page_no}"
            stem.with_suffix(".html").write_text(page.html, encoding="utf-8")
            stem.with_suffix(".png").write_bytes(page.png)
            page_id = insert(
                cur, "page_capture", search_source_id=search_source_id, page_no=page.page_no,
                page_url=page.url[:2048], screenshot_path=stem.with_suffix(".png").as_posix(),
                html_path=stem.with_suffix(".html").as_posix(),
            )  # fmt: skip
            new = 0
            for r in page.rows:
                if raw >= LIMIT:
                    break
                if len(r["url"]) > 2048:
                    continue
                raw += 1
                ads += r["is_ad"]
                insert(
                    cur, "raw_result", page_id=page_id, raw_position=raw, title=(r["title"] or "")[:500] or None,
                    url=r["url"], snippet=(r["snippet"] or "")[:2000] or None, is_ad=r["is_ad"],
                )  # fmt: skip
                if not r["is_ad"] and canonical(r["url"]) not in seen:
                    seen.add(canonical(r["url"]))
                    new += 1
            progress(cur, search_source_id, f"Page {n_pages}, {raw} results")
            idle = 0 if new else idle + 1
            if raw >= LIMIT or idle >= IDLE:
                break
        summary = f"{raw} results, {n_pages} pages, {ads} ads"
        if raw:
            progress(cur, search_source_id, summary, status="done", finished_at=_now())
        else:
            error = ("The engine found no results for this term" if nothing else
                     "No results could be read from the page: its layout may have changed (see the screenshot)")
            progress(cur, search_source_id, summary, status="failed", finished_at=_now(), error=error)
    except Exception as e:
        progress(cur, search_source_id, f"Stopped after {raw} results", status="failed",
                 finished_at=_now(), error=f"{type(e).__name__}: {e}"[:4000])  # fmt: skip
    finally:
        pages.close()


def _now():
    from datetime import datetime

    return datetime.now().replace(microsecond=0)
