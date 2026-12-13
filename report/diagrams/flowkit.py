# -*- coding: utf-8 -*-
"""Tiny house-style SVG flowchart builder (matches presentation/data_flow.svg)."""

STYLE = """
  text { font-family: "Segoe UI", Arial, sans-serif; dominant-baseline: central; text-anchor: middle; }
  .h  { font-size: 14px; font-weight: 600; }
  .s  { font-size: 12.5px; }
  .sm { font-size: 11px; }
  .lbl  { font-size: 11.5px; font-weight: 600; fill: #555; }
  .lane { font-size: 14.5px; font-weight: 700; }
  .note { font-size: 12px; fill: #7a7974; }
  .blue   rect, .blue   path.n { fill: #e8f1f8; stroke: #1f5f8b; stroke-width: 1; } .blue   .h { fill: #1f5f8b; } .blue   .s { fill: #214b66; }
  .green  rect, .green  path.n { fill: #e9f4ea; stroke: #2f6b3a; stroke-width: 1; } .green  .h { fill: #2f6b3a; } .green  .s { fill: #2f6b3a; }
  .brown  rect, .brown  path.n { fill: #faf0e4; stroke: #8a4b12; stroke-width: 1; } .brown  .h { fill: #8a4b12; } .brown  .s { fill: #7a4a1a; }
  .purple rect, .purple path.n { fill: #f3ebf8; stroke: #6a3d8a; stroke-width: 1; } .purple .h { fill: #6a3d8a; } .purple .s { fill: #5d3779; }
  .gray   rect, .gray   path.n { fill: #F1EFE8; stroke: #5F5E5A; stroke-width: 1; } .gray   .h { fill: #3b3a37; } .gray   .s { fill: #45443f; }
"""

MARKER = ('<defs><marker id="arrow" markerWidth="10" markerHeight="10" refX="7.5" refY="3" '
          'orient="auto" markerUnits="userSpaceOnUse">'
          '<path d="M0,0 L8,3 L0,6 Z" fill="#5f5e5a"/></marker></defs>')

LH = 17  # line height


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


class Chart:
    def __init__(self, w, h, scale=1.6):
        self.w, self.h, self.scale = w, h, scale
        self.parts = []
        self.boxes = {}  # name -> (cx, cy, w, h, kind)

    def _text(self, cx, cy, lines):
        # lines: list of (text, cls). Vertically centered block.
        n = len(lines)
        y0 = cy - (n - 1) * LH / 2
        out = []
        for i, (t, cls) in enumerate(lines):
            out.append('<text class="%s" x="%.1f" y="%.1f">%s</text>' % (cls, cx, y0 + i * LH, esc(t)))
        return "".join(out)

    def box(self, name, cx, cy, w, h, lines, cls, rx=8, kind="box"):
        self.parts.append('<g class="%s">' % cls)
        self.parts.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" rx="%.1f" ry="%.1f"/>'
                           % (cx - w / 2, cy - h / 2, w, h, rx, rx))
        self.parts.append(self._text(cx, cy, lines))
        self.parts.append("</g>")
        self.boxes[name] = (cx, cy, w, h, kind)

    def term(self, name, cx, cy, w, h, lines, cls):
        self.box(name, cx, cy, w, h, lines, cls, rx=h / 2, kind="box")

    def dec(self, name, cx, cy, w, h, lines, cls):
        self.parts.append('<g class="%s">' % cls)
        self.parts.append('<path class="n" d="M%.1f,%.1f L%.1f,%.1f L%.1f,%.1f L%.1f,%.1f Z"/>'
                           % (cx, cy - h / 2, cx + w / 2, cy, cx, cy + h / 2, cx - w / 2, cy))
        self.parts.append(self._text(cx, cy, lines))
        self.parts.append("</g>")
        self.boxes[name] = (cx, cy, w, h, "dec")

    def anchor(self, name, side):
        cx, cy, w, h, kind = self.boxes[name]
        if kind == "dec":
            return {"top": (cx, cy - h / 2), "bottom": (cx, cy + h / 2),
                    "left": (cx - w / 2, cy), "right": (cx + w / 2, cy)}[side]
        return {"top": (cx, cy - h / 2), "bottom": (cx, cy + h / 2),
                "left": (cx - w / 2, cy), "right": (cx + w / 2, cy)}[side]

    def lane(self, x, y, text, cls):
        self.parts.append('<text class="lane %s" x="%.1f" y="%.1f" text-anchor="start">'
                          '<tspan class="h">%s</tspan></text>' % (cls, x, y, esc(text)))

    def note(self, x, y, text, anchor="middle"):
        self.parts.append('<text class="note" x="%.1f" y="%.1f" text-anchor="%s">%s</text>'
                           % (x, y, anchor, esc(text)))

    def edge(self, pts, label=None, lx=None, ly=None, dashed=False, arrow=True):
        d = "M%.1f,%.1f " % pts[0] + " ".join("L%.1f,%.1f" % p for p in pts[1:])
        dash = ' stroke-dasharray="5 4"' if dashed else ""
        mk = ' marker-end="url(#arrow)"' if arrow else ""
        self.parts.append('<path d="%s" fill="none" stroke="#5f5e5a" stroke-width="1.2"%s%s/>' % (d, dash, mk))
        if label:
            self.parts.append('<text class="lbl" x="%.1f" y="%.1f">%s</text>' % (lx, ly, esc(label)))

    def connect(self, a, sa, b, sb, **kw):
        p0 = self.anchor(a, sa)
        p1 = self.anchor(b, sb)
        self.edge([p0, p1], **kw)

    def svg(self):
        body = "".join(self.parts)
        return ('<svg xmlns="http://www.w3.org/2000/svg" width="%.0f" height="%.0f" viewBox="0 0 %.0f %.0f">'
                '<style>%s</style>%s%s</svg>'
                % (self.w * self.scale, self.h * self.scale, self.w, self.h, STYLE, MARKER, body))
