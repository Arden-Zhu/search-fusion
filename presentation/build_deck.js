// Build presentation/search_fusion.pptx from the images in presentation/images and the speaker notes in
// presentation/oral_script.md (each "## Slide N" block goes into the notes of slide N).
//
//   python presentation/make_images.py     (the app must be running; see that file)
//   node presentation/build_deck.js
//   powershell -File presentation/render.ps1 -Deck presentation/search_fusion.pptx -Out <folder>   (check only)
//
// pptxgenjs and jszip are not installed here: they are read from the eisele_sers_ml project, as its decks do.
// Set PPTX_NODE_MODULES to use another folder. The data flow is drawn with shapes, so it can be edited in
// PowerPoint; its layout and colors follow presentation/data_flow.svg and the ER diagram's four groups.
const path = require("path");
const fs = require("fs");
const NM = process.env.PPTX_NODE_MODULES || "C:/develop/eisele_sers_ml/presentation/machine-learning/node_modules";
const pptxgen = require(path.join(NM, "pptxgenjs"));
const JSZip = require(path.join(NM, "jszip"));

const DIR = __dirname;
const IMG = (name) => path.join(DIR, "images", name);
const OUT = process.env.OUT || path.join(DIR, "search_fusion.pptx");
const W = 13.333;
const FONT = "Segoe UI", BOLD = "Segoe UI Semibold", MONO = "Consolas";
const C = {
  ink: "2C2C2A", sub: "5F5E5A", mute: "888780", line: "D3D1C7", head: "1F3A5F", panel: "F7F6F2",
  // the four groups of the ER diagram: [strong, light]
  blue: ["1F5F8B", "E8F1F8"], green: ["2F6B3A", "E9F4EA"], brown: ["8A4B12", "FAF0E4"], purple: ["6A3D8A", "F3EBF8"],
  gray: ["5F5E5A", "F1EFE8"],
};
const TERM = 'Childhood cancer morbidity rate "ethnicity or race"';

