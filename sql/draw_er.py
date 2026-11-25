"""Draw the ER diagram from sql/schema.sql: boxes placed by hand, lines from foreign keys."""

import re
import sys
from pathlib import Path
from xml.sax.saxutils import escape

sys.stdout.reconfigure(encoding="utf-8")
SQL = Path("sql/schema.sql").read_text(encoding="utf-8")
OUT = Path("doc/er-diagram")

AREA = {
    "Searches": ("#1f5f8b", "#e8f1f8"),
    "Internet search": ("#2f6b3a", "#e9f4ea"),
    "AI search": ("#8a4b12", "#faf0e4"),
    "Summary": ("#6a3d8a", "#f3ebf8"),
}
# table: (area, column, row order is the order here)
PLACE = {
    "search_term": ("Searches", 0), "search": ("Searches", 0), "search_history": ("Searches", 0), "source": ("Searches", 0),
    "search_source": ("Searches", 1), "page_capture": ("Searches", 1),
    "raw_result": ("Internet search", 2), "clean_url": ("Internet search", 2), "clean_url_source": ("Internet search", 2),
    "ai_answer": ("AI search", 3), "cited_url": ("AI search", 3), "answer_citation": ("AI search", 3),
    "summary": ("Summary", 4), "answer_summary": ("Summary", 4), "claim": ("Summary", 4), "claim_position": ("Summary", 4),
}  # fmt: skip

tables, fks = {}, []
for name, body in re.findall(r"CREATE TABLE (\w+) \((.*?)\n\);", SQL, re.S):
    cols, pk = [], []
    for line in body.splitlines():
        code = line.split("--")[0].strip().rstrip(",")
        if not code:
            continue
        if m := re.match(r"PRIMARY KEY \((.*)\)", code):
            pk = [c.strip() for c in m[1].split(",")]
            continue
        if re.match(r"(UNIQUE \(|CHECK)", code):
            continue
        m = re.match(r"(\w+)\s+(AS\b.*|[A-Z0-9]+(?:\s*\([^)]*\))?)", code)
        if not m:
            continue
        col, typ = m[1], ("BINARY(32)" if m[2].startswith("AS") else re.sub(r"\s+", "", m[2]))
        ref = re.search(r"REFERENCES (\w+)", code)
        if "PRIMARY KEY" in code:
            pk.append(col)
        null = "NOT NULL" not in code and "PRIMARY KEY" not in code and not m[2].startswith("AS")
        cols.append([col, typ, null, ref[1] if ref else None, "UNIQUE" in code])
        if ref:
            fks.append((name, col, ref[1], "UNIQUE" in code))
    tables[name] = (cols, pk)
assert set(tables) == set(PLACE), set(tables) ^ set(PLACE)

W, ROW, HEAD, GAPX, GAPY, TOP = 300, 21, 30, 110, 46, 96
X = [40 + c * (W + GAPX) for c in range(5)]
pos, y = {}, dict.fromkeys(range(5), TOP)
for t, (_, c) in PLACE.items():
    h = HEAD + ROW * len(tables[t][0]) + 8
    pos[t] = (X[c], y[c], h)
    y[c] += h + GAPY
WIDTH, HEIGHT = X[4] + W + 40, max(y.values()) + 10

s = [
    f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{HEIGHT}" viewBox="0 0 {WIDTH} {HEIGHT}" '
    'font-family="Segoe UI, Arial, sans-serif">',
    f'<rect width="{WIDTH}" height="{HEIGHT}" fill="#ffffff"/>',
    '<text x="40" y="36" font-size="22" font-weight="600" fill="#222">DE_WEB_SEARCH: ER diagram</text>',
]
lx = 40
for a, (dark, _) in AREA.items():
    s.append(f'<rect x="{lx}" y="52" width="16" height="16" fill="{dark}"/><text x="{lx + 22}" y="65" font-size="14" fill="#333">{a}</text>')
    lx += 60 + 8 * len(a)
s.append(
    f'<text x="{lx + 10}" y="65" font-size="14" fill="#555">PK primary key, FK foreign key, U unique, ? may be empty. '
    "The fork end of a line is the &quot;many&quot; side.</text>"
)


def col_y(t, col):
    i = [c[0] for c in tables[t][0]].index(col)
    return pos[t][1] + HEAD + ROW * i + ROW / 2 + 4


lanes = {}


def lane(gap, y1, y2):
    """A free vertical track in the gap between two columns of boxes."""
    used = lanes.setdefault(gap, [])
    lo, hi = min(y1, y2) - 6, max(y1, y2) + 6
    n = 0
    while any(k == n and not (hi < a or lo > b) for k, a, b in used):
        n += 1
    used.append((n, lo, hi))
    return n


