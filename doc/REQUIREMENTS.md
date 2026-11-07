# MY_CUSTOM_BOT: Project Requirements

| | |
|---|---|
| Course | DSE I2400, Project "Advanced Web Scraping" |
| Source spec | `doc/DSE I2400 PROJECT  OUTLINE.docx` (instructor's outline) |
| Document version | 0.3 (draft) |
| Date | 2026-10-03 |
| Status | Draft. Baseline decisions are proposed; items in [section 9](#9-open-questions-for-the-instructor) need instructor confirmation. |
| Target platform | Windows 11 x64 laptop, Python 3.13, PostgreSQL 18 |

All versions, prices, URLs and terms of service in this document were checked on 2026-10-03. Re-check versions when the environment is built and pin them in `requirements.txt`.

---

## 1. Purpose and scope

### 1.1 Purpose

Build a **Data Ingestion Engine** (an ETL pipeline written in Python) and a **web GUI** on top of it:

1. **Internet search:** take a search term, run it on several search engines (Google, Bing, Yahoo, DuckDuckGo), capture each results page as a screenshot, read the URLs with OCR (Extract), remove ads and duplicates (Transform), and store everything in a database named `MY_CUSTOM_BOT` (Load).
2. **AI search:** send the same term to Google Gemini, Microsoft Copilot, ChatGPT and Claude, store each answer, summarize the answers, and store the summary.
3. **GUI:** a search-engine-style web page with two modes (Internet search, AI search) that feeds the term to the engine and shows at least 50 URLs, or the AI summary with links to each assistant's full answer.

### 1.2 In scope

- Database schema, search-term validation, multi-engine capture, OCR, ad removal, URL de-duplication, loading, run automation, AI search, summarization, GUI.
- Optional: polite retrieval of the original source pages after de-duplication (spec discussion topics D-1, D-2).

### 1.3 Out of scope

- High-volume or unattended scraping of search engines, CAPTCHA solving, proxy or IP rotation, browser fingerprint spoofing, or any other technique that hides automated traffic.
- Automating the AI chat websites (chatgpt.com, gemini.google.com, claude.ai, copilot.microsoft.com, m365copilot.com). AI answers come from official APIs or from a person using the website and importing the result (FR-AI-3).
- Public hosting. The GUI runs locally on one laptop.

### 1.4 Requirement keywords

**MUST** = required for the project to be complete. **SHOULD** = expected unless there is a documented reason not to. **MAY** = optional.

---

## 2. Definitions

| Term | Meaning |
|---|---|
| SERP | Search engine results page. |
| Organic result | A normal (unpaid) search result. |
| Ad result | A paid result, labeled "Sponsored", "Sponsored results", "Ad" or similar. |
| Display URL / breadcrumb | The URL text a SERP shows under a title, e.g. `https://www.example.org > research > ...`. The real separator is the single right-pointing angle quote (U+203A); this document writes it as `>`. Breadcrumbs may be shortened or may show page names instead of path segments. OCR reads this text, not the underlying link. |
| Partial URL | A URL rebuilt from a breadcrumb that is not confirmed as the exact link target. Flagged `is_partial = true` (FR-EX-8). |
| Canonical URL | A URL after normalization (FR-TR-3). Two full URLs are duplicates when their canonical URLs match. |
| Meaningful word | A token of a search term that is not a Boolean operator, filler, discourse marker or stop word (FR-ST-2, FR-ST-6). |
| Page | One results page of an engine. For DuckDuckGo, which has no page parameter, page *n* means the results shown after the first batch plus *n*-1 "More results" clicks (*n* batches in total; FR-EX-2). Each DuckDuckGo batch counts as one page for the limits in FR-EX-10. |
| Position / rank | Position = order of a block on one screenshot, ads included. Rank = absolute organic position for one term and engine, counted from page 1 across all stored pages, ads excluded. A run that starts at page *k* continues numbering from the last organic rank on page *k*-1, whether that page was captured in this run or reused from the cache. |
| Run | One execution of the pipeline for one term in one mode. Stored in the `run` table. |
| Job | A run requested from the GUI, executed in the background. |
| AI search | Asking an AI assistant the search question and storing its answer and cited sources. |

---

## 3. System overview

### 3.1 Data flow

```mermaid
flowchart LR
    U[User] --> G[Web GUI<br/>Flask]
    G -->|term + mode| Q[Job queue<br/>1 worker thread]
    Q --> V[Validate term]
    V -->|Internet| E[Extract<br/>per engine: open SERP,<br/>full-page screenshot + HTML, OCR]
    E --> T[Transform<br/>parse results, remove ads,<br/>canonicalize, de-duplicate]
    T --> L[(MY_CUSTOM_BOT<br/>PostgreSQL)]
    V -->|AI| A[AI search APIs<br/>ChatGPT, Claude, Gemini]
    A --> L
    A --> S[Summarize]
    M[Manual import<br/>Copilot answer] --> L
    M --> S
    S --> L
    L --> G
    T -.optional.-> P[Fetch source pages<br/>robots-aware, polite]
    P -.-> L
```

ETL mapping: **Extract** = screenshot + OCR (spec 7a, 7b). **Transform** = ad removal + de-duplication (spec 9, 10). **Load** = database writes (spec 8, 11, 14, 17, 20).

### 3.2 Baseline technology decisions

| Area | Decision | Main alternative | Why |
|---|---|---|---|
| Language / env | Python 3.13 in a Miniconda environment | Python 3.13 from python.org + `venv` | Already installed on the team laptop. |
| Database | PostgreSQL 18 + `psycopg` 3 | MySQL 8.4 or 9.7 LTS + `mysqlclient` | Spec allows either. PostgreSQL gives `text`/`jsonb`, `INSERT ... ON CONFLICT`, full-text search, and one installer that includes pgAdmin. |
| Browser + capture | Playwright driving the preinstalled Microsoft Edge (`channel="msedge"`), full-page screenshots, created and closed inside the worker thread | `webbrowser.open` + Pillow `ImageGrab` (spec's literal method, kept as FR-EX-13); Selenium | Full-page screenshot in one call; no browser download; saves page HTML for the cross-check. |
| OCR | Tesseract 5.5.3 + `pytesseract` + Pillow/OpenCV preprocessing | Windows OCR (`winocr`), EasyOCR, RapidOCR | Engine used by the spec's reference tutorial; small install; returns word boxes needed for ad-block detection. |
| URL handling | `urllib.parse` + `w3lib` + `tldextract`, SHA-256 hash for uniqueness | `url-normalize`, `courlan` | One canonicalizer used everywhere. |
| AI search | Official APIs: `openai` and `anthropic` with their web search tools; `google-genai` without Google Search grounding; Copilot by manual capture and import | Manual capture for all four (OQ-6); Gemini grounding (OQ-13) | Chat websites forbid automation. Copilot has no API students can use. Gemini's terms restrict what may be done with grounded results (FR-AI-1). |
| Summarizer | One LLM API (default Claude `claude-opus-5-5`, configurable) | Copilot (manual, spec 19); `sumy` (local, free) | Good quality with attribution; local fallback costs nothing. |
| GUI | Flask 3.1 + Jinja2 + Bootstrap 5.3.8 + htmx 2.0.11 | FastAPI; Streamlit | Synchronous views fit the synchronous capture and OCR code; full control over the look (GUI-2). |
| Background jobs | `concurrent.futures.ThreadPoolExecutor(max_workers=1)` + `run` table | Huey (thread workers) | Celery and RQ do not support native Windows. One worker because capture and rate limits must be serialized. |

---

## 4. Functional requirements

Spec references use the outline's numbering: steps 1-20 (with 3a-3e and 7a-7b), GUI-1 to GUI-7, discussion topics D-1 to D-3 (see [Appendix A](#appendix-a-spec-numbering-and-cross-references)).

### 4.1 Database (FR-DB)

| ID | Pri | Requirement | Spec | Acceptance check |
|---|---|---|---|---|
| FR-DB-1 | MUST | Create the database `MY_CUSTOM_BOT` on PostgreSQL 18. PostgreSQL folds unquoted names to lower case, so the physical name is `my_custom_bot`; code and docs refer to it as MY_CUSTOM_BOT. | 1 | `psql -U postgres -l` (after the PATH step in [7.2](#72-software-to-install-not-pip)) lists `my_custom_bot`. |
| FR-DB-2 | MUST | Create all tables from one versioned script (`db/schema.sql`) that runs as the application role (FR-DB-4) on an empty database. Tables are listed in [section 5](#5-data-requirements). | 2 | Script runs without errors on a fresh database. |
| FR-DB-3 | MUST | Store the output of every pipeline stage: search terms, runs, screenshots and page HTML (file path + hash), OCR text, raw results, clean URLs, AI responses, summaries. | 2, 5, 8, 11, 17, 20 | After one fresh run of each mode, every stage has rows linked to the run. |
| FR-DB-4 | MUST | The application uses a login role `bot_app` that is not a superuser. Setup runs once as `postgres`: `CREATE ROLE bot_app LOGIN PASSWORD '...'` and `CREATE DATABASE my_custom_bot OWNER bot_app`. As database owner, `bot_app` can create tables in schema `public` (PostgreSQL 15+ no longer lets other roles do this). Host, port, database and user come from the config file; the password comes from `.env`. | 1, 8 | App connects as `bot_app`; no credentials in source code or git history. |
| FR-DB-5 | MUST | Loads are idempotent. Tables with a natural key (section 5) are loaded with `ON CONFLICT`; `term_submission`, `run`, `summary` and `event_log` are append-only by design. To get the id of an existing URL, use `INSERT ... ON CONFLICT (url_hash) DO UPDATE SET url_hash = EXCLUDED.url_hash RETURNING id` (`DO NOTHING ... RETURNING` returns no row on conflict). | 10, 14 | Re-running the same page load leaves the row counts of `serp_page`, `serp_result`, `url` and `url_sighting` unchanged. |

### 4.2 Search terms (FR-ST)

| ID | Pri | Requirement | Spec | Acceptance check |
|---|---|---|---|---|
| FR-ST-1 | MUST | A term is valid only if it has at least `MIN_MEANINGFUL_WORDS` meaningful words. Default **5** (satisfies both readings of "at least 4-5 words"); configurable. | 3 | Terms with 4 or fewer meaningful words are rejected with a reason. |
| FR-ST-2 | MUST | Words that do not count: Boolean operators `AND`, `OR`, `NOT` (upper case, outside quotes); fillers and discourse markers from a curated list committed to the repo (`config/non_meaningful_words.txt`, seeded from the two Wikipedia pages in [7.9](#79-references-cited-by-the-spec)); English stop words from the NLTK `stopwords` corpus. | 4 | List file exists; unit tests cover each category. |
| FR-ST-3 | MUST | Words inside double quotes count individually, except non-meaningful words (so `"ethnicity or race"` counts 2). The quotes are kept and the whole normalized term is URL-encoded with `urllib.parse.quote_plus` before it is put in a search URL. | 3, 4 | The URL for seed term (a), entered with the spec's curly quotes, contains `%22ethnicity+or+race%22`. |
| FR-ST-4 | MUST | Store each distinct term once in `search_term` (unique on normalized text, upsert) with its meaningful tokens, count and validity. Record every submission (GUI, CLI or seed) in `term_submission` with the raw text and time. | 5 | Submitting the same term twice gives 1 `search_term` row and 2 `term_submission` rows. |
| FR-ST-5 | MUST | Seed the five terms from the spec. All five pass at the default minimum. Meaningful words: (a) 6, (b) 5, (c) 5, (d) 6, (e) 9. | 3 | Seed script loads 5 valid terms; a unit test asserts the expected token list of each. |
| FR-ST-6 | MUST | Normalization and tokenization, applied before validation and URL building: map typographic double quotes (U+201C, U+201D, U+201E, U+2033) to `"` and U+2018/U+2019 to `'`; collapse runs of whitespace; trim. Split on whitespace; strip surrounding punctuation (quotes mark phrases); lower-case only for list lookups; a hyphenated compound is one word; numbers count; a repeated word counts once. | 3, 4 | Unit tests cover each rule, including the spec's curly-quote and double-space text of term (e). |

Seed terms (spec step 3; the outline uses curly quotes, normalized here):

- (a) `Childhood cancer morbidity rate "ethnicity or race"`
- (b) `Childhood cancer early diagnosis methods`
- (c) `Childhood cancer immunotherapy success rate`
- (d) `Childhood cancer treatment best hospitals USA`
- (e) `Childhood cancer treatment best hospitals Europe Asia "Latin countries"`

### 4.3 Internet search: Extract (FR-EX)

| ID | Pri | Requirement | Spec | Acceptance check |
|---|---|---|---|---|
| FR-EX-1 | MUST | The search script takes the term as an input parameter, as a function argument and on the CLI: `--term <text>`, `--seed <a-e>` or `--term-file <path>`, plus `--engine`, `--force` (FR-EX-12) and `--more` (FR-UI-5). Windows PowerShell 5.1 strips embedded double quotes from native-program arguments, so acceptance checks use `--seed`. Engines come from a config table; minimum Google, Bing, Yahoo, DuckDuckGo. | 6, 12 | `python -m bot.search --seed a --engine bing` works for each engine. |
| FR-EX-2 | MUST | URL templates and paging: Google `https://www.google.com/search?q=<t>&start=<0,10,20..>&hl=en&gl=us`; Bing `https://www.bing.com/search?q=<t>&first=<1,11,21..>&cc=us`; Yahoo `https://search.yahoo.com/search?p=<t>` with the next-page `b=` offset read from the page's own "Next" link in the saved HTML (results per page are not fixed at 10); DuckDuckGo `https://duckduckgo.com/?q=<t>&kl=us-en`, where page *n* = the state after clicking "More results" *n*-1 times in the same tab, captured as one full-page screenshot after the last batch and stored as one `serp_page` whose `page_no` is the number of batches loaded. | 6, 12 | Ranks per term and engine run 1..N across pages with no gaps or repeats, including after a "Capture more" run. |
| FR-EX-3 | MUST | Open each results page in a real, visible browser: Playwright with `channel="msedge"`, `headless=False`. JavaScript must run (Google has required it to show results since 2025-01-17). Playwright is not thread-safe: the job function creates `sync_playwright()`, launches the browser, captures, and closes everything (in a `finally` block) inside the worker thread. No Playwright object is created at import time or in a request handler. | 6, 7a | Screenshots show rendered results; the GUI can run two jobs one after the other without errors. |
| FR-EX-4 | MUST | For each page save a full-page PNG and the page HTML (`page.content()`) as `output/screenshots/<run_id>/<engine>_p<n>.png` and `.html`, and record both paths and SHA-256 hashes, engine, page number and time. | 7a, D-3 | Files exist and hashes match the database. |
| FR-EX-5 | MUST | Capture `PAGES_PER_ENGINE` pages per engine per term (default **5**, about 50 organic results per engine before de-duplication) so the merged list reaches 50 unique URLs (FR-UI-5). Hard ceiling `MAX_PAGES_PER_ENGINE` (default 6). Confirm the defaults with an attended trial live run of the seed terms (subject to FR-EX-10; its pages become the first cached runs) before freezing the config. | 13, GUI-5 | Each seed term yields >= 50 unique clean URLs, or a shortfall that is shown and logged because an engine was blocked (FR-EX-11). |
| FR-EX-6 | MUST | Standard capture conditions so OCR and ad rules stay stable: viewport width 1366 px, device scale factor 1, light color scheme, locale `en-US`, browser zoom 100%, a signed-out browser profile used only by the bot. Record the settings actually used on each `serp_page`. | 7a | Recorded settings match config; PNG width equals viewport width x scale factor. |
| FR-EX-7 | MUST | Run OCR on each screenshot with Tesseract via `pytesseract.image_to_data`. Preprocess: crop to the results column, upscale 2-4x, grayscale, threshold, add a white border. Tesseract rejects images over 32,767 px on either side, so use scale = min(configured factor, 32767 / cropped height) and, if that would fall below 2x, OCR in horizontal tiles of at most 8,000 px with about 100 px overlap; after mapping boxes back, drop a word from the lower tile when it has the same text as an upper-tile word and their boxes overlap (IoU >= 0.5). Store OCR text and word boxes (mapped back to screenshot coordinates), with the Tesseract version, path and config (including any `--tessdata-dir`). | 7b | OCR rows exist for every screenshot; a tall fixture page OCRs without "Image too large". |
| FR-EX-8 | MUST | Parse OCR output into result blocks (position, title, display URL, snippet). Rebuild a URL from the breadcrumb by splitting on U+203A and its common OCR misreads (`>`, U+00BB, `)`), also handling a dropped separator and `,` read for `.`. Set `is_partial = true` for every URL rebuilt from a breadcrumb, unless the display text is a literal URL with `/` separators that does not end in an ellipsis (`...` or U+2026) and is not cut off at the column edge, or the cross-check (FR-EX-9) confirms it. Assign each organic block its rank. | 7b, D-3 | Parser meets the accuracy targets in NFR-10 on the fixture set. |
| FR-EX-9 | SHOULD | Cross-check OCR results against link targets in the saved HTML (no extra requests). Bing `bing.com/ck/a?...&u=`: take `u`, strip the leading `a1`, pad with `=` to a multiple of 4, decode with `base64.urlsafe_b64decode`. Yahoo `r.search.yahoo.com/...`: percent-decode the path segment after `RU=` up to `/RK=`. DuckDuckGo: use the organic link as is; if it is a `duckduckgo.com/l/?uddg=` link, percent-decode `uddg` once. Google: use the `<cite>` display text only; do **not** follow `/goto?url=` links (Google's robots.txt disallows `/goto?` and the tokens cannot be decoded offline). Match blocks to links by organic order plus display-text similarity; store `dom_url` and `dom_match`. | 7b | Per-engine counts of matched / mismatched / no-link results, computed from `serp_result.dom_match`, are logged per run; unit test per engine with a link taken from a saved fixture page. |
| FR-EX-10 | MUST | Rate limits: wait a random 10-20 seconds before each page load or "More results" click on the same engine; no more than `MAX_PAGES_PER_ENGINE` pages (DuckDuckGo: batches, counting every batch loaded) per engine per term within `CACHE_HOURS`; one job at a time across all processes (FR-AU-5). | D-1 | Logs show the delays and page counts. |
| FR-EX-11 | MUST | Detect blocking from page content and from the status of any response: Google `/sorry/` URL, "unusual traffic" text or a reCAPTCHA frame; DuckDuckGo challenge text ("bots use DuckDuckGo too") or its anomaly/challenge form; HTTP 202, 403 or 429 on the document or the results request; consent walls. On detection, stop that engine for the run, set `serp_page.blocked`, `http_status` and `block_reason`, log a `blocked` event, and continue with other engines. Never try to solve or bypass a challenge. | D-1 | Saved browser-rendered challenge fixtures, each with its expected HTTP status in the fixture JSON, trigger the stop rule in a test. |
| FR-EX-12 | MUST | Cache: within `CACHE_HOURS` (default 24) reuse stored pages for the same (term, engine, page) instead of capturing again; a DuckDuckGo `serp_page` with `page_no` *k* satisfies lookups for any page <= *k*; pages with `blocked = true` are never reused. A run that reuses pages lists the reused `serp_page` ids in `run.settings` and writes `url_sighting` rows with its own `run_id` and the reused `serp_result_id`. The GUI checkbox "Force fresh capture" and the CLI flag `--force` bypass the cache but stay within FR-EX-10: a forced run captures pages 1..min(`PAGES_PER_ENGINE`, remaining budget); if the remaining budget is below `PAGES_PER_ENGINE`, Force is refused with a message saying when the budget frees up. | D-1 | A second identical run captures nothing new and shows the same results. |
| FR-EX-13 | SHOULD | Literal spec mode: open one seed term with `webbrowser.open(url, new=2)`, set per-monitor DPI awareness before any window is created, capture the screen with Pillow `ImageGrab` (scrolling with several captures if needed), and run the captures through FR-EX-7 and FR-EX-8. Each capture is stored as a `serp_page` with `capture_method = 'imagegrab'` and its own `shot_no` (file `<engine>_p<n>_s<k>.png`; no HTML). Used to demonstrate the spec's original method. | 6, 7a | Demo run for one seed term produces screenshots and OCR rows. |

### 4.4 Transform (FR-TR)

| ID | Pri | Requirement | Spec | Acceptance check |
|---|---|---|---|---|
| FR-TR-1 | MUST | Mark each result as ad or organic using per-engine rules kept in a config file. Google: every result inside a "Sponsored results" group (from the header to "Hide sponsored results" or the next organic block, at top or bottom of the page) and "Sponsored products" units. Bing: "Sponsored" or "Ad". Yahoo: "Ad" or "Sponsored". DuckDuckGo: "Ad", "Sponsored", "Report Ad". Also mark any URL on an ad-click host: `google.<tld>/aclk`, `googleadservices.com`, `*.doubleclick.net`, `bing.com/aclk`, `duckduckgo.com/y.js`. | 9 | Ad-filter unit tests pass on labeled fixture screenshots from each engine. |
| FR-TR-2 | MUST | Keep ad rows in `serp_result` with `is_ad = true` (for audit). The clean URL list excludes them. | 9 | Clean list has no ad URLs; raw table still has them. |
| FR-TR-3 | MUST | One `canonicalize(url)` function used everywhere: lower-case scheme and host, use `https`, drop leading `www.`, drop the fragment (including `#:~:text=`), drop tracking parameters (`utm_*`, `gclid`, `gbraid`, `wbraid`, `msclkid`, `fbclid`), sort remaining query parameters, remove a trailing slash except for the root path. | 10 | Unit tests cover each rule. |
| FR-TR-4 | MUST | De-duplicate within a run and across engines for the same term, as one pass after all engines of the run are parsed, full URLs first. Full URLs: key = SHA-256 of the canonical URL. Partial URLs: key = SHA-256 of canonical prefix + normalized title. A partial sighting is attached to a full URL when host, path prefix and normalized title all match; otherwise it gets its own `url` row with `is_partial = true`. When a full URL is added later (e.g. in another run), sightings of matching partial rows are moved to it and the partial row gets `merged_into_url_id`. Record every sighting in `url_sighting` with its `serp_result_id`. | 10, 14 | A URL found on 3 engines appears once in `url` and 3 times in `url_sighting`; two pages with the same shortened breadcrumb stay separate; a truncated and a full sighting of one page merge in either load order. |
| FR-TR-5 | MUST | Reject garbled OCR hosts: the host must have a valid public suffix (`tldextract`, using its offline snapshot or a pre-warmed cache). Rejected strings stay in `serp_result` with a reason. | 9, 10 | Test with garbled hosts rejects them. |

### 4.5 Load (FR-LD)

| ID | Pri | Requirement | Spec | Acceptance check |
|---|---|---|---|---|
| FR-LD-1 | MUST | Load the raw parsed results (before ad removal and de-duplication) into `serp_result`. | 8 | Rows exist per screenshot. |
| FR-LD-2 | MUST | Load the ad-free, de-duplicated URLs into `url` and `url_sighting`. Store a per-run transform summary in `run.settings`: counts of raw results, ads, rejected hosts, partial and full URLs, new `url` rows and sightings. | 11 | The summary counts equal SQL counts on `serp_result`, `url` and `url_sighting` for the run. |
| FR-LD-3 | MUST | Results from the added engines go into the same tables with their engine recorded, merging with the Google results already stored. | 14 | One query returns merged results for a term across all engines. |
| FR-LD-4 | MUST | Each page is loaded in one transaction. Parameterized SQL only. | 8, 11 | A failure mid-page leaves no partial rows. |

### 4.6 Automation (FR-AU)

| ID | Pri | Requirement | Spec | Acceptance check |
|---|---|---|---|---|
| FR-AU-1 | MUST | One entry point, `run_pipeline(term, mode, engines=None, force=False, more=False)`, called by the CLI (`python -m bot.run --seed a --mode internet`) and the GUI. In Internet mode it loops over the configured engines and runs Extract, Transform and Load for each. `more=True` captures only pages above those already stored, up to `MAX_PAGES_PER_ENGINE`, and skips DuckDuckGo unless the remaining FR-EX-10 budget covers reloading all its stored batches plus one. The pages requested are recorded in `run.settings`. | 13, 15 | One command runs all engines for a term. |
| FR-AU-2 | MUST | Record each run in `run`: status `queued`, `running`, `awaiting_import`, `done`, `partial` or `failed`; start and end time; engines; settings JSON. Transitions: an AI run whose API phase ends while a provider configured as `manual` has no answer goes to `awaiting_import`; the import that supplies the last missing answer sets `done`, or `partial` if an API provider failed; the GUI can close a pending run as `partial`. Log to `event_log` and to a per-process rotating file (`logs/etl-gui.log`, `logs/etl-cli.log`). | 2, 15 | GUI and DB show the status of every run; no run stays `awaiting_import` after its last import. |
| FR-AU-3 | MUST | A failure on one engine or one AI provider does not stop the others; the run ends `partial` with the errors recorded. | 15 | Test with one engine forced to fail. |
| FR-AU-4 | MUST | All non-secret settings live in one config file: engines, URL templates, pages, delays, cache hours, ad rules, DB host/port/name/user, `providers` (`openai`, `claude`, `gemini`, `copilot`, each `api` or `manual`; default per OQ-6: Copilot `manual`, others `api`), model IDs, prompt template, web searches per AI request (Claude `max_uses`, OpenAI `max_tool_calls`; default 5), `max_continuations` (default 5), `tesseract_cmd` (default `C:\Program Files\Tesseract-OCR\tesseract.exe`), output folders. Secrets (API keys, DB password) live only in `.env`. | 15 | Changing an engine, provider method or path needs no code change. |
| FR-AU-5 | MUST | One job at a time across processes: whichever process runs a job (GUI worker or CLI) holds a PostgreSQL advisory lock (`pg_try_advisory_lock` with a fixed key) for the whole job and records its PID in `run.settings`; the CLI exits with a message if the lock is held. Recovery: at GUI startup, once the lock is acquired, mark any run still `queued` or `running` as `failed` with error `interrupted`. Run the GUI with the Flask reloader off (`use_reloader=False`) or under Waitress during real captures, because a reload kills the in-memory job queue. | 15, GUI-4 | Starting a CLI run while a GUI job runs is refused; killing the app mid-run and restarting it leaves no run stuck in `running`. |

### 4.7 AI search (FR-AI)

| ID | Pri | Requirement | Spec | Acceptance check |
|---|---|---|---|---|
| FR-AI-1 | MUST | Send the validated term, using a fixed prompt template from config, to each provider configured as `api` (FR-AU-4) through its official SDK. ChatGPT and Claude: web search tools on, with the per-request search cap from config, so answers come with real cited URLs. If an AI run for the same term finished within `CACHE_HOURS`, the GUI shows it instead of starting a new one unless Force is set. Gemini: send through `google-genai` **without** Google Search grounding: the Gemini API terms allow grounded results to be shown only with Google's Search Suggestions and forbid analyzing, modifying or mixing them with other content, which conflicts with FR-SU-1 and FR-AI-6. Gemini answers are stored with `citation_status = 'ungrounded'`. Grounding is enabled only if the instructor approves (OQ-13). | 16 | Every `api` provider has an answer; ChatGPT and Claude answers have at least one citation, or a recorded reason; Gemini answers are marked ungrounded. |
| FR-AI-2 | MUST | Default model IDs (configurable): OpenAI `gpt-6.1-sol`, Claude `claude-opus-5-5`, Gemini `gemini-3.8-flash`. Model IDs are never hard-coded. | 16 | IDs come from config. |
| FR-AI-3 | MUST | Manual capture and import, used for every provider configured as `manual` (Copilot always: students have no Copilot API; others if OQ-6 says so). A person runs the same prompt in the assistant's website (Copilot: CUNY Microsoft 365 Copilot Chat, signed in with CUNY Login) and saves the answer as pasted text (`.txt`/`.md`), Copilot Pages export (`.docx`/`.pdf`), or one or more screenshots (`.png`). Import with `python -m bot.import_ai --provider <copilot\|gemini\|openai\|claude> --kind <answer\|summary> (--run <run_id> \| --seed <a-e>) <file> [<file> ...]` (`--seed` attaches to the latest AI run for that seed term) or with the GUI upload form, which has the same choices. Several screenshots are OCR'd in the given order (FR-EX-7 with a `chat` profile, no SERP parsing) and their text joined. Originals are kept as `output/ai_outputs/<run_id>/original/<provider>_<n>.<ext>` (summaries: `summary_<provider>_<n>.<ext>`). | 16, 19 | An imported Copilot answer appears next to the API answers for the same run. |
| FR-AI-4 | MUST | Store per response: provider, model ID, capture method (api/manual), prompt, answer text, raw response JSON, citations (`ai_citation`), citation status, token usage, web search request count, cost estimate, latency, and a Markdown export `output/ai_outputs/<run_id>/<provider>.md`. For Claude, while `stop_reason` is `pause_turn`, re-send the user message and the paused assistant content to continue (at most `max_continuations` times), and collect the content blocks of every response in the turn: answer text = all their text blocks in order; citations = the union of their citations; tokens and `usage.server_tool_use.web_search_requests` are summed; `raw` stores the list of responses. For OpenAI, citations come from the `url_citation` annotations (and `web_search_call.action.sources` if requested). | 17 | Rows and files exist for all four assistants after the import. |
| FR-AI-5 | MUST | Never automate the AI chat websites (OpenAI, Anthropic, Google and Microsoft terms all forbid it; see [7.8](#78-policies-and-terms-that-constrain-the-design)). | 16 | Code review: no browser automation against those sites. |
| FR-AI-6 | MAY | Canonicalize cited URLs from ChatGPT and Claude and add them to `url` / `url_sighting` with source `ai:<provider>` and the `ai_citation_id`. Gemini grounded results are excluded. | 16, 17 | Cited URLs are searchable with SERP URLs. |

### 4.8 Summarization (FR-SU)

| ID | Pri | Requirement | Spec | Acceptance check |
|---|---|---|---|---|
| FR-SU-1 | MUST | Summarize all stored AI answers for a run into one summary that says which assistant said what and lists the sources. Summarize when the API answers are stored (the run then waits in `awaiting_import` if a manual provider is configured) and again after each manual import; each summary is a new row. Default engine: Claude API (`claude-opus-5-5`), configurable. | 18 | After the Copilot import, the latest summary lists all four answers as sources. |
| FR-SU-2 | SHOULD | Support the spec's suggested engine (Copilot): a person summarizes the four answers in CUNY Copilot Chat and imports the result with `bot.import_ai --kind summary` (FR-AI-3). The import creates a `summary` row with `engine = 'copilot'`, its original file path, and `summary_source` rows for every answer of the run that exists at import time. | 19 | Copilot summary can be imported and stored without changing the Copilot answer row. |
| FR-SU-3 | SHOULD | Provide a free local fallback that needs no API key: `sumy` (extractive). `transformers` with `facebook/bart-large-cnn` MAY be offered; it accepts at most 1,024 tokens, so inputs must be split into chunks. | 18 | Fallback runs offline. |
| FR-SU-4 | MUST | Store each summary with engine, model ID, run, the IDs of the source answers (`summary_source`), and time. | 20 | Row links back to its source answers. |

### 4.9 GUI (FR-UI)

| ID | Pri | Requirement | Spec | Acceptance check |
|---|---|---|---|---|
| FR-UI-1 | MUST | Local web app (Flask) at `http://127.0.0.1:5000`. Home page in the style of a search engine: project name/logo, one large search box, a submit button, a two-way toggle **Internet search / AI search**, and a "Force fresh capture" checkbox (FR-EX-12). | GUI-1, GUI-3 | Manual check. |
| FR-UI-2 | MUST | Polished, consistent look built with the front-end libraries in [7.4](#74-front-end-libraries): clear typography, result cards, engine badges, responsive layout down to phone width. | GUI-2 | Reviewed against a screenshot of a common search engine. |
| FR-UI-3 | MUST | The GUI validates the term with the same validator (FR-ST) and shows the reason when a term is rejected. | GUI-4 | A short term shows an error message. |
| FR-UI-4 | MUST | Submitting creates a job and returns at once; the page shows progress per engine or provider by polling (htmx `hx-trigger="every 2s"`; the server returns HTTP 286 to stop polling) until the job ends. | GUI-4 | GUI stays responsive while a job runs. |
| FR-UI-5 | MUST | Internet mode shows **at least 50** unique, ad-free URLs for the term, aggregated across engines and across the term's Internet runs that started within `CACHE_HOURS` of the newest completed one (history links from FR-UI-8 use the run being viewed instead): title, display URL, snippet, engines that returned it, best rank. Partial URLs are marked. Links open in a new tab. If fewer than 50 exist, the page says how many were found and why, and offers "Capture more", which starts `run_pipeline(..., more=True)` (FR-AU-1). | GUI-5 | Each seed term shows >= 50 URLs, or a shown and logged shortfall because an engine was blocked (FR-EX-11). One SQL query returns these columns for a term. |
| FR-UI-6 | MUST | AI mode shows the summary first, then one card per assistant with a link to its full stored answer (rendered page `/ai/<id>`) and to the saved file (`.md`, or the imported original for manual captures). Citations are clickable links: for Claude, built from `ai_citation` (its text has no inline links); for OpenAI, the inline links in the answer, with `url_citation` annotations as fallback. Below the summary, every `ai_citation` of its source answers (through `summary_source`) is listed as a clickable link. A run in `awaiting_import` shows "Copilot answer pending" with the upload form; polling (FR-UI-4) stops when a run reaches `awaiting_import`, `done`, `partial` or `failed`. | GUI-6 | Every `ai_citation` row of an answer appears as a link on its page and under the summary. |
| FR-UI-7 | MUST | Treat AI answers as untrusted: render Markdown with raw HTML disabled (`markdown-it-py` preset `js-default`); never insert raw model output as HTML. | GUI-6 | An answer containing `<script>` renders as text. |
| FR-UI-8 | SHOULD | History page listing past searches with links to their results. | GUI-4 | Manual check. |
| FR-UI-9 | MAY | Desktop window wrapper with `pywebview` if the instructor wants a desktop app rather than a browser page (OQ-10). | GUI-1 | Same pages render in the window. |

### 4.10 Source-page retrieval (FR-SP, optional)

The discussion topics (D-1, D-2) suggest scraping the original source pages after ads and duplicates are removed. If this is built (OQ-11):

| ID | Pri | Requirement | Spec | Acceptance check |
|---|---|---|---|---|
| FR-SP-1 | MUST | Fetch only clean, organic, full (not partial) URLs from `url`; never fetch search-engine pages this way. | D-1, D-2 | No `source_page` row points at a search-engine host or a partial URL. |
| FR-SP-2 | MUST | Check robots.txt with `protego` (RFC 9309 rules). Fetch robots.txt with the project's own User-Agent, cache it at most 24 h, treat 5xx or unreachable as "disallow all". | D-1 | Test: a robots.txt that returns 503 leads to no fetch. |
| FR-SP-3 | MUST | Honest User-Agent with a contact, e.g. `MY_CUSTOM_BOT/1.0 (CUNY DSE I2400 student project; mailto:<cuny email>)`. At least 10 s between requests to one host (or the site's Crawl-delay if larger), at most 5 pages per domain per term, 30 s timeout, at most 2 redirects. Stop on 401, 403, 429 or 5xx (honor `Retry-After`). | D-1 | Logs show >= 10 s between requests to one host. |
| FR-SP-4 | MUST | No-fetch denylist for sites whose terms forbid automated access: at least `mayoclinic.org` and `usnews.com`. Match on the registrable domain (host equals the entry or ends with `.` + entry), so `health.usnews.com` and `www.mayoclinic.org` are covered. For these sites store only the SERP title, URL and snippet. | D-1 | Unit test: `https://health.usnews.com/best-hospitals` and `https://www.mayoclinic.org/diseases-conditions` are denied; `notusnews.com` is not. |
| FR-SP-5 | MUST | Extract main text and metadata with `trafilatura`. Store full text only for sites on a reuse allowlist (start with `cancer.gov`, whose text is public domain; others only if the instructor approves, OQ-14). For all other sites store title, URL, snippet and fetch metadata. The GUI shows only snippets and links, with site and fetch date for attribution. | D-2 | `source_page.text` is null for every domain not on the allowlist. |

---

## 5. Data requirements

Logical tables in `MY_CUSTOM_BOT`. All timestamps are `timestamptz`; long text is `text`; raw payloads are `jsonb`. Each table's unique key supports FR-DB-5.

| Table | Purpose | Key columns | Unique key |
|---|---|---|---|
| `search_term` | Distinct terms and validation (FR-ST) | `id`, `normalized_text`, `meaningful_tokens`, `meaningful_word_count`, `is_valid`, `reject_reason`, `created_at` | `normalized_text` |
| `term_submission` | Every submission of a term (FR-ST-4) | `id`, `term_id`, `raw_text`, `source` (gui/cli/seed), `submitted_at` | `id` |
| `run` | One pipeline run / GUI job (FR-AU) | `id`, `term_id`, `mode` (internet/ai), `status`, `engines`, `settings` jsonb (pages requested, `forced`, `more`, reused `serp_page` ids, runner PID, transform summary from FR-LD-2), `started_at`, `ended_at`, `error` | `id` |
| `serp_page` | One captured results page or screen grab (FR-EX-4, FR-EX-13) | `id`, `run_id`, `engine`, `page_no`, `shot_no` (default 1), `capture_method` (playwright/imagegrab), `request_url`, `screenshot_path`, `screenshot_sha256`, `html_path` and `html_sha256` (null for imagegrab), `capture_settings` jsonb, `captured_at`, `http_status`, `blocked`, `block_reason` | (`run_id`, `engine`, `page_no`, `shot_no`) |
| `ocr_result` | OCR output (FR-EX-7, FR-AI-3) | `id`, `serp_page_id` (nullable), `ai_response_id` (nullable; exactly one of the two is set), `profile` (serp/chat), `engine_version`, `config`, `text`, `words` jsonb | `UNIQUE NULLS NOT DISTINCT` (`serp_page_id`, `ai_response_id`, `config`) |
| `serp_result` | Raw parsed results, ads included (FR-LD-1) | `id`, `serp_page_id`, `position`, `rank` (null for ads), `title`, `display_url`, `rebuilt_url`, `is_partial`, `snippet`, `is_ad`, `dom_url`, `dom_match`, `reject_reason` | (`serp_page_id`, `position`) |
| `url` | Unique URLs (FR-LD-2, FR-TR-4) | `id`, `canonical_url`, `url_hash` char(64), `is_partial`, `normalized_title` (from the first sighting, every row), `merged_into_url_id` (nullable), `domain`, `first_seen_at` | `url_hash` |
| `url_sighting` | Every time a URL was found (FR-TR-4) | `url_id`, `run_id`, `source` (engine or `ai:<provider>`), `serp_result_id` (nullable), `ai_citation_id` (nullable), `page_no`, `rank` | `UNIQUE NULLS NOT DISTINCT` (`url_id`, `run_id`, `source`, `serp_result_id`, `ai_citation_id`) |
| `ai_response` | One assistant answer (FR-AI-4) | `id`, `run_id`, `provider`, `model_id`, `capture_method` (api/manual), `prompt`, `answer_text`, `raw` jsonb, `citation_status` (cited/ungrounded/none), `input_tokens`, `output_tokens`, `web_search_requests`, `cost_usd`, `latency_ms`, `file_path` (Markdown export), `original_file_paths` jsonb list (manual imports) | (`run_id`, `provider`) |
| `ai_citation` | URLs cited by an answer | `id`, `ai_response_id`, `url`, `title`, `position` | (`ai_response_id`, `position`) |
| `summary` | Summaries (FR-SU-4) | `id`, `run_id`, `engine`, `model_id` (null for manual imports), `summary_text`, `original_file_path` (manual imports), `created_at` | `id` |
| `summary_source` | Which answers fed a summary | `summary_id`, `ai_response_id` | (`summary_id`, `ai_response_id`) |
| `event_log` | Warnings, blocks, errors (FR-AU-2) | `id`, `run_id`, `level`, `stage`, `engine`, `message`, `created_at` | `id` |
| `source_page` | Optional source pages (FR-SP) | `url_id`, `fetched_at`, `http_status`, `robots_allowed`, `title`, `text` (allowlisted sites only), `metadata` jsonb | (`url_id`, `fetched_at`) |

Files on disk:

- `output/screenshots/<run_id>/` (PNG + HTML per page) and `output/ai_outputs/<run_id>/` (Markdown exports; imported originals under `original/`). `output/` is git-ignored; the database stores paths and SHA-256 hashes, not image blobs.
- `logs/etl-gui.log`, `logs/etl-cli.log`: one rotating log per process (FR-AU-2); `logs/` is git-ignored.
- `tests/fixtures/<engine>/`: a small committed set of saved SERP screenshots and HTML with labeled JSON ground truth, including browser-rendered challenge pages (FR-EX-11) and a tall page (FR-EX-7). Used by unit tests and the NFR-10 dry run, so tests run from a clean clone.

Do not put a unique index directly on long URL text (PostgreSQL B-tree entries are limited to about 2.7 KB); use `url_hash`.

---

## 6. Non-functional requirements

| ID | Category | Requirement |
|---|---|---|
| NFR-1 | Platform | Runs on one Windows 11 x64 laptop: Python 3.13.x (conda env), PostgreSQL 18.x, Microsoft Edge. |
| NFR-2 | Compliance | Search-engine capture is **attended and low volume**: started by a person, at the rates in FR-EX-10, from a browser profile used only by the bot. Google, Bing and Yahoo disallow `/search` in robots.txt and their terms restrict automated access, so the instructor must approve the approach before any multi-engine run (OQ-1). |
| NFR-3 | Compliance | No evasion: no CAPTCHA solving, proxy or VPN rotation, fake User-Agents, stealth plugins, or `cloudscraper`. CUNY Policy 4.01 also forbids masking identity and causing undue load. |
| NFR-4 | Secrets | API keys and DB passwords only in `.env` (git-ignored). Commit `.env.example` with names only. Never write keys to logs or the database. |
| NFR-5 | Reproducibility | `environment.yml` (python=3.13) plus a pinned `requirements.txt`. A setup checklist and a self-check (`python -m bot.selfcheck`) that connects to the DB as `bot_app`, calls `pytesseract.get_tesseract_version()` with the configured `tesseract_cmd`, launches Edge through Playwright, and checks NLTK data and API keys. |
| NFR-6 | Configurability | Engines, pages, delays, ad rules, model IDs, prompt template and paths are configuration, not code (FR-AU-4). |
| NFR-7 | Observability | Every run and every failure is recorded with stage, engine/provider and message (FR-AU-2). |
| NFR-8 | Performance | On the team laptop: an Internet run for one term (4 engines x 5 pages, including up to about 400 s of FR-EX-10 waits) finishes in under 15 minutes; the API part of an AI run finishes in under 3 minutes (manual imports excluded). GUI pages respond in under 1 s while a job runs. |
| NFR-9 | Security | GUI binds to `127.0.0.1` only. Parameterized SQL only. Untrusted text is escaped or sanitized (FR-UI-7). |
| NFR-10 | Quality | `pytest` unit tests for the term validator, ad filter, canonicalizer, breadcrumb parser and link unwrapping. Fixture set (`tests/fixtures/`): at least 2 saved pages per engine and at least 100 labeled organic results in total. Each labeled result has `display_text` (from the saved HTML `<cite>` text, corrected by hand) and `target_url` (decoded with the FR-EX-9 rules for Bing, Yahoo and DuckDuckGo; entered by hand or left empty for Google). Targets: correct host for >= 90% of organic results; OCR `rebuilt_url` equal to the canonical `target_url` for >= 80% of results that have a `target_url` and are not marked partial. An end-to-end dry run uses the fixtures and makes no live queries. |
| NFR-11 | Concurrency | One job at a time (capture uses the one desktop and the rate limits are per engine). |
| NFR-12 | Privacy | Store only public search data and AI answers; no personal data. Do not publish ChatGPT/Claude/Gemini share links; if used during grading, delete them afterwards. |

---

## 7. External resources

**Need** column: **Req** = required, **Rec** = recommended, **Opt** = optional, **Alt** = alternative to a listed choice, **If** = needed only under the stated condition.

### 7.1 Accounts, API keys and licenses

| Resource | Used for | Need | Cost | Where to get it |
|---|---|---|---|---|
| CUNY Login with Microsoft 365 Copilot Chat | Copilot answers and summaries (manual, FR-AI-3, FR-SU-2) | Req | Included for CUNY users | Sign in at https://m365copilot.com (redirects to https://m365.cloud.microsoft/chat). CUNY guide: https://commons.hostos.cuny.edu/edtech/ai/cuny-copilot-basics/ |
| Claude Console account + API key | Claude AI search, default summarizer | Req | Pay as you go; small starter credits for new accounts. Web search $10 per 1,000 searches plus tokens. | https://platform.claude.com/settings/keys (guide: https://platform.claude.com/docs/en/get-api-key) |
| OpenAI API account + key + prepaid credits | ChatGPT AI search | If OQ-6 = APIs (proposed) | Pay as you go, no free tier. A ChatGPT Plus/Edu subscription does **not** include API use. | https://platform.openai.com/api-keys |
| Google account + Gemini API key | Gemini AI search, optional summarizer | If OQ-6 = APIs (proposed) | Free tier is enough for ungrounded answers (FR-AI-1); free-tier content may be reviewed by Google. Grounding (only if OQ-13 approves) needs a Cloud Billing account: 5,000 grounded requests/month free on the paid tier, then $14 per 1,000. Users must be 18+. | https://aistudio.google.com/apikey (guide: https://ai.google.dev/gemini-api/docs/api-key) |
| SerpApi account + key | Compliant SERP data for Google/Bing/Yahoo/DuckDuckGo, ads returned separately | If instructor accepts API data (OQ-1) | Free 250 searches/month; paid from $25/month | https://serpapi.com/pricing |
| Brave Search API key | Independent search index, second compliant source | Opt | $5 per 1,000 requests with $5 free credit each month; credit card required | https://brave.com/search/api/ |
| GitHub account | Remote repository for the team | Opt | Free | https://github.com |

Estimated API spend: a full AI run is 5 terms x 2 paid providers (ChatGPT, Claude) with web search, plus 5 or 10 summaries (before and after the Copilot import), a few thousand tokens each. Expect a few US dollars per full run; set spending limits in each console.

### 7.2 Software to install (not pip)

| Software | Version (2026-10-03) | Used for | Need | Link | Notes |
|---|---|---|---|---|---|
| Miniconda | current | Python 3.13 environment | Req | https://www.anaconda.com/docs/getting-started/miniconda/install/windows-gui-install | Run `conda tos accept` for the defaults channel. Anaconda is free for use in association with accredited universities; if in doubt use Miniforge. |
| Miniforge | 26.7.2-0 | conda-forge-only alternative to Miniconda | Alt | https://conda-forge.org/download/ | No Anaconda ToS. Base has Python 3.14; create a 3.13 env. |
| Python | 3.13.x (3.13.16 latest; 3.13 is now security-fix only) | Runtime | Req | via conda, or https://www.python.org/downloads/release/python-31316/ | `conda create -n dse python=3.13` |
| Git for Windows | 2.56.0 | Version control | Req | https://git-scm.com/install/windows | `winget install --id Git.Git -e --source winget` |
| Visual Studio Code + Python extension | current | Editor, debugger | Rec | https://code.visualstudio.com/download, https://marketplace.visualstudio.com/items?itemName=ms-python.python | |
| PostgreSQL (EDB installer) | 18.6 | Database server | Req | https://www.postgresql.org/download/windows/ | Includes pgAdmin 4. Port 5432; supported to 2030-11-14. If using winget, run `winget install -e --id PostgreSQL.PostgreSQL.18 --interactive` so the installer asks for the `postgres` password (a silent winget install sets it to `postgres`). The installer does **not** add the client tools to PATH: add `C:\Program Files\PostgreSQL\18\bin` to the user PATH, open a new terminal, check `psql --version` and `pg_dump --version`. psql connects as the Windows user name unless `-U` is given, so use `-U postgres` or `-U bot_app`. If Windows 11 Smart App Control is On, it may block the unsigned EDB binaries (edb-installers issues #708, #713); use the Docker option below. |
| pgAdmin 4 | 9.18 | Database GUI | Rec | https://www.pgadmin.org/download/pgadmin-4-windows/ | Bundled with the EDB installer. |
| MySQL Community Server (MSI + MySQL Configurator) | 8.4.11 LTS or 9.7.2 LTS | Database (if MySQL chosen) | Alt | https://dev.mysql.com/downloads/mysql/ | Do not use MySQL Installer (it installs end-of-life 8.0). Needs the VC++ Redistributable. |
| MySQL Workbench | 26.7.0 | MySQL GUI | If MySQL | https://dev.mysql.com/downloads/workbench/ | |
| Tesseract OCR (UB Mannheim build) | 5.5.3 (installer `tesseract-ocr-w64-setup-5.5.3.20260724.exe`) | OCR engine | Req | https://github.com/UB-Mannheim/tesseract/wiki | The installer downloads English data during setup (needs internet) and does **not** add itself to PATH. Set `tesseract_cmd` in the config file (FR-AU-4). Check with `& "C:\Program Files\Tesseract-OCR\tesseract.exe" --list-langs` (should list `eng`, `osd`). |
| Microsoft Edge | preinstalled (Stable 154) | Browser for capture (Playwright `channel="msedge"`) | Req | https://learn.microsoft.com/en-us/deployedge/microsoft-edge-relnote-stable-channel | Part of Windows 11. |
| Microsoft Visual C++ Redistributable x64 | 14.40 or later (latest v14) | Runtime for MySQL, PyTorch (`torch` 2.13+), ONNX Runtime | If MySQL or any torch/onnx option; Rec otherwise | https://aka.ms/vc14/vc_redist.x64.exe | Check: `(Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\VisualStudio\14.0\VC\Runtimes\x64').Version` |
| Playwright Chromium | bundled with playwright 1.63 | Pinned browser instead of Edge | Opt | https://playwright.dev/python/docs/browsers | `python -m playwright install chromium --no-shell` (about 207 MB) |
| Google Chrome | Stable 154 | Second browser | Opt | https://www.google.com/chrome/ | |
| Docker Desktop | 4.93.0 | Run PostgreSQL in a container instead of a native install | Opt | https://docs.docker.com/desktop/setup/install/windows-install/ | Needs WSL 2 and virtualization; image `postgres:18`. |
| DBeaver Community | 26.2.1 | Universal DB GUI | Opt | https://dbeaver.io/download/ | |
| Microsoft Edge WebView2 Runtime | built into Windows 11 | Needed by `pywebview` (FR-UI-9) | If desktop wrapper | https://learn.microsoft.com/en-us/microsoft-edge/webview2/concepts/distribution | |

### 7.3 Python packages

Install into the conda env with `python -m pip install -r requirements.txt`. Versions are current as of 2026-10-03 and support Python 3.13 on Windows.

**Required**

| Package (pip name) | Version | Used for | Spec |
|---|---|---|---|
| `psycopg[binary]` | 3.3.6 | PostgreSQL driver (no compiler needed) | 1, 2, 8, 11, 14, 17, 20 |
| `python-dotenv` | 1.2.4 | Load `.env` secrets | all |
| `playwright` | 1.63.0 | Open SERPs in Edge, full-page screenshots, page HTML | 6, 7a, 12, 15 |
| `pillow` | 12.3.0 | Image handling, preprocessing, `ImageGrab` (FR-EX-13) | 7a, 7b |
| `pytesseract` | 0.3.13 | Python wrapper for Tesseract | 7b |
| `opencv-python` | 5.0.0.93 | OCR preprocessing (install only one OpenCV variant) | 7b |
| `beautifulsoup4` + `lxml` | 4.15.0 + 6.1.3 | Read link targets and `<cite>` text from saved HTML (FR-EX-2, FR-EX-9) | 7b, 9 |
| `tldextract` | 5.3.2 | Validate hosts, extract domains | 9, 10 |
| `w3lib` | 2.5.0 | URL canonicalization, tracking-parameter removal | 10, 14 |
| `nltk` | 3.10.3 (avoid 3.10.1) | Stop-word list for term validation | 3, 4 |
| `openai` | 3.24.0 | OpenAI Responses API with `web_search` tool | 16, 18 |
| `anthropic` | 1.11.0 | Claude API with web search tool | 16, 18 |
| `google-genai` | 2.28.0 | Gemini API (the old `google-generativeai` is deprecated) | 16, 18 |
| `python-docx` | 1.2.0 | Text from imported Copilot `.docx` exports (FR-AI-3) | 16, 19 |
| `pypdf` | 6.19.0 | Text and links from imported Copilot `.pdf` exports (FR-AI-3) | 16, 19 |
| `flask` | 3.1.3 (includes Jinja2 3.1.6) | Web GUI | GUI-1 to GUI-6 |
| `markdown-it-py` | 4.2.0 | Safe Markdown rendering of AI answers | GUI-6 |
| `pytest` | 9.1.1 | Unit and dry-run tests | NFR-10 |

**Recommended / optional**

| Package | Version | Used for | Need |
|---|---|---|---|
| `sumy` | 0.13.0 | Free local extractive summarizer (needs NLTK `punkt_tab`) | Rec (FR-SU-3) |
| `waitress` | 3.0.2 | Windows-compatible WSGI server for real captures and the demo (FR-AU-5) | Rec |
| `requests` | 2.34.2 | HTTP for SerpApi/Brave and source pages | If FR-SP or API search |
| `protego` | 0.7.0 | RFC 9309 robots.txt parsing (the stdlib parser before Python 3.13.14 misses wildcard rules) | If FR-SP |
| `trafilatura` | 2.3.0 | Main-text extraction from source pages | If FR-SP |
| `mss` | 10.2.0 | Faster alternative to `ImageGrab` for FR-EX-13 | Opt |
| `pyautogui` | 0.9.54 | Scrolling in FR-EX-13 (old release; smoke-test on 3.13) | Opt |
| `transformers` + `torch` | 5.18.0 + 2.14.1 (CPU) | Abstractive local summarizer `facebook/bart-large-cnn` (needs VC++ 14.40+) | Opt |
| `SQLAlchemy`, `pandas` | 2.1.3, 3.0.6 | ORM / bulk load and inspection | Opt |
| `pywebview` | 6.2.1 | Desktop window around the Flask GUI (FR-UI-9) | Opt |
| `ruff` | 0.16.10 | Lint and format | Opt |

**Do not use**

| Package | Reason |
|---|---|
| `bleach` | Unmaintained since 2026-06-05, no further security fixes. |
| `google-generativeai` | Deprecated since 2025-11-30; replaced by `google-genai`. |
| `mysql-python` / `MySQLdb` from SourceForge (used in the w3schools tutorial) | Python 2 only. Use `mysqlclient` 2.3.0 if MySQL is chosen. |
| `celery`, `rq` | Do not support native Windows (RQ needs `fork()`). |
| `rapidocr-onnxruntime` | Requires Python < 3.13; use `rapidocr` if RapidOCR is wanted. |
| `cloudscraper` / `newspaper4k[cloudflare]` | Built to get past bot protection; conflicts with site terms and CUNY policy. |

### 7.4 Front-end libraries

Loaded in the page templates from jsDelivr with exact versions (never unversioned URLs). The live demo needs internet anyway for the engines and APIs; the files MAY also be copied to `static/vendor/`.

| Library | Version | URL | Used for |
|---|---|---|---|
| Bootstrap CSS + JS bundle | 5.3.8 | https://cdn.jsdelivr.net/npm/bootstrap@5.3.8/dist/css/bootstrap.min.css, https://cdn.jsdelivr.net/npm/bootstrap@5.3.8/dist/js/bootstrap.bundle.min.js | Layout, search box, toggle, result cards (FR-UI-1, FR-UI-2) |
| Bootstrap Icons | 1.13.1 | https://cdn.jsdelivr.net/npm/bootstrap-icons@1.13.1/font/bootstrap-icons.min.css | Icons (FR-UI-2) |
| htmx | 2.0.11 | https://cdn.jsdelivr.net/npm/htmx.org@2.0.11/dist/htmx.min.js | Job-status polling (FR-UI-4). Do not use 4.x, which has breaking changes. |

### 7.5 Data files and model downloads

| Item | Size | Used for | Need | How |
|---|---|---|---|---|
| Tesseract `eng.traineddata` (tessdata_fast) | 4.1 MB | OCR language model | Req | Downloaded by the Tesseract installer |
| Tesseract `tessdata_best` English model | 15.4 MB | More accurate OCR on small text | Opt | Download https://github.com/tesseract-ocr/tessdata_best/raw/main/eng.traineddata into `models/tessdata_best/` and pass `--tessdata-dir` in the Tesseract config (recorded per FR-EX-7). Do not overwrite the installed file. |
| NLTK `stopwords` corpus | small | Term validation | Req | `python -m nltk.downloader stopwords` |
| NLTK `punkt_tab` | 4.3 MB | Sentence splitting for `sumy` | If sumy | `python -m nltk.downloader punkt_tab` |
| Public Suffix List (tldextract cache) | small | Host validation | Req | Pre-warm during setup, or use `TLDExtract(suffix_list_urls=())` for the bundled snapshot |
| `facebook/bart-large-cnn` weights | 1.63 GB | Local abstractive summarizer | Opt | Downloaded on first use by `transformers`; https://huggingface.co/facebook/bart-large-cnn |

### 7.6 External services the system calls at run time

| Service | Endpoint | Access method | Notes |
|---|---|---|---|
| Google Search | `https://www.google.com/search` | Attended browser capture | robots.txt disallows `/search` and `/goto?`; 10 results per page (`num=100` no longer works) |
| Bing | `https://www.bing.com/search` | Attended browser capture | robots.txt disallows `/search` |
| Yahoo Search | `https://search.yahoo.com/search` | Attended browser capture | robots.txt disallows `/search`; Yahoo terms prohibit automated collection without permission |
| DuckDuckGo | `https://duckduckgo.com/?q=` | Attended browser capture | Main robots.txt disallows `/html` and `/lite`. A bot challenge was observed as HTTP 202 on `html.duckduckgo.com`; in the browser it may appear only in the page content (FR-EX-11). |
| OpenAI API | via `openai` | API key | Responses API, `web_search` tool |
| Claude API | via `anthropic` | API key | Web search server tool |
| Gemini API | via `google-genai` | API key | Ungrounded by default (FR-AI-1) |
| SerpApi / Brave Search API | `https://serpapi.com/search`, `https://api.search.brave.com/res/v1/web/search` | API key | Only if approved (OQ-1) |
| Source websites | the clean URLs | `requests` + `trafilatura` | Only if FR-SP is built |

Not available to this project (do not plan on them): Google Custom Search JSON API (closed to new customers, ends 2027-01-01: https://developers.google.com/custom-search/v1/overview); Bing Search API (retired 2025-08-11: https://learn.microsoft.com/en-us/lifecycle/announcements/bing-search-api-retirement); a DuckDuckGo web-results API (none exists; the Instant Answer API returns no result lists); a consumer Copilot API (none exists); the Microsoft 365 Copilot Chat API (needs a paid Microsoft 365 Copilot add-on license and tenant admin consent: https://learn.microsoft.com/en-us/microsoft-365/copilot/extensibility/api/ai-services/chat/overview); Azure OpenAI on Azure for Students (model deployment not supported on that offer).

### 7.7 Technical documentation

| Topic | Link |
|---|---|
| Python `webbrowser` (spec sample script) | https://docs.python.org/3.13/library/webbrowser.html |
| Python `urllib.parse` (encoding, URL parsing) | https://docs.python.org/3.13/library/urllib.parse.html |
| Python `concurrent.futures` (job worker) | https://docs.python.org/3.13/library/concurrent.futures.html |
| Python `logging` | https://docs.python.org/3.13/library/logging.html |
| conda environments | https://docs.conda.io/projects/conda/en/latest/user-guide/tasks/manage-environments.html |
| pip requirements files | https://pip.pypa.io/en/stable/reference/requirements-file-format/ |
| PostgreSQL `INSERT ... ON CONFLICT` | https://www.postgresql.org/docs/current/sql-insert.html |
| PostgreSQL `jsonb` | https://www.postgresql.org/docs/current/datatype-json.html |
| psycopg 3 install | https://www.psycopg.org/psycopg3/docs/basic/install.html |
| Playwright for Python (library, threading) | https://playwright.dev/python/docs/library |
| Playwright browsers and Edge channel | https://playwright.dev/python/docs/browsers |
| Windows DPI awareness (FR-EX-13) | https://learn.microsoft.com/en-us/windows/win32/hidpi/setting-the-default-dpi-awareness-for-a-process |
| Pillow `ImageGrab` | https://pillow.readthedocs.io/en/stable/reference/ImageGrab.html |
| Tesseract install (official pointer to UB Mannheim) | https://tesseract-ocr.github.io/tessdoc/Installation.html |
| Tesseract: improving OCR quality | https://tesseract-ocr.github.io/tessdoc/ImproveQuality.html |
| pytesseract | https://pypi.org/project/pytesseract/ |
| RFC 3986 section 6 (URL normalization) | https://www.rfc-editor.org/rfc/rfc3986#section-6 |
| RFC 9309 (robots.txt) | https://www.rfc-editor.org/rfc/rfc9309.html |
| w3lib URL functions | https://w3lib.readthedocs.io/en/latest/w3lib.html |
| Google "Sponsored results" ad label | https://blog.google/products/ads-commerce/google-search-sponsored-results-label/ |
| Bing "Sponsored" ad label | https://www.seroundtable.com/bing-new-sponsored-label-for-search-ads-38353.html |
| Yahoo ads in search results | https://help.yahoo.com/kb/SLN2244.html |
| DuckDuckGo ads | https://duckduckgo.com/duckduckgo-help-pages/company/how-duckduckgo-makes-money |
| UTM tracking parameters | https://support.google.com/analytics/answer/10917952 |
| OpenAI: quickstart / models / pricing / web search | https://developers.openai.com/api/docs/quickstart, https://developers.openai.com/api/docs/models, https://developers.openai.com/api/docs/pricing, https://developers.openai.com/api/docs/guides/tools-web-search |
| Claude: models / pricing / web search tool / deprecations | https://platform.claude.com/docs/en/about-claude/models/overview, https://platform.claude.com/docs/en/about-claude/pricing, https://platform.claude.com/docs/en/agents-and-tools/tool-use/web-search-tool, https://platform.claude.com/docs/en/about-claude/model-deprecations |
| Gemini: models / pricing / Google Search grounding | https://ai.google.dev/gemini-api/docs/models, https://ai.google.dev/gemini-api/docs/pricing, https://ai.google.dev/gemini-api/docs/google-search |
| Microsoft Copilot Chat overview | https://learn.microsoft.com/en-us/copilot/overview |
| Copilot Pages export to Word / PDF | https://support.microsoft.com/en-us/microsoft-365-copilot/convert-your-microsoft-365-copilot-page-to-a-word-document |
| Flask | https://flask.palletsprojects.com/en/stable/ |
| Bootstrap 5.3 and Bootstrap Icons | https://getbootstrap.com/docs/5.3/getting-started/introduction/, https://icons.getbootstrap.com/ |
| htmx | https://htmx.org/docs/ |
| markdown-it-py security | https://markdown-it-py.readthedocs.io/en/latest/security.html |
| trafilatura | https://trafilatura.readthedocs.io/en/latest/ |
| pytest | https://docs.pytest.org/en/stable/getting-started.html |

### 7.8 Policies and terms that constrain the design

| Policy | Link | Effect on requirements |
|---|---|---|
| Google Terms of Service (effective 2026-07-30) | https://policies.google.com/terms | No automated access against robots.txt instructions. Drives NFR-2, FR-AI-5. |
| google.com robots.txt | https://www.google.com/robots.txt | Disallows `/search` and `/goto?`. Drives FR-EX-9, FR-EX-10. |
| Google spam policies (machine-generated traffic) | https://developers.google.com/search/docs/essentials/spam-policies | Automated queries without permission violate policy. |
| Microsoft Services Agreement (effective 2026-09-30) | https://www.microsoft.com/en-us/servicesagreement | No impermissible scraping (Bing); no scraping of Microsoft AI services. |
| Yahoo Terms of Service | https://legal.yahoo.com/us/en/yahoo/terms/otos/index.html | No automated data collection without permission. |
| DuckDuckGo Terms and Acceptable Use Policy | https://duckduckgo.com/terms, https://duckduckgo.com/acceptable-use | No interfering with the service; no framing, inline linking or similar display of any portion of the service within another service. The GUI is local and not public; it shows extracted URLs with OCR'd titles and snippets, not DuckDuckGo pages (see OQ-1). |
| OpenAI Terms of Use (effective 2026-01-01) | https://openai.com/policies/terms-of-use/ | No programmatic extraction of ChatGPT output; use the API (FR-AI-5). |
| Anthropic Consumer Terms | https://www.anthropic.com/legal/consumer-terms | No bot or script access to claude.ai except via API key (FR-AI-5). |
| Microsoft Copilot Terms of Use, consumer (effective 2026-08-18) | https://www.microsoft.com/en-us/microsoft-copilot/for-individuals/termsofuse | No bots or scrapers on consumer Copilot. Do not apply to work or school (Entra) sign-ins. Drives FR-AI-5 and section 1.3. |
| Microsoft Product Terms, Universal License Terms for Online Services (governs CUNY Microsoft 365 Copilot Chat) | https://www.microsoft.com/licensing/terms/product/ForOnlineServices/all | No web scraping, harvesting or other data extraction from Microsoft generative AI services. With CUNY Policy 4.01, this is why FR-AI-3 is a manual, human-run step. |
| Gemini API Additional Terms | https://ai.google.dev/gemini-api/terms | Users must be 18+; free-tier content may be reviewed by humans. Grounded results must be shown with their Search Suggestions and may not be analyzed, modified or mixed with other content; storage is limited. Drives FR-AI-1, OQ-13. |
| Microsoft 365 Copilot APIs Terms (preview) | https://learn.microsoft.com/en-us/legal/m365-copilot-apis/terms-of-use | Even with a license, apps must be human-directed. |
| CUNY Policy 4.01, Acceptable Use of Digital Assets and Resources (amended 2024-02-13) | https://policy.cuny.edu/general-policy/article-iv/ | Follow external systems' rules and licenses (III.4); no false identity or masking identity (III.5); no use that could reasonably cause undue stress or harm or interfere with other users, e.g. scripted repetitive actions (III.7); respect copyright and fair use (III.9). Applies to any device on the CUNY network. |
| Source-site terms (if FR-SP is built) | Mayo Clinic https://www.mayoclinic.org/about-this-site/terms-conditions-use-policy ; U.S. News https://www.usnews.com/info/features/terms ; WHO https://www.who.int/about/policies/terms-of-use ; St. Jude https://www.stjude.org/legal.html ; Boston Children's https://www.childrenshospital.org/legal/terms-use ; NCI https://www.cancer.gov/policies/copyright-reuse | Mayo Clinic and U.S. News forbid automated access (denylist, FR-SP-4); Mayo also forbids deep-linking. St. Jude and Boston Children's allow only personal copies; other reuse needs written permission. WHO allows extracts for research or private study with acknowledgment; substantial portions need permission. NCI text is public domain (credit NCI, link the original). Drives FR-SP-5 and OQ-14. |

### 7.9 References cited by the spec

| Spec reference | Step | Status on 2026-10-03 | Use |
|---|---|---|---|
| Wikipedia: Filler (linguistics) https://en.wikipedia.org/wiki/Filler_(linguistics) | 4 | Live | Seed the non-meaningful word list. |
| Wikipedia: Discourse marker https://en.wikipedia.org/wiki/Discourse_marker | 4 | Live | Seed the non-meaningful word list. |
| YouTube: "Google Search Using Python Script" (DevNami, 2014) https://www.youtube.com/watch?v=YLj1kuSZWcU | 6 | Live. The spec's `&t=533s` jumps to the last second; use the link without it. | Concept only; write Python 3 code. |
| PyShark: Take Screenshot using Python https://pyshark.com/take-screenshot-using-python/ | 7a | **Down** (site returns HTTP 500). Archived copy: http://web.archive.org/web/20230327194910/https://pyshark.com/take-screenshot-using-python/ | Covers Pillow `ImageGrab`, `pyautogui`, `mss` (FR-EX-13). |
| AskPython: OCR in Python https://www.askpython.com/python/examples/optical-character-recognition | 7b | Live | `pytesseract` + OpenCV preprocessing. Does not cover the Windows Tesseract install (see 7.2). |
| w3schools.in: Python Database Connection | 8 | **Moved** to https://www.w3schools.in/python/database-connection/ | Concepts only (connect, cursor, execute, commit). Its `MySQLdb` package is Python 2 only. |

---

## 8. Constraints, assumptions and risks

### 8.1 Assumptions

- The team works on Windows 11 x64 with internet access and admin rights for installers.
- Each team member is 18 or older (Gemini API terms).
- The team can pay for API credits for Claude (and OpenAI if OQ-6 = APIs). Gemini runs on the free tier unless OQ-13 approves grounding, which needs billing.
- Demos run on one laptop; nobody else needs network access to the GUI.

### 8.2 Risks

| Risk | Impact | Mitigation |
|---|---|---|
| Search engines show a CAPTCHA or block the IP (shared campus networks are affected for everyone) | Missing results | Low volume (FR-EX-10), stop rule (FR-EX-11), cache (FR-EX-12), run from a home network, SerpApi fallback if approved (OQ-1, OQ-9). |
| OCR gives only breadcrumb URLs, which may be shortened or show page names; Google link targets are opaque `/goto` tokens | Some URLs are partial or approximate | `is_partial` flag (FR-EX-8), separate dedup key for partial URLs (FR-TR-4), cross-check for Bing/Yahoo/DuckDuckGo (FR-EX-9), counting rule (OQ-4). |
| OCR misreads small grey URL text | Wrong or rejected URLs | Preprocessing and tiling (FR-EX-7), standard capture conditions (FR-EX-6), `tessdata_best`, host validation (FR-TR-5), accuracy targets (NFR-10). |
| Engines change ad labels (Google moved to a grouped "Sponsored results" header in Oct 2025; Bing tests faint labels) | Ads leak into clean list | Rules in config (FR-TR-1), ad-host URL patterns, labeled fixtures re-checked before the demo. |
| No Copilot API for students | Copilot step cannot be automated | Manual capture and import (FR-AI-3), instructor approval (OQ-5). |
| API costs | Budget overrun | Spending limits in each console; per-request web search cap (FR-AU-4); no repeat AI search for a term within `CACHE_HOURS` unless forced (FR-AI-1). |
| Model retirements and price changes (e.g. `claude-haiku-4-5` may retire from 2026-10-15; Gemini 3.8 Flash paid price doubles 2027-01-01) | Calls fail or cost more | Model IDs in config (FR-AI-2); check provider deprecation pages before the demo. |
| Windows 11 Smart App Control blocks EDB PostgreSQL binaries | Database fails intermittently | Check Smart App Control during setup; use Docker `postgres:18` if it is On (7.2). |
| Python 3.13 is security-only (no new Windows installers after 3.13.16) | None for this project | Pin 3.13.x; all chosen packages also support 3.14. |
| Microsoft VC++ runtime too old | `torch`/MySQL fail to load with DLL errors | Install the latest v14 redistributable (7.2); self-check (NFR-5). |

---

## 9. Open questions for the instructor

| ID | Question | Proposed answer |
|---|---|---|
| OQ-1 | Google, Bing and Yahoo disallow automated access to `/search`. Is attended, low-volume browser capture (NFR-2) acceptable for steps 6-15? May SerpApi JSON be used to reach volume for some engines? May titles and snippets captured from the engines be shown in the local GUI (DuckDuckGo's AUP bans displaying any portion of its service within another service)? | Attended capture for all four engines at the FR-EX-10 rates; SerpApi only if approved; titles and snippets shown in the local, non-public GUI. |
| OQ-2 | Must the step 7a screenshots be desktop screen grabs (as in the PyShark tutorial), or are browser full-page screenshots (Playwright) acceptable? | Playwright full-page screenshots, plus the literal desktop mode (FR-EX-13) demonstrated on one seed term. |
| OQ-3 | Is the minimum 4 or 5 meaningful words, and do ordinary stop words ("the", "of") count as non-meaningful? | Minimum 5; stop words do not count. |
| OQ-4 | Does GUI-5's "at least 50 URLs" mean per engine or merged across engines? Do partial (breadcrumb) URLs count? | Merged and de-duplicated across engines; partial URLs count but are marked. |
| OQ-5 | Copilot has no API for students. Is a manual Copilot step (run in CUNY Copilot Chat, export or screenshot, import) acceptable for steps 16 and 19? | Yes, as in FR-AI-3. |
| OQ-6 | Step 16 says "repeat step 7" (screen capture + OCR) for the AI assistants. Which method should be used: (1) official APIs, which need paid credits for ChatGPT and Claude; (2) human-driven capture and import (FR-AI-3) for all four assistants, which is free and closest to the literal spec; or (3) a mix? Automating the chat websites is not an option (their terms forbid it). Who pays for any credits? | (3): APIs for ChatGPT, Claude and Gemini; manual capture for Copilot. Team covers a small budget. |
| OQ-7 | Which summarization engine should be graded as "preferred": an LLM API, Copilot, or a free local model? | Claude API by default, with Copilot import (FR-SU-2) and `sumy` fallback available. |
| OQ-8 | PostgreSQL or MySQL? Is the lowercase physical name `my_custom_bot` acceptable? | PostgreSQL 18; lowercase name. |
| OQ-9 | May scripted runs be made from the CUNY network, given that blocks affect everyone on a shared IP? | Run captures from a home network. |
| OQ-10 | Is a local web page in a normal browser the expected "web browser GUI", or a desktop app with an embedded browser? | Local web page; `pywebview` wrapper if a desktop app is wanted (FR-UI-9). |
| OQ-11 | Is source-page scraping (D-1, D-2) required, or discussion only? | Optional module FR-SP. |
| OQ-12 | How is the project submitted: repository, `pg_dump` of the populated database, live demo, report? | Repository + `pg_dump` + live demo. |
| OQ-13 | Should Gemini use Google Search grounding to return cited URLs? This needs Gemini billing, and its terms require showing Google's Search Suggestions with the answer and forbid summarizing or merging grounded results. | No; Gemini answers are ungrounded (FR-AI-1). |
| OQ-14 | If FR-SP is built, may full page text be stored privately for class analysis from sites whose terms allow only personal copies (St. Jude, Boston Children's) or limited extracts (WHO)? | No; store full text only for public-domain sources (cancer.gov) and metadata for the rest (FR-SP-5). |

---

## 10. Traceability

Generated from the Spec columns of section 4. Non-functional requirements that implement a spec item are added in the last column.

| Spec item | Summary | Requirements | Non-functional / other |
|---|---|---|---|
| 1 | Create database MY_CUSTOM_BOT | FR-DB-1, FR-DB-4 | - |
| 2 | Tables for terms, script data, results | FR-DB-2, FR-DB-3, FR-AU-2 | - |
| 3 | Terms of at least 4-5 words; five examples | FR-ST-1, FR-ST-3, FR-ST-5, FR-ST-6 | - |
| 4 | Fillers, discourse markers, Boolean operators do not count | FR-ST-2, FR-ST-3, FR-ST-6 | - |
| 5 | Save the search terms | FR-DB-3, FR-ST-4 | - |
| 6 | Python script for Google search | FR-EX-1, FR-EX-2, FR-EX-3, FR-EX-13 | - |
| 7a | Automated screen capture | FR-EX-3, FR-EX-4, FR-EX-6, FR-EX-13 | - |
| 7b | OCR of the captures | FR-EX-7, FR-EX-8, FR-EX-9 | - |
| 8 | Save raw URL list | FR-DB-3, FR-DB-4, FR-LD-1, FR-LD-4 | - |
| 9 | Remove ads | FR-TR-1, FR-TR-2, FR-TR-5 | - |
| 10 | Remove duplicates | FR-DB-5, FR-TR-3, FR-TR-4, FR-TR-5 | - |
| 11 | Save clean URL list | FR-DB-3, FR-LD-2, FR-LD-4 | - |
| 12 | Add Bing, Yahoo, DuckDuckGo | FR-EX-1, FR-EX-2 | - |
| 13 | Re-run capture for new engines | FR-EX-5, FR-AU-1 | - |
| 14 | Merge new results with stored data | FR-DB-5, FR-TR-4, FR-LD-3 | - |
| 15 | Automate the ETL, loop over engines | FR-AU-1, FR-AU-2, FR-AU-3, FR-AU-4, FR-AU-5 | NFR-5, NFR-6, NFR-7 |
| 16 | AI search with Gemini, Copilot, ChatGPT, Claude | FR-AI-1, FR-AI-2, FR-AI-3, FR-AI-5, FR-AI-6 | - |
| 17 | Save AI outputs | FR-DB-3, FR-AI-4, FR-AI-6 | - |
| 18 | Summarize AI outputs | FR-SU-1, FR-SU-3 | - |
| 19 | Copilot as summarization engine | FR-AI-3, FR-SU-2 | - |
| 20 | Save summaries | FR-DB-3, FR-SU-4 | - |
| GUI-1 | Web browser GUI for search terms | FR-UI-1, FR-UI-9 | - |
| GUI-2 | Visually polished, search-engine style | FR-UI-2 | - |
| GUI-3 | Internet / AI option | FR-UI-1 | - |
| GUI-4 | Feed terms to the ingestion engine | FR-AU-5, FR-UI-3, FR-UI-4, FR-UI-8 | NFR-8, NFR-11 |
| GUI-5 | At least 50 URLs | FR-EX-5, FR-UI-5 | - |
| GUI-6 | AI summary with links to each answer | FR-UI-6, FR-UI-7 | - |
| GUI-7 | Completion | - | Section 11 |
| D-1 | Scrape after removing ads and duplicates; IP limits | FR-EX-10, FR-EX-11, FR-EX-12, FR-SP-1, FR-SP-2, FR-SP-3, FR-SP-4 | NFR-2, NFR-3, NFR-11 |
| D-2 | Scrape original source pages, not engines | FR-SP-1, FR-SP-5 | - |
| D-3 | Screen-capture tool saves URLs with displayed info | FR-EX-4, FR-EX-8 | - |

---

## 11. Deliverables

1. Git repository with source code, `db/schema.sql`, configuration files, the non-meaningful word list, tests and the committed fixture set (`tests/fixtures/`).
2. `environment.yml`, pinned `requirements.txt`, `.env.example`, and a README with setup steps based on section 7 (including the PATH steps for PostgreSQL and the Tesseract check).
3. A populated `MY_CUSTOM_BOT` database (`pg_dump -U bot_app -d my_custom_bot -Fc -f my_custom_bot.dump`) containing runs for all five seed terms in both modes.
4. Sample screenshots and OCR output for each engine beyond the fixtures (a small subset, outside git or in a release asset).
5. Working GUI demonstrated live: Internet mode with >= 50 URLs per seed term (or a shown, logged shortfall because an engine was blocked), AI mode with summary, links and the imported Copilot answer.
6. Short written discussion of D-1 to D-3, including the compliance choices in NFR-2 and NFR-3.

---

## Appendix A: Spec numbering and cross-references

The outline's numbered list has steps 1-20, then seven numbered GUI items (GUI-1 to GUI-7; the seventh is "This completes the project"), then three discussion topics (D-1 to D-3). Word renders the sub-items of steps 3 and 7 as i-v and i-ii; this document labels them 3a-3e and 7a-7b, following the outline's own "step (a)". Some cross-references inside the outline point at the wrong step; this document reads them by content:

| Outline text | Literal reference | Interpreted as |
|---|---|---|
| Step 2: "results from step 3, 4, 5, 6, 7, 8, 9" | 3-9 | Output of every pipeline stage |
| Step 8: "URL list generated by step 6" | 6 | URLs from the capture and OCR in step 7 |
| Step 11: "URL list generated by step 9" | 9 | The ad-free list after de-duplication (steps 9-10) |
| Step 12: "Modify the script from step 3" | 3 | The search script from step 6 |
| Step 13: "repeat steps 4 & 5" | 4, 5 | Repeat search and capture (steps 6-7) for the new engines |
| Step 14: "Load the data from step 8 to add data from step 6" | 8, 6 | Merge the new engines' results with the stored results |
| D-2, D-3: "implementing step 1" | 1 | The capture-first approach of discussion topic D-1 |

Step 16's "Repeat step 7" is a correct reference: it literally means capturing the AI answers with screen capture and OCR. This document offers that path through FR-AI-3 and proposes APIs for three assistants (OQ-6).
