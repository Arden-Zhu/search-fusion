"""Citation check against a small HTTP server on this computer: no request leaves it."""

import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from search_fusion import citations
from search_fusion.web.queries import citation_label


class Pages(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/slow":
            time.sleep(2)
        status = {"/": 200, "/ok": 200, "/slow": 200, "/gone": 404, "/forbidden": 403, "/moved": 301}.get(self.path, 404)
        self.send_response(status)
        if status == 301:
            self.send_header("Location", "/")
        self.end_headers()

    def log_message(self, *args):
        pass


@pytest.fixture(scope="module")
def site():
    server = ThreadingHTTPServer(("127.0.0.1", 0), Pages)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{server.server_port}"
    server.shutdown()


def check(url):
    status, final, error = citations.open_once(url)
    return citations.classify(status, error, url, final)


def test_open_once(site, monkeypatch):
    monkeypatch.setitem(citations.C, "timeout_seconds", 1)
    assert check(site + "/ok") == ("opens", None)
    assert check(site + "/gone") == ("not_found", "HTTP 404")
    assert check(site + "/forbidden") == ("unverified", "HTTP 403")
    assert check(site + "/moved") == ("unverified", "sent to the home page")
    assert check(site + "/slow") == ("unverified", "timeout")
    assert check(site + "/") == ("opens", None)  # a home page that was asked for is fine


def test_classify_without_a_server():
    assert citations.classify(None, "no such domain", "https://x.example/a", "https://x.example/a") == ("not_found", "no such domain")
    assert citations.classify(406, None, "https://cancer.org/a", "https://cancer.org/a") == ("unverified", "HTTP 406")
    assert citations.classify(None, "certificate problem", "https://x/a", "https://x/a") == ("unverified", "certificate problem")


def test_labels():
    assert citation_label("opens", True, True) == "in_results"
    assert citation_label("opens", False, True) == "not_in_results"
    assert citation_label("opens", False, False) == "opens"  # no Internet search to compare with
    assert citation_label("not_found", False, True) == "not_found"
    assert citation_label("unverified", True, True) == "unverified"
    assert citation_label(None, False, True) == "unchecked"
