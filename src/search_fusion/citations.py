"""Citation check: open every URL the AIs gave, once, and see whether the page exists.

Plain HTTP, one try per URL, no retry after a refusal. Only the status and the address after
redirects are kept; the page body is not read. Comparing with the search results happens when the
results are shown, so a later Internet search is used without checking again.

python -m search_fusion.citations 12     checks the URLs of search 12 that are not checked yet
"""

import socket
import ssl
import sys
from concurrent.futures import ThreadPoolExecutor
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlsplit
from urllib.request import Request, urlopen

from .config import CONFIG
from .db import connect
from .urls import canonical

C = CONFIG["citations"]
AGENT = "SearchFusion/0.1 (citation check for a class project)"
SAFE = ":/?#[]@!$&'()*+,;=%~"


def classify(status, error, url, final_url):
    """(check_result, note) from what the request gave."""
    if status is not None and 200 <= status < 300:
        if is_home_page(final_url) and not is_home_page(url):
            return "unverified", "sent to the home page"
        return "opens", None
    if status in (404, 410):
        return "not_found", f"HTTP {status}"
    if status is None and error == "no such domain":
        return "not_found", error
    return "unverified", f"HTTP {status}" if status else error


def is_home_page(url):
    return urlsplit(url).path.strip("/") == "" and not urlsplit(url).query


def open_once(url):
    """(status, final URL, error). Reads no body."""
    try:
        req = Request(quote(url, safe=SAFE), headers={"User-Agent": AGENT, "Accept": "text/html,*/*"})
        with urlopen(req, timeout=C["timeout_seconds"]) as r:
            return r.status, r.geturl(), None
    except HTTPError as e:
        return e.code, e.geturl() or url, None
    except URLError as e:
        reason = e.reason
        if isinstance(reason, socket.gaierror):
            return None, url, "no such domain"
        if isinstance(reason, (TimeoutError, socket.timeout)):
            return None, url, "timeout"
        if isinstance(reason, ssl.SSLError):
            return None, url, "certificate problem"
        return None, url, str(reason)[:150]
    except (TimeoutError, socket.timeout):
        return None, url, "timeout"
    except Exception as e:  # a broken address, a dropped connection
        return None, url, f"{type(e).__name__}: {e}"[:150]


def check(conn, search_id, log=print):
    """Check the URLs of a search that are not checked yet. Returns how many were checked."""
    cur = conn.cursor()
    todo = cur.execute("SELECT cited_id, url FROM cited_url WHERE search_id = ? AND checked_at IS NULL",
                       search_id).fetchall()  # fmt: skip
    if not todo:
        return 0
    with ThreadPoolExecutor(max_workers=C["parallel"]) as pool:
        for (cited_id, url), (status, final, error) in zip(todo, pool.map(lambda r: open_once(r.url), todo)):
            result, note = classify(status, error, url, final)
            cur.execute(
                "UPDATE cited_url SET final_url = ?, final_key = ?, http_status = ?, check_result = ?, "
                "check_error = ?, checked_at = SYSDATETIME() WHERE cited_id = ?",
                final[:2048], canonical(final)[:2048], status, result, (note or "")[:200] or None, cited_id,
            )  # fmt: skip
    log(f"citation check: {len(todo)} URLs")
    return len(todo)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    if len(sys.argv) != 2 or not sys.argv[1].isdigit():
        sys.exit(__doc__)
    c = connect()
    try:
        check(c, int(sys.argv[1]))
    finally:
        c.close()