// ---------------------------------------------------------------- speaker notes
const SCRIPT = fs.readFileSync(path.join(DIR, "oral_script.md"), "utf8").replace(/\r/g, "");
const NOTES = {};
for (const m of SCRIPT.matchAll(/^## Slide (\d+):?[ \t]*([^\n]*)\n([\s\S]*?)(?=^## |^---[ \t]*$|$(?![\s\S]))/gm)) {
  const text = m[3].trim().split(/\n\s*\n/).map((p) => p.replace(/\s*\n\s*/g, " ").trim()).join("\n\n");
  if (!(m[1] in NOTES)) NOTES[m[1]] = text;
}

// ---------------------------------------------------------------- helpers
const pres = new pptxgen();
pres.layout = "LAYOUT_WIDE"; // 13.33 x 7.5 in
pres.author = "Hao Zhu";
pres.title = "Search Fusion";
let page = 0;

function txt(s, body, o) {
  s.addText(body, Object.assign({ fontFace: FONT, fontSize: 14, color: C.ink, margin: 0, valign: "top", isTextBox: true }, o));
}
function rect(s, x, y, w, h, fill, line, o) {
  o = o || {};
  s.addShape(o.square ? pres.shapes.RECTANGLE : pres.shapes.ROUNDED_RECTANGLE, Object.assign({
    x, y, w, h, fill: { color: fill }, line: { color: line || fill, width: o.lineW || 1, dashType: o.dash || "solid" },
  }, o.square ? {} : { rectRadius: o.radius == null ? 0.08 : o.radius }));
}
// a straight line from (x1, y1) to (x2, y2), with an arrow at (x2, y2). A shape cannot have a negative size,
// so a line going up or left is drawn flipped.
function line(s, x1, y1, x2, y2, arrow, color) {
  s.addShape(pres.shapes.LINE, {
    x: Math.min(x1, x2), y: Math.min(y1, y2), w: Math.abs(x2 - x1), h: Math.abs(y2 - y1),
    flipH: x2 < x1, flipV: y2 < y1,
    line: Object.assign({ color: color || C.sub, width: 1.25 }, arrow ? { endArrowType: "triangle" } : {}),
  });
}
// the four colors of the logo as a short bar: the deck's one ornament
function stripes(s, x, y, w, h) {
  [C.blue[0], C.green[0], C.brown[0], C.purple[0]].forEach((c, i) => rect(s, x + i * w / 4, y, w / 4, h, c, c, { square: true }));
}
function newSlide(title, n) {
  const s = pres.addSlide();
  s.background = { color: "FFFFFF" };
  page += 1;
  if (title) {
    txt(s, title, { x: 0.5, y: 0.3, w: 11.2, h: 0.62, fontFace: BOLD, fontSize: 28, color: C.head, valign: "middle" });
    stripes(s, 0.5, 0.95, 1.2, 0.05);
    s.addImage({ path: IMG("logo.png"), x: 12.25, y: 0.33, w: 0.75, h: 0.5625 });
    txt(s, String(page), { x: 12.33, y: 7.08, w: 0.5, h: 0.25, fontSize: 9, color: C.mute, align: "right" });
  }
  if (NOTES[n]) s.addNotes(NOTES[n]);
  return s;
}
function pngSize(file) {
  const b = fs.readFileSync(file);
  return { w: b.readUInt32BE(16), h: b.readUInt32BE(20) };
}
// an image inside a box, as large as fits, centred
function fit(s, name, x, y, w, h, o) {
  const { w: pw, h: ph } = pngSize(IMG(name));
  const k = Math.min(w / pw, h / ph), iw = pw * k, ih = ph * k;
  const ix = x + (w - iw) / 2, iy = (o && o.top) ? y : y + (h - ih) / 2;
  if (o && o.frame) rect(s, ix - 0.04, iy - 0.04, iw + 0.08, ih + 0.08, "FFFFFF", C.line, { radius: 0.04 });
  s.addImage({ path: IMG(name), x: ix, y: iy, w: iw, h: ih });
}

// ================================================================ 1. Cover
(() => {
  const s = newSlide(null, 1);
  s.addImage({ path: IMG("logo.png"), x: 1.0, y: 2.25, w: 2.0, h: 1.5 });
  txt(s, "Search Fusion", { x: 3.35, y: 2.2, w: 9, h: 1.0, fontFace: BOLD, fontSize: 54, color: C.head, valign: "middle" });
  txt(s, "4 search engines and 4 LLMs, one search term", { x: 3.4, y: 3.2, w: 9, h: 0.5, fontSize: 20, color: C.sub, valign: "middle" });
  txt(s, "Hao Zhu", { x: 3.4, y: 4.35, w: 9, h: 0.45, fontFace: BOLD, fontSize: 20, color: C.ink, valign: "middle" });
  txt(s, "DSE I2400 Advanced Web Scraping, course project", { x: 3.4, y: 4.8, w: 9, h: 0.4, fontSize: 15, color: C.sub, valign: "middle" });
  stripes(s, 0, 7.3, W, 0.2);
})();

// ================================================================ 2. Data flow
// The layout of presentation/data_flow.svg, stretched to the slide: rows A to F, three stage columns.
(() => {
  const s = newSlide("Data flow", 2);
  const ROW = { A: 1.6, B: 2.42, C: 3.32, D: 4.14, E: 4.96, F: 5.78 }, RH = 0.6, FH = 0.8;
  const mid = (r, h) => ROW[r] + (h || RH) / 2;
  const STAGE = [["Extract", 1.9, 3.5], ["Transform", 5.7, 3.4], ["Load", 9.4, 3.45]];
  const COL = { E: [2.15, 3.0], T: [5.95, 2.9], L: [9.65, 2.95] };
  for (const [name, x, w] of STAGE) {
    rect(s, x, 1.15, w, 5.6, "FFFFFF", "B4B2A9", { dash: "dash", lineW: 0.75, radius: 0.06 });
    txt(s, name, { x, y: 1.2, w, h: 0.35, fontFace: BOLD, fontSize: 16, color: C.ink, align: "center", valign: "middle" });
  }
  // a box: [color, title, subtitle lines]; tables are gray
  function box(col, row, color, title, subs, h) {
    const [x, w] = COL[col], y = ROW[row], bh = h || RH;
    rect(s, x, y, w, bh, color[1], color[0], { lineW: 1 });
    const runs = [{ text: title, options: { fontFace: BOLD, fontSize: 15, color: color === C.gray ? "444441" : color[0], breakLine: subs.length > 0 } }];
    subs.forEach((t, i) => runs.push({ text: t, options: { fontSize: 12.5, color: color === C.gray ? C.sub : color[0], breakLine: i < subs.length - 1 } }));
    txt(s, runs, { x, y, w, h: bh, align: "center", valign: "middle", lineSpacingMultiple: 0.95 });
  }
  // search term, then both pipelines
  rect(s, 0.45, ROW.A, 1.2, ROW.C + RH - ROW.A, C.blue[1], C.blue[0]);
  txt(s, "Search\nterm", { x: 0.45, y: ROW.A, w: 1.2, h: ROW.C + RH - ROW.A, fontFace: BOLD, fontSize: 16, color: C.blue[0], align: "center", valign: "middle" });
  line(s, 1.65, mid("A"), 2.15, mid("A"), true);
  line(s, 1.65, mid("C"), 2.15, mid("C"), true);

  box("E", "A", C.green, "Internet search", ["4 search engines"]);
  box("E", "B", C.gray, "raw_result", ["50 raw results × 4 engines"]);
  rect(s, COL.T[0], ROW.B, COL.T[1], RH, C.green[1], C.green[0], { lineW: 1 });
  txt(s, [{ text: "Remove ads", options: { breakLine: true } }, { text: "and duplicates" }],
    { x: COL.T[0], y: ROW.B, w: COL.T[1], h: RH, fontFace: BOLD, fontSize: 15, color: C.green[0], align: "center", valign: "middle", lineSpacingMultiple: 0.95 });
  box("L", "B", C.gray, "clean_url", ["106 unique URLs"]);
  line(s, 3.65, ROW.A + RH, 3.65, ROW.B, true);
  line(s, 5.15, mid("B"), 5.95, mid("B"), true);
  line(s, 8.85, mid("B"), 9.65, mid("B"), true);

  box("E", "C", C.brown, "AI search", ["4 LLMs"]);
  box("E", "D", C.gray, "ai_answer", ["4 answers"]);
  box("T", "D", C.purple, "Summarize, compare", ["the 4 answers"]);
  box("L", "D", C.gray, "summary", ["overall and single"]);
  box("L", "E", C.gray, "claim", ["LLMs disagree on 1 of 10"]);
  box("T", "F", C.brown, "Check citations", ["compare with clean_url", "open each URL"], FH);
  box("L", "F", C.gray, "cited_url", ["2 of 16 in clean_url", "12 of 16 verified"], FH);
  line(s, 3.65, ROW.C + RH, 3.65, ROW.D, true);
  line(s, 5.15, mid("D"), 5.95, mid("D"), true);
  line(s, 5.55, mid("D"), 5.55, mid("F", FH), false);
  line(s, 5.55, mid("F", FH), 5.95, mid("F", FH), true);
  line(s, 8.85, mid("D"), 9.65, mid("D"), true);
  line(s, 9.25, mid("D"), 9.25, mid("E"), false);
  line(s, 9.25, mid("E"), 9.65, mid("E"), true);
  line(s, 8.85, mid("F", FH), 9.65, mid("F", FH), true);

  rect(s, 1.9, 6.9, 0.22, 0.16, C.gray[1], C.gray[0], { radius: 0.03 });
  txt(s, "Gray: a table in the database", { x: 2.2, y: 6.85, w: 4, h: 0.26, fontSize: 11, color: C.sub, valign: "middle" });
  txt(s, `Numbers from one search: ${TERM}`, { x: 5.6, y: 6.85, w: 7.25, h: 0.26, fontSize: 11, color: C.mute, align: "right", valign: "middle" });
})();

// ================================================================ 3. Tables
(() => {
  const s = newSlide("Tables", 3);
  fit(s, "er_diagram.png", 0.5, 1.2, 12.33, 5.8);
})();

// ================================================================ 4. Enhanced extraction
(() => {
  const s = newSlide("Enhanced extraction", 4);
  txt(s, "A search page shows a short address. The HTML has the full link.", { x: 0.5, y: 1.2, w: 12.3, h: 0.4, fontSize: 18, color: C.ink, valign: "middle" });
  rect(s, 0.5, 1.75, 12.33, 1.45, C.panel, C.line, { radius: 0.06 });
  txt(s, "On the Google page", { x: 0.75, y: 1.85, w: 6, h: 0.25, fontSize: 11, color: C.mute });
  txt(s, "https://ecancer.org › news › 20493-study-reveals-racial-...", { x: 0.75, y: 2.1, w: 11.9, h: 0.32, fontFace: MONO, fontSize: 14, color: C.ink, valign: "middle" });
  txt(s, "In the HTML", { x: 0.75, y: 2.5, w: 6, h: 0.25, fontSize: 11, color: C.mute });
  txt(s, "https://ecancer.org/en/news/20493-study-reveals-racial-and-ethnic-disparities-in-childhood-cancers-by-single-year-of-age",
    { x: 0.75, y: 2.75, w: 11.9, h: 0.32, fontFace: MONO, fontSize: 12, color: C.green[0], valign: "middle" });

  function card(x, title, steps, why) {
    const y = 3.45, w = 6.0, h = 3.0;
    rect(s, x, y, w, h, "FFFFFF", C.green[0], { lineW: 1.25, radius: 0.06 });
    rect(s, x, y, w, 0.55, C.green[1], C.green[0], { lineW: 1.25, radius: 0.06 });
    txt(s, title, { x: x + 0.25, y, w: w - 0.5, h: 0.55, fontFace: BOLD, fontSize: 17, color: C.green[0], valign: "middle" });
    txt(s, steps.map((t, i) => ({ text: t, options: { bullet: { type: "number" }, breakLine: i < steps.length - 1, paraSpaceAfter: 4 } })),
      { x: x + 0.25, y: y + 0.75, w: w - 0.5, h: 1.5, fontSize: 16, color: C.ink });
    txt(s, why, { x: x + 0.25, y: y + 2.3, w: w - 0.5, h: 0.62, fontSize: 12.5, italic: true, color: C.sub });
  }
  card(0.5, "Google and Yahoo: my own Chrome",
    ["Open the result page in Chrome, like webbrowser.open", "Select all and copy (Ctrl+A, Ctrl+C)", "Read the full links from the HTML on the clipboard"],
    "Why: an automated browser got a CAPTCHA from Google on the first visit, and HTTP 500 from Yahoo on page 2.");
  card(6.83, "Bing and DuckDuckGo: Playwright",
    ["Open the page in a browser window that Playwright controls", "Read the full links from the page's DOM"],
    "Why: no keyboard or clipboard, so I can use the computer while it runs.");
})();

// ================================================================ 5. Extra features
(() => {
  const s = newSlide("Extra features", 5);
  const cells = [
    [C.blue, "Similar past searches", "Saved terms with a similar meaning appear while I type. Click one to see its results, without a new search.", "gui_similar.png"],
    [C.green, "Combined ranking", "All URLs in one list, ranked by Reciprocal Rank Fusion. Each URL shows its rank in every engine.", "gui_ranking.png"],
    [C.purple, "Agreement and disagreement", "A claim is one fact from the answers. Each LLM gets a check or a cross for it. Click one to see the quote.", "gui_disagreement.png"],
    [C.brown, "Citation check", "Checks the URLs cited in the LLM answers: does each one open, and did the search engines find it too?", "gui_citations.png"],
  ];
  cells.forEach(([color, title, caption, image], i) => {
    const x = 0.5 + (i % 2) * 6.33, y = 1.2 + Math.floor(i / 2) * 2.92, w = 6.0, h = 2.75;
    rect(s, x, y, w, h, "FFFFFF", C.line, { radius: 0.06 });
    rect(s, x, y + 0.12, 0.07, 0.42, color[0], color[0], { square: true });
    txt(s, title, { x: x + 0.22, y: y + 0.1, w: w - 0.4, h: 0.45, fontFace: BOLD, fontSize: 17, color: color[0], valign: "middle" });
    txt(s, caption, { x: x + 0.22, y: y + 0.55, w: w - 0.4, h: 0.5, fontSize: 12, color: C.sub });
    fit(s, image, x + 0.22, y + 1.1, w - 0.44, h - 1.25, { frame: true });
  });
})();

// ================================================================ 6. Demo
(() => {
  const s = newSlide("Demo", 6);
  txt(s, [{ text: "Saved results of: ", options: { color: C.sub } }, { text: TERM, options: { fontFace: BOLD, color: C.ink } }],
    { x: 0.5, y: 1.2, w: 12.3, h: 0.4, fontSize: 16, valign: "middle" });
  const steps = [
    ["Home", "type a term; a similar past search appears; open it, with no new search"],
    ["Internet results", "106 URLs in one list, then only Google"],
    ["AI results", "the summary, the disagreement, the quote in the full answer"],
    ["Citation check", "the URLs that each LLM cited"],
  ];
  steps.forEach(([lead, body], i) => {
    const y = 1.95 + i * 0.95;
    rect(s, 0.5, y, 0.6, 0.6, C.head, C.head, { radius: 0.3 });
    txt(s, String(i + 1), { x: 0.5, y, w: 0.6, h: 0.6, fontFace: BOLD, fontSize: 18, color: "FFFFFF", align: "center", valign: "middle" });
    txt(s, [{ text: lead + ": ", options: { fontFace: BOLD, color: C.ink } }, { text: body, options: { color: C.sub } }],
      { x: 1.35, y, w: 11.4, h: 0.6, fontSize: 18, valign: "middle" });
  });
})();

// ================================================================ 7. Limitations
(() => {
  const s = newSlide("Limitations", 7);
  const items = [
    ["Google and Yahoo need my own Chrome on the screen", "For about 7 minutes I cannot use the computer, and the app cannot run on a server or search several terms at once."],
    ["The comparison is made by an LLM", "It can miss a disagreement or get one wrong. The app checks that each quote is in the answer, not that the judgement is right."],
    ["URL verification only checks that the page opens", "It does not mean the page supports the answer."],
    ["Page layouts change", "If a search engine changes its HTML, the extraction must be updated."],
  ];
  items.forEach(([lead, body], i) => {
    const y = 1.35 + i * 1.35;
    rect(s, 0.5, y, 12.33, 1.15, C.panel, C.line, { radius: 0.06 });
    txt(s, String(i + 1), { x: 0.7, y, w: 0.5, h: 1.15, fontFace: BOLD, fontSize: 26, color: C.head, valign: "middle" });
    txt(s, [{ text: lead, options: { fontFace: BOLD, fontSize: 18, color: C.ink, breakLine: true } },
      { text: body, options: { fontSize: 14, color: C.sub } }],
    { x: 1.35, y: y + 0.1, w: 11.2, h: 0.95, valign: "middle", paraSpaceAfter: 4 });
  });
})();

// ================================================================ 8. Backup (a divider: the slides after it are not presented)
(() => {
  const s = newSlide(null, 8);
  txt(s, "Backup", { x: 1.0, y: 2.6, w: 11, h: 1.1, fontFace: BOLD, fontSize: 54, color: C.head, valign: "middle" });
  stripes(s, 1.05, 3.8, 2.0, 0.08);
  txt(s, "Software architecture", { x: 1.05, y: 4.1, w: 11, h: 0.5, fontSize: 20, color: C.sub, valign: "middle" });
  txt(s, String(page), { x: 12.33, y: 7.08, w: 0.5, h: 0.25, fontSize: 9, color: C.mute, align: "right" });
})();

// ================================================================ 9. Software architecture
(() => {
  const s = newSlide("Software architecture", 9);
  function block(x, y, w, h, color, title, lines) {
    rect(s, x, y, w, h, color[1], color[0], { lineW: 1, radius: 0.06 });
    txt(s, [{ text: title, options: { fontFace: BOLD, fontSize: 16, color: color[0], breakLine: true } },
      ...lines.map((t, i) => ({ text: t, options: { fontSize: 12.5, color: C.ink, breakLine: i < lines.length - 1 } }))],
    { x: x + 0.2, y: y + 0.08, w: w - 0.4, h: h - 0.16, valign: "middle", paraSpaceAfter: 2 });
  }
  const LX = 0.8, LW = 6.0;
  block(LX, 1.25, LW, 0.95, C.blue, "Web page", ["Vue 3.5 and Bootstrap 5.3, no build step, opened in Edge"]);
  block(LX, 2.55, LW, 0.95, C.blue, "Web server", ["Flask JSON API; starts each search as its own process"]);
  block(LX, 3.85, LW, 1.3, C.green, "Data Ingestion Engine (Python 3.13)", ["Internet search, AI search, summary,", "citation check, similar searches"]);
  block(LX, 5.5, LW, 0.95, C.gray, "Database", ["SQL Server 2025 with pyodbc; VECTOR(384) for the embeddings"]);
  line(s, LX + LW / 2, 2.2, LX + LW / 2, 2.55, true);
  line(s, LX + LW / 2, 3.5, LX + LW / 2, 3.85, true);
  line(s, LX + LW / 2, 5.15, LX + LW / 2, 5.5, true);
  // the web server also reads the database
  line(s, 0.5, 3.03, LX, 3.03, false);
  line(s, 0.5, 3.03, 0.5, 5.98, false);
  line(s, 0.5, 5.98, LX, 5.98, true);

  const RX = 7.75, RW = 5.1;
  block(RX, 1.25, RW, 1.4, C.green, "Search engines", ["Google, Yahoo: my own Chrome, keyboard and clipboard", "Bing, DuckDuckGo: Playwright with Edge"]);
  block(RX, 2.95, RW, 1.9, C.brown, "LLMs", ["Claude: Claude API, Sonnet 5.5 with web search", "ChatGPT: OpenAI Responses API with web search", "Copilot: Azure OpenAI, gpt-5-mini", "Gemini: the web page, with Playwright"]);
  block(RX, 5.15, RW, 1.3, C.purple, "Other tools", ["Summary: Claude Sonnet 5.5", "Similar searches: fastembed, bge-small-en-v1.5", "Citation check: Python urllib"]);
  line(s, LX + LW, 4.1, 7.3, 4.1, false);
  line(s, 7.3, 4.1, 7.3, 1.95, false);
  line(s, 7.3, 1.95, RX, 1.95, true);
  line(s, LX + LW, 4.6, RX, 4.6, true);
  line(s, LX + LW, 4.95, 7.3, 4.95, false);
  line(s, 7.3, 4.95, 7.3, 5.8, false);
  line(s, 7.3, 5.8, RX, 5.8, true);
})();

// ---------------------------------------------------------------- write
// pptxgenjs writes a slide's notes as one run with raw newlines; split it into paragraphs.
async function fixNotesParagraphs(file) {
  const zip = await JSZip.loadAsync(fs.readFileSync(file));
  let n = 0;
  for (const name of Object.keys(zip.files).filter((f) => /^ppt\/notesSlides\/notesSlide\d+\.xml$/.test(f))) {
    const xml = await zip.file(name).async("string");
    const re = /<a:p><a:r><a:rPr lang="en-US" dirty="0"\/><a:t>([\s\S]*?)<\/a:t><\/a:r><a:endParaRPr lang="en-US" dirty="0"\/><\/a:p>/;
    const m = xml.match(re);
    if (!m || !/[\r\n]/.test(m[1])) continue;
    const paras = m[1].split(/\r?\n/).map((t) => t.trim() === "" ? '<a:p><a:endParaRPr lang="en-US" dirty="0"/></a:p>'
      : `<a:p><a:r><a:rPr lang="en-US" dirty="0"/><a:t>${t}</a:t></a:r></a:p>`).join("");
    zip.file(name, xml.replace(re, paras));
    n++;
  }
  if (n) fs.writeFileSync(file, await zip.generateAsync({ type: "nodebuffer", compression: "DEFLATE" }));
  return n;
}

(async () => {
  await pres.writeFile({ fileName: OUT });
  const n = await fixNotesParagraphs(OUT);
  console.log(`wrote ${OUT}: ${page} slides, notes on ${Object.keys(NOTES).filter((k) => NOTES[k]).length} slides, ${n} re-paragraphed`);
})();
