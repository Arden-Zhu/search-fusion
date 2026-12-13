# -*- coding: utf-8 -*-
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from flowkit import Chart

c = Chart(1120, 1400)
X = 440

c.box("S0", X, 48, 500, 46, [("For each AI (Claude, ChatGPT, Gemini, Copilot / Azure OpenAI)", "h")], "brown")
c.dec("D1", X, 160, 270, 84, [("How is it reached?", "s")], "brown")
c.box("API", 200, 300, 340, 82,
      [("API", "h"), ("call the API with the shared prompt", "s"), ("(Claude, ChatGPT, Copilot / Azure)", "s")], "brown")
c.box("WEB", 720, 300, 340, 82,
      [("web", "h"), ("open Gemini's web page with", "s"), ("Playwright, read the answer", "s")], "brown")
c.dec("D2", X, 476, 250, 82, [("Answer received?", "s")], "brown")
c.box("MAN", 835, 476, 270, 78,
      [("paste it by hand", "s"), ("(method = manual),", "s"), ("or record the failure", "s")], "gray")
c.box("SAVE", X, 606, 450, 60,
      [("Save the full answer", "h"), ("(ai_answer: text, method, model, cost)", "s")], "brown")
c.dec("D3", X, 720, 240, 80, [("More AIs?", "s")], "brown")
c.box("SUM", X, 848, 548, 82,
      [("Summarize the 4 answers; extract claims;", "s"), ("record each AI's stance + quoted sentence", "s"),
       ("(summary, claim, claim_position)", "s")], "purple")
c.dec("D4", X, 980, 320, 92, [("Quoted sentence really", "s"), ("in that answer?", "s")], "purple")
c.box("FLAG", 865, 980, 270, 70,
      [("flag it; the stance is not", "s"), ("counted (quote_found = 0)", "s")], "gray")
c.box("CITE", X, 1114, 480, 62,
      [("Citation check: open each cited URL", "h"), ("once (cited_url); record http_status", "s")], "brown")

# four outcome chips
c.box("CH1", 150, 1236, 236, 66, [("in_results", "h"), ("opens + in clean_url", "sm")], "brown")
c.box("CH2", 405, 1236, 236, 66, [("not_in_results", "h"), ("opens, not in clean_url", "sm")], "brown")
c.box("CH3", 665, 1236, 236, 66, [("not_found", "h"), ("404 / 410 / no domain", "sm")], "brown")
c.box("CH4", 925, 1236, 236, 66, [("unverified", "h"), ("403 / timeout / home redirect", "sm")], "brown")

c.box("DP", 535, 1356, 630, 50, [("Summary, consensus and citation labels are computed at display time", "h")], "gray")

# edges
c.connect("S0", "bottom", "D1", "top")
c.edge([c.anchor("D1", "left"), (200, 160), (200, 259)], "API", 212, 145)
c.edge([c.anchor("D1", "right"), (720, 160), (720, 259)], "web", 708, 145)
c.edge([c.anchor("API", "bottom"), (200, 402), (X, 402), c.anchor("D2", "top")])
c.edge([c.anchor("WEB", "bottom"), (720, 402), (X, 402)])
c.connect("D2", "right", "MAN", "left", label="No", lx=604, ly=462)
c.connect("D2", "bottom", "SAVE", "top", label="Yes", lx=458, ly=550)
c.edge([c.anchor("MAN", "bottom"), (835, 606), c.anchor("SAVE", "right")])
c.connect("SAVE", "bottom", "D3", "top")
# more AIs: loop back to the header on the far left
d3l = c.anchor("D3", "left")
c.edge([d3l, (68, d3l[1]), (68, 48), c.anchor("S0", "left")], "Yes: next AI", 120, 742)
c.connect("D3", "bottom", "SUM", "top", label="No", lx=458, ly=786)
c.connect("SUM", "bottom", "D4", "top")
c.connect("D4", "right", "FLAG", "left", label="No", lx=640, ly=966)
c.connect("D4", "bottom", "CITE", "top", label="Yes", lx=458, ly=1054)
c.edge([c.anchor("FLAG", "bottom"), (865, 1114), c.anchor("CITE", "right")])
# fan from the citation check to the four labels
cbx, cby = c.anchor("CITE", "bottom")
for chip, x in (("CH1", 150), ("CH2", 405), ("CH3", 665), ("CH4", 925)):
    c.edge([(cbx, cby), (cbx, 1184), (x, 1184), c.anchor(chip, "top")])
# converge the four labels to the display box
for chip, x in (("CH1", 150), ("CH2", 405), ("CH3", 665), ("CH4", 925)):
    c.edge([c.anchor(chip, "bottom"), (x, 1310)], arrow=False)
c.edge([(150, 1310), (925, 1310)], arrow=False)
c.edge([(535, 1310), c.anchor("DP", "top")])

out = pathlib.Path(__file__).parent / "software_flowchart_ai.svg"
out.write_text(c.svg(), encoding="utf-8")
print("wrote", out)
