"""Make the images of the deck in presentation/images/.

- logo.png: the GUI logo (src/search_fusion/web/static/logo.svg).
- er_diagram.png: doc/er-diagram.svg without its title line (the slide has its own title).
- data_flow.png: presentation/data_flow.svg, for checking only; the slide draws the flow with shapes.
- gui_*.png: parts of the running GUI for search 9. Start it first: python -m search_fusion --no-browser
  Only saved results are opened. Terms are typed into the search box, but Enter is never pressed and the
  Search button is never clicked, so no search starts.

Run from the project root: python presentation/make_images.py
"""

import re
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "presentation" / "images"
APP = "http://127.0.0.1:5000/"
SEARCH = 9
SIMILAR_TYPED = "Childhood cancer incidence rate by race and ethnicity"
SEARCH_PAGE_TYPED = "children cancer"  # two meaningful words: enough for similar past searches


def svg_file(page, svg_text, out, scale_note=""):
    w, h = map(float, re.search(r'viewBox="[-\d.]+ [-\d.]+ ([\d.]+) ([\d.]+)"', svg_text).groups())
    page.set_viewport_size({"width": int(w), "height": int(h)})
    page.set_content(f'<html><body style="margin:0">{svg_text}</body></html>')
    page.locator("svg").first.screenshot(path=str(out))
    print("wrote", out.relative_to(ROOT), scale_note)


