import base64

from search_fusion.urls import canonical, unwrap


def test_unwrap_redirect_links():
    target = "https://example.org/a?b=1"
    bing = "https://www.bing.com/ck/a?!&&p=x&u=a1" + base64.urlsafe_b64encode(target.encode()).decode().rstrip("=")
    yahoo = "https://r.search.yahoo.com/_ylt=x/RV=2/RE=1/RO=10/RU=https%3a%2f%2fexample.org%2fa%3fb%3d1/RK=2/RS=y"
    ddg = "https://duckduckgo.com/l/?uddg=https%3A%2F%2Fexample.org%2Fa%3Fb%3D1&rut=z"
    assert unwrap(bing) == unwrap(yahoo) == unwrap(ddg) == target
    assert unwrap(target) == target


def test_canonical_ignores_www_slash_and_tracking():
    a = "https://www.Example.org/page/?utm_source=x&b=2&a=1&gclid=9"
    b = "http://example.org/page?a=1&b=2"
    assert canonical(a) == canonical(b) == "example.org/page?a=1&b=2"
    assert canonical("https://example.org/page") != canonical("https://example.org/other")
