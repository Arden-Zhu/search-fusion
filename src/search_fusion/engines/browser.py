"""Bing and DuckDuckGo in a browser window that Playwright opens. Needs no mouse or keyboard.

The browser is not disguised. A challenge page stops the engine and is never worked around.
"""

import random
import time
from urllib.parse import quote_plus, urljoin

from bs4 import BeautifulSoup
from playwright.sync_api import Error

from ..config import CONFIG
from . import EngineStopped, Page, parse
from .blocks import find_block, says_no_results

SITES = {
    "bing": "https://www.bing.com/search?q={q}&cc=us",
    "duckduckgo": "https://duckduckgo.com/?q={q}&kl=us-en",
}
BING_NEXT = "a.sb_pagN[href]"
DDG_MORE = "#more-results"


def pages(name, term, browser):
    """Yield the results pages of Bing, or the growing page of DuckDuckGo, until the caller stops.

    DuckDuckGo shows one page that grows with "More results": each yield holds only the new rows.
    """
    context = browser.new_context(viewport={"width": 1366, "height": 900}, locale="en-US",
                                  color_scheme="light")  # fmt: skip
    page = context.new_page()
    status = {}
    page.on("response", lambda r: r.request.is_navigation_request() and status.update(code=r.status))
    low, high = CONFIG["internet"]["page_pause_seconds"]
    url, shown = SITES[name].format(q=quote_plus(term)), 0
    try:
        for n in range(CONFIG["internet"]["max_pages"]):
            if n:
                time.sleep(random.uniform(low, high))
            if name == "duckduckgo" and n:
                more = page.locator(DDG_MORE)
                if not more.count():
                    return
                more.scroll_into_view_if_needed()
                more.click()
                page.wait_for_timeout(4000)
            else:
                goto(page, url, status)
                page.wait_for_timeout(5000)
            body = page.inner_text("body")
            block = find_block(page.url, status.get("code"), body)
            if block:
                raise EngineStopped(f"blocked: {block}")
            html = page.content()
            rows = list(getattr(parse, name)(BeautifulSoup(html, "lxml")))
            if name == "duckduckgo":
                rows, shown = rows[shown:], len(rows)
            nothing = not rows and n == 0 and says_no_results(body)
            yield Page(n + 1, page.url, html, page.screenshot(full_page=True), rows, nothing)
            if name == "bing":
                link = page.locator(BING_NEXT).first
                if not link.count():
                    return
                url = urljoin(page.url, link.get_attribute("href"))
    finally:
        context.close()


def goto(page, url, status):
    """One retry after a server error. A refusal is never retried."""
    try:
        return page.goto(url, wait_until="domcontentloaded", timeout=45000)
    except Error:
        if status.get("code") in (403, 429, 999):
            raise
        time.sleep(20)
        return page.goto(url, wait_until="domcontentloaded", timeout=45000)