def union_clip(page, selectors, pad=12):
    boxes = [page.locator(s).first.bounding_box() for s in selectors]
    x0 = min(b["x"] for b in boxes) - pad
    y0 = min(b["y"] for b in boxes) - pad
    x1 = max(b["x"] + b["width"] for b in boxes) + pad
    y1 = max(b["y"] + b["height"] for b in boxes) + pad
    return {"x": max(0, x0), "y": max(0, y0), "width": x1 - max(0, x0), "height": y1 - max(0, y0)}


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    OUT.mkdir(exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch(channel="msedge", headless=True)

        # static images, at 3x
        pg = b.new_page(device_scale_factor=3)
        logo = (ROOT / "src/search_fusion/web/static/logo.svg").read_text(encoding="utf-8")
        logo = logo.replace("<svg ", '<svg width="120" height="90" ', 1)
        svg_file(pg, logo, OUT / "logo.png")

        er = (ROOT / "doc/er-diagram.svg").read_text(encoding="utf-8")
        er = re.sub(r'<text x="40" y="36"[^>]*>[^<]*ER diagram</text>\n?', "", er)
        er = er.replace('height="994" viewBox="0 0 2020 994"', 'height="950" viewBox="0 44 2020 950"', 1)
        assert 'viewBox="0 44 2020 950"' in er and "ER diagram</text>" not in er
        pg2 = b.new_page(device_scale_factor=1.5)
        svg_file(pg2, er, OUT / "er_diagram.png", "(no title line)")

        flow = (ROOT / "presentation/data_flow.svg").read_text(encoding="utf-8")
        svg_file(pg, re.sub(r'width="\d+" height="\d+" ', "", flow, count=1), OUT / "data_flow.png")

        # the GUI, at 2x
        gui = b.new_page(viewport={"width": 1100, "height": 900}, device_scale_factor=2)

        gui.goto(APP + "#/home")
        gui.locator("input[aria-label='Search term']").fill(SIMILAR_TYPED)  # shows suggestions; Enter is never pressed
        gui.locator(".similar .one").first.wait_for(timeout=60000)
        gui.wait_for_timeout(500)
        gui.screenshot(path=str(OUT / "gui_similar.png"), clip=union_clip(gui, ["form.box", ".options", ".similar"]))
        print("wrote images/gui_similar.png")

        gui.goto(APP + f"#/internet/{SEARCH}")
        gui.locator(".res").nth(2).wait_for()
        gui.wait_for_timeout(300)
        clip = union_clip(gui, [".wrap .line", ".chips", ".res >> nth=0"])  # one result: wide enough to read on the slide
        gui.screenshot(path=str(OUT / "gui_ranking.png"), clip=clip)
        print("wrote images/gui_ranking.png")

        gui.goto(APP + f"#/ai/{SEARCH}")
        gui.locator("table.claims").wait_for()
        gui.wait_for_timeout(300)
        row = gui.locator("table.claims tbody tr").filter(has=gui.locator("td.cls.disagreement")).first
        row.locator("button.mark.no").first.click()  # opens the quote; changes nothing
        gui.wait_for_timeout(300)
        pop = gui.locator(".pop").first
        sels = ["table.claims thead", "table.claims tbody tr >> nth=0", "table.claims tbody tr >> nth=1", "table.claims tbody tr >> nth=2"]
        if pop.count():
            sels.append(".pop")
        gui.screenshot(path=str(OUT / "gui_disagreement.png"), clip=union_clip(gui, sels, pad=8))
        print("wrote images/gui_disagreement.png", "(with the quote)" if pop.count() else "(no quote popup found)")

        gui.goto(APP + f"#/ai/{SEARCH}")
        gui.locator(".legend").wait_for()
        heading = gui.locator("h2.sec", has_text="Citation check")
        table = heading.locator("xpath=following-sibling::div[contains(@class,'table-responsive')][1]/table")
        heading.evaluate("e => e.scrollIntoView({block: 'start'})")
        gui.wait_for_timeout(300)
        gui.screenshot(path=str(OUT / "gui_citations.png"), clip=_clip_two(gui, heading, table))
        print("wrote images/gui_citations.png")

        # the search page: two words typed, both kinds of search checked, the similar and recent searches
        gui.goto(APP + "#/home")
        gui.locator("input[aria-label='Search term']").fill(SEARCH_PAGE_TYPED)  # Enter is never pressed
        for label in ("Internet search", "AI search"):
            gui.locator("label.opt", has_text=label).locator("input").check()
        gui.locator(".similar .one").first.wait_for(timeout=60000)
        gui.wait_for_timeout(500)
        recent = ".mid > div.text-start:not(.similar)"
        gui.screenshot(path=str(OUT / "gui_search.png"), clip=union_clip(gui, ["h1", "form.box", ".options", ".similar", recent]))
        print("wrote images/gui_search.png")

        # the top of each results page, with the header and the tabs
        gui.goto(APP + f"#/internet/{SEARCH}")
        gui.locator(".res").nth(3).wait_for()
        gui.wait_for_timeout(300)
        gui.screenshot(path=str(OUT / "gui_internet_output.png"), clip=union_clip(gui, ["header.bar", ".res >> nth=2"], pad=10))
        print("wrote images/gui_internet_output.png")

        gui.goto(APP + f"#/ai/{SEARCH}")
        gui.locator(".card2.diff").wait_for()
        gui.wait_for_timeout(300)
        # the top of the page down to the summary (the disagreement below it is on the next slide), then the
        # summary of each AI further down
        gui.screenshot(path=str(OUT / "gui_ai_output.png"), clip=union_clip(gui, ["header.bar", ".full + .card2"], pad=10))
        print("wrote images/gui_ai_output.png")
        each = gui.locator("h2.sec", has_text="Summary of each AI")
        each.evaluate("e => e.scrollIntoView({block: 'start'})")
        gui.wait_for_timeout(300)
        gui.screenshot(path=str(OUT / "gui_ai_each.png"), clip=_clip_two(gui, each, gui.locator(".grid").first))
        print("wrote images/gui_ai_each.png")
        b.close()


def _clip_two(page, a, b, pad=10):
    boxes = [a.bounding_box(), b.bounding_box()]
    x0 = min(x["x"] for x in boxes) - pad
    y0 = min(x["y"] for x in boxes) - pad
    x1 = max(x["x"] + x["width"] for x in boxes) + pad
    y1 = max(x["y"] + x["height"] for x in boxes) + 2  # no bottom pad: the legend starts right below
    return {"x": x0, "y": y0, "width": x1 - x0, "height": y1 - y0}


if __name__ == "__main__":
    main()
