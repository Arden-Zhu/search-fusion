# -*- coding: utf-8 -*-
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from flowkit import Chart

c = Chart(1040, 1248)
X = 450  # spine

c.box("S0", X, 48, 430, 46, [("For each of the 4 engines (Google, Bing, Yahoo, DuckDuckGo)", "h")], "green")
c.dec("D1", X, 156, 250, 84, [("Which engine?", "s")], "green")
c.box("CL", 220, 288, 320, 80,
      [("Google / Yahoo:", "h"), ("drive the user's own Chrome,", "s"), ("copy the whole page HTML", "s")], "green")
c.box("CR", 690, 288, 320, 80,
      [("Bing / DuckDuckGo:", "h"), ("load in a Playwright window,", "s"), ("read the page HTML", "s")], "green")
c.box("L", X, 404, 300, 46, [("Open the next result page", "h")], "green")
c.dec("D2", X, 500, 236, 82, [("Page loaded", "s"), ("OK?", "s")], "green")
c.box("ERR", 810, 500, 220, 66, [("record the error,", "s"), ("skip this engine", "s")], "gray")
c.box("SAVE", X, 624, 460, 84,
      [("Save screenshot + HTML (page_capture);", "s"), ("parse each href, unwrap redirects;", "s"),
       ("mark ads (is_ad); save raw_result", "s")], "green")
c.dec("D3", X, 748, 248, 88, [("50 results, or", "s"), ("no new ones?", "s")], "green")
c.box("WAIT", 150, 748, 150, 48, [("wait 10-20 s", "s")], "gray")
c.dec("D4", X, 876, 252, 82, [("All 4 engines", "s"), ("done?", "s")], "green")
c.box("TR", X, 996, 486, 60,
      [("Transform: remove ads, canonical url_key,", "s"), ("de-duplicate across engines", "s")], "gray")
c.box("LD", X, 1086, 486, 60,
      [("Load: save clean list (clean_url +", "s"), ("clean_url_source: engine, rank)", "s")], "gray")
c.box("DP", X, 1170, 440, 48, [("RRF combined ranking (computed at display time)", "h")], "green")

# edges
c.connect("S0", "bottom", "D1", "top")
d1l = c.anchor("D1", "left"); d1r = c.anchor("D1", "right")
c.edge([d1l, (220, d1l[1]), (220, 248)], "Google / Yahoo", 232, 138)
c.edge([d1r, (690, d1r[1]), (690, 248)], "Bing / DuckDuckGo", 690, 138)
c.edge([c.anchor("CL", "bottom"), (220, 404), c.anchor("L", "left")])
c.edge([c.anchor("CR", "bottom"), (690, 404), c.anchor("L", "right")])
c.connect("L", "bottom", "D2", "top")
c.connect("D2", "right", "ERR", "left", label="No", lx=712, ly=488)
c.connect("D2", "bottom", "SAVE", "top", label="Yes", lx=468, ly=562)
c.connect("SAVE", "bottom", "D3", "top")
c.connect("D3", "left", "WAIT", "right", label="No", lx=300, ly=736)
# wait loops back up into L (top)
c.edge([c.anchor("WAIT", "top"), (150, 381), (X, 381), c.anchor("L", "top")])
c.connect("D3", "bottom", "D4", "top", label="Yes", lx=468, ly=824)
# error joins the "done?" check
c.edge([c.anchor("ERR", "bottom"), (810, 876), c.anchor("D4", "right")])
# not all done: next engine, far-left loop back to the header
d4l = c.anchor("D4", "left")
c.edge([d4l, (62, d4l[1]), (62, 48), c.anchor("S0", "left")], "No: next engine", 150, 894)
c.connect("D4", "bottom", "TR", "top", label="Yes", lx=468, ly=940)
c.connect("TR", "bottom", "LD", "top")
c.connect("LD", "bottom", "DP", "top")

c.note(X, 1232, "Transform and Load write the database; the RRF ranking is computed when the page is shown, never stored.")

out = pathlib.Path(__file__).parent / "software_flowchart_internet.svg"
out.write_text(c.svg(), encoding="utf-8")
print("wrote", out)
