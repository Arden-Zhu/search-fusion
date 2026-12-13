# -*- coding: utf-8 -*-
"""Render one SVG file to a crisp PNG via Playwright + headless Edge.
Run with the de-web-search env python.
Usage: python render_svg.py <svg_path> <png_path> [scale]"""
import sys, pathlib
from playwright.sync_api import sync_playwright

svg = pathlib.Path(sys.argv[1]).resolve()
out = sys.argv[2]
scale = float(sys.argv[3]) if len(sys.argv) > 3 else 2.0

with sync_playwright() as pw:
    b = pw.chromium.launch(channel="msedge", headless=True)
    pg = b.new_page(device_scale_factor=scale)
    pg.goto(svg.as_uri(), wait_until="networkidle")
    el = pg.query_selector("svg")
    box = el.bounding_box()
    pg.set_viewport_size({"width": int(box["width"]) + 4, "height": int(box["height"]) + 4})
    el.screenshot(path=out, omit_background=False)
    b.close()
print("rendered", out, "scale", scale)
