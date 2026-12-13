# Report diagrams (software flowcharts)

The report's software flowcharts are hand-authored SVG in the house style of
`presentation/data_flow.svg`, built by a tiny Python helper (`flowkit.py`) and
rendered to PNG with Playwright + headless Edge.

Files:

- `flowkit.py` - the SVG builder (boxes, decisions, arrows, house palette). Pure stdlib.
- `build_main.py` - Figure 2: main control flow -> `software_flowchart.svg`.
- `build_internet.py` - Figure 2b: Internet search (ETL) detail -> `software_flowchart_internet.svg`.
- `build_ai.py` - Figure 2c: AI search detail -> `software_flowchart_ai.svg`.
- `render_svg.py` - render one SVG to a crisp PNG.

Rebuild (from this folder). Building needs only base Python; rendering needs the
`de-web-search` env (Playwright):

```powershell
python build_main.py; python build_internet.py; python build_ai.py
python render_svg.py software_flowchart.svg          ..\images\software_flowchart.png          2
python render_svg.py software_flowchart_internet.svg ..\images\software_flowchart_internet.png 2
python render_svg.py software_flowchart_ai.svg       ..\images\software_flowchart_ai.png       2
```

The data-flow and software-architecture figures (`data_flow.png`,
`software_architecture.png`) are authored separately and are not built here.
