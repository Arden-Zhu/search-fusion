# -*- coding: utf-8 -*-
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).parent))
from flowkit import Chart

c = Chart(980, 740)

# --- gating spine (blue) ---
c.term("A", 250, 52, 232, 46, [("Enter a search term", "h")], "blue")
c.dec("B", 250, 156, 250, 92, [("At least 5", "s"), ("meaningful words?", "s")], "blue")
c.dec("G", 250, 300, 276, 92, [("Similar past", "s"), ("search found?", "s")], "blue")
c.dec("H", 585, 300, 236, 96, [("Open the saved", "s"), ("result?", "s")], "blue")
c.box("J", 250, 440, 330, 54, [("Run the search", "h"), ("(one search at a time)", "sm")], "gray")

# --- two lanes ---
c.box("IN", 250, 572, 336, 82,
      [("Internet search (ETL)", "h"), ("4 engines -> clean URLs -> RRF", "s"), ("detailed in Figure 2b", "sm")], "green")
c.box("AI", 628, 572, 336, 82,
      [("AI search", "h"), ("4 AIs -> summary -> citation check", "s"), ("detailed in Figure 2c", "sm")], "brown")

c.term("T", 439, 690, 320, 50, [("Show the results in the GUI", "h")], "gray")

# --- edges ---
c.connect("A", "bottom", "B", "top")
# B No: loop back to A
bx, by = c.anchor("B", "left"); ax, ay = c.anchor("A", "left")
c.edge([(bx, by), (78, by), (78, ay), (ax, ay)], "No: keep typing", 70, 112)
c.connect("B", "bottom", "G", "top", label="Yes", lx=268, ly=228)
c.connect("G", "right", "H", "left", label="Yes", lx=452, ly=288)
c.connect("G", "bottom", "J", "top", label="No", lx=268, ly=388)
# H Yes: open saved -> GUI, routed on the far right
hx, hy = c.anchor("H", "right"); tx, ty = c.anchor("T", "right")
c.edge([(hx, hy), (930, hy), (930, ty), (tx, ty)], "Yes: open it", 724, 288)
# H No: search again -> back into J
hbx, hby = c.anchor("H", "bottom"); jrx, jry = c.anchor("J", "right")
c.edge([(hbx, hby), (hbx, 392), (jrx, 392), (jrx, jry)], "No: search again", 560, 366)
# J forks into the two lanes over a shared bus
jbx, jby = c.anchor("J", "bottom")
c.edge([(jbx, jby), (jbx, 506), c.anchor("IN", "top")])
c.edge([(jbx, 506), (628, 506), c.anchor("AI", "top")])
# lanes -> GUI
inx, iny = c.anchor("IN", "bottom"); tlx, tly = c.anchor("T", "left")
c.edge([(inx, iny), (inx, tly), (tlx, tly)])
aix, aiy = c.anchor("AI", "bottom")
c.edge([(aix, aiy), (aix, 690), (c.anchor("T", "right")[0], 690)])

c.note(470, 726, "Every step writes its result to the database as it finishes; the GUI only reads the database.")

out = pathlib.Path(__file__).parent / "software_flowchart.svg"
out.write_text(c.svg(), encoding="utf-8")
print("wrote", out)