lines = []
for t, col, ref, one in sorted(fks, key=lambda f: abs(PLACE[f[0]][1] - PLACE[f[2]][1])):
    ct, cr = PLACE[t][1], PLACE[ref][1]
    y1, y2 = col_y(t, col), col_y(ref, tables[ref][1][0])
    color = AREA[PLACE[t][0]][0]
    if ct == cr:  # same column: go around the right side
        gap, x1, x2 = ct, X[ct] + W, X[cr] + W
        xm = X[ct] + W + 16 + 12 * lane(gap, y1, y2)
        path, fork, bar = f"M{x1},{y1} H{xm} V{y2} H{x2}", (x1, y1, 1), (x2, y2, 1)
    elif ct == cr + 1:  # the parent is one column to the left
        gap, x1, x2 = cr, X[ct], X[cr] + W
        xm = X[cr] + W + 16 + 12 * lane(gap, y1, y2)
        path, fork, bar = f"M{x1},{y1} H{xm} V{y2} H{x2}", (x1, y1, -1), (x2, y2, 1)
    elif cr == ct + 1:  # the parent is one column to the right
        gap, x1, x2 = ct, X[ct] + W, X[cr]
        xm = X[ct] + W + 16 + 12 * lane(gap, y1, y2)
        path, fork, bar = f"M{x1},{y1} H{xm} V{y2} H{x2}", (x1, y1, 1), (x2, y2, -1)
    else:  # further away: along the top or the bottom
        left_gap, right_gap = cr, ct - 1
        k = lanes.setdefault("bus", [0])
        yb = HEIGHT + 4 + 14 * k[0]
        k[0] += 1
        x1, x2 = X[ct], X[cr] + W
        xa = X[right_gap] + W + 16 + 12 * lane(right_gap, y1, yb)
        xb = X[left_gap] + W + 16 + 12 * lane(left_gap, y2, yb)
        path, fork, bar = f"M{x1},{y1} H{xa} V{yb} H{xb} V{y2} H{x2}", (x1, y1, -1), (x2, y2, 1)
    lines.append((path, color, fork, bar, one))
H2 = HEIGHT + 20 + 14 * lanes.get("bus", [0])[0]
s[0] = s[0].replace(f'height="{HEIGHT}"', f'height="{H2}"').replace(f"0 0 {WIDTH} {HEIGHT}", f"0 0 {WIDTH} {H2}")
s[1] = s[1].replace(f'height="{HEIGHT}"', f'height="{H2}"')

for path, color, (fx, fy, fd), (bx, by, bd), one in lines:
    s.append(f'<path d="{path}" fill="none" stroke="{color}" stroke-width="1.6" stroke-linejoin="round"/>')
    if one:
        s.append(f'<path d="M{fx + 7 * fd},{fy - 5} v10" stroke="{color}" stroke-width="1.6"/>')
    else:
        s.append(f'<path d="M{fx + 10 * fd},{fy} L{fx},{fy - 6} M{fx + 10 * fd},{fy} L{fx},{fy + 6}" fill="none" stroke="{color}" stroke-width="1.6"/>')
    s.append(f'<path d="M{bx + 7 * bd},{by - 5} v10" stroke="{color}" stroke-width="1.6"/>')

for t, (cols, pk) in tables.items():
    x, yy, h = pos[t]
    dark, light = AREA[PLACE[t][0]]
    s.append(f'<rect x="{x}" y="{yy}" width="{W}" height="{h}" fill="#ffffff" stroke="{dark}" stroke-width="1.5"/>')
    s.append(f'<rect x="{x}" y="{yy}" width="{W}" height="{HEAD}" fill="{dark}"/>')
    s.append(f'<text x="{x + 10}" y="{yy + 20}" font-size="15" font-weight="600" fill="#ffffff">{t}</text>')
    for i, (c, typ, null, ref, uniq) in enumerate(cols):
        cy = yy + HEAD + ROW * i + 4
        if c in pk:
            s.append(f'<rect x="{x + 1}" y="{cy}" width="{W - 2}" height="{ROW}" fill="{light}"/>')
        tag = " ".join(k for k, on in (("PK", c in pk), ("FK", bool(ref)), ("U", uniq)) if on)
        s.append(f'<text x="{x + 8}" y="{cy + 15}" font-size="11" fill="{dark}" font-weight="600">{tag}</text>')
        s.append(f'<text x="{x + 54}" y="{cy + 15}" font-size="13" fill="#222">{c}{" ?" if null else ""}</text>')
        s.append(f'<text x="{x + W - 8}" y="{cy + 15}" font-size="11" fill="#666" text-anchor="end">{escape(typ.lower())}</text>')
s.append("</svg>")
OUT.with_suffix(".svg").write_text("\n".join(s), encoding="utf-8")
print(len(tables), "tables,", len(fks), "foreign keys", WIDTH, H2)

from playwright.sync_api import sync_playwright  # noqa: E402

with sync_playwright() as p:
    b = p.chromium.launch(channel="msedge", headless=True)
    pg = b.new_page(viewport={"width": WIDTH, "height": H2}, device_scale_factor=1.5)
    pg.goto(OUT.with_suffix(".svg").resolve().as_uri())
    pg.screenshot(path=str(OUT.with_suffix(".png")))
    b.close()
