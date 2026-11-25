"""Build output/pages/review.html and results.csv: the first 50 unique organic results per engine."""

import csv
import html
import json
import sys
from pathlib import Path

import serp_parse as sp
from bs4 import BeautifulSoup

OUT = Path("output/pages")
WANTED = 50
TERM = "Childhood cancer early diagnosis methods"
NAMES = {"google": "Google", "bing": "Bing", "yahoo": "Yahoo", "duckduckgo": "DuckDuckGo"}


def collect(engine):
    """All rows in page order. DuckDuckGo is one long page."""
    files = sorted(OUT.glob(f"{engine}[0-9]*.html"), key=lambda p: int(p.stem[len(engine) :]))
    rows, seen, ads = [], set(), 0
    for path in files:
        copied = path.read_text(encoding="utf-8")
        soup = BeautifulSoup(copied[copied.index("<") :], "lxml")
        for r in getattr(sp, engine)(soup):
            if r["is_ad"]:
                ads += 1
                continue
            key = sp.canonical(r["url"])
            if key not in seen:
                seen.add(key)
                page = path.stem[len(engine) :]
                rows.append({"rank": len(rows) + 1, "page": page, "key": key, **r})
    return rows, ads, len(files)


ROW = """<tr><td>{rank}</td><td>{page}</td><td><b>{title}</b><br>
<a href="{url}" target="_blank" rel="noreferrer">{url}</a><br>{snippet}
<div class="also">{also}</div></td>
<td>{boxes}</td></tr>"""

PAGE = """<!doctype html><html lang="zh"><meta charset="utf-8"><title>URL 核对</title><style>
body{{font:14px/1.5 "Segoe UI","Microsoft YaHei",sans-serif;margin:0;padding:16px;color:#222;background:#fff;max-width:1300px}}
table{{border-collapse:collapse;width:100%;margin-bottom:40px}}
td,th{{border:1px solid #ccc;padding:8px;vertical-align:top;text-align:left}}
td:nth-child(3){{overflow-wrap:anywhere}} td:last-child{{white-space:nowrap}}
a{{color:#186a3b}} .also{{color:#777;font-size:12px}}
#bar{{position:sticky;top:0;background:#fff;border-bottom:2px solid #333;padding:10px 0;z-index:1}}
</style><h1>URL 核对</h1><p>Search term：<b>{term}</b></p>
<div id="bar">{nav} &nbsp; <b>勾选表示有错。</b> <span id="sum"></span>
<button id="copy">复制核对结果</button></div>{body}
<script>
const boxes=[...document.querySelectorAll('input')];
function bad(){{return boxes.filter(b=>b.checked).map(b=>b.dataset.k);}}
function show(){{document.getElementById('sum').textContent='已勾选 '+bad().length+' 处';}}
boxes.forEach(b=>b.addEventListener('change',show));show();
document.getElementById('copy').addEventListener('click',()=>{{const t='有错：'+(bad().join('；')||'无');
navigator.clipboard.writeText(t).then(()=>alert('已复制'),()=>prompt('请手动复制',t));}});
</script></html>"""


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    data = {e: collect(e) for e in NAMES}
    top = {e: rows[:WANTED] for e, (rows, _, _) in data.items()}
    where = {}
    for e, rows in top.items():
        for r in rows:
            where.setdefault(r["key"], []).append(f"{NAMES[e]} {r['rank']}")
    body, nav, out = [], [], []
    for e, rows in top.items():
        _, ads, pages = data[e]
        shots = " ".join(
            f'<a href="{p.name}" target="_blank">{p.stem[len(e) :]}</a>'
            for p in sorted(OUT.glob(f"{e}[0-9]*.png"), key=lambda p: int(p.stem[len(e) :]))
        )
        trs = []
        for r in rows:
            others = [w for w in where[r["key"]] if not w.startswith(NAMES[e])]
            marks = "<br>".join(
                f'<label><input type="checkbox" data-k="{NAMES[e]} {r["rank"]} {f}"> {f}</label>'
                for f in ("title", "URL", "snippet")
            )
            trs.append(
                ROW.format(
                    rank=r["rank"], page=r["page"], boxes=marks,
                    title=html.escape(r["title"] or ""), url=html.escape(r["url"], quote=True),
                    snippet=html.escape(r["snippet"] or "（无）"),
                    also="也出现在：" + "，".join(others) if others else "",
                )
            )
            out.append({"engine": NAMES[e], **{k: r[k] for k in ("rank", "page", "title", "url", "snippet")}})
        nav.append(f'<a href="#{e}">{NAMES[e]}（{len(rows)}）</a>')
        body.append(
            f'<h2 id="{e}">{NAMES[e]}：{len(rows)} 条</h2><p>共打开 {pages} 个文件，另有广告 {ads} 条未列出。'
            f"截图：{shots}</p><table><tr><th>名次</th><th>页</th><th>结果</th><th>有错</th></tr>"
            f"{''.join(trs)}</table>"
        )
        print(NAMES[e], "listed", len(rows), "| found", len(data[e][0]), "| ads", ads, "| no snippet", sum(not r["snippet"] for r in rows))
    (OUT / "review.html").write_text(
        PAGE.format(term=TERM, nav=" ".join(nav), body="".join(body)), encoding="utf-8"
    )
    with open(OUT / "results.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, ["engine", "rank", "page", "title", "url", "snippet"])
        w.writeheader()
        w.writerows(out)
    print("listed in total", len(out), "| unique URLs", len(where))
    for n in (4, 3, 2, 1):
        print(f"  found by {n} engines:", sum(len(v) == n for v in where.values()))
    first_page = {e: {r["key"] for r in rows} for e, rows in top.items()}
    names = list(first_page)
    print({f"{a}&{b}": len(first_page[a] & first_page[b]) for i, a in enumerate(names) for b in names[i + 1 :]})


if __name__ == "__main__":
    main()
