# Search Fusion

**Data Ingestion Engine + Web GUI**

DSE I2400 - Advanced Web Scraping - Project Report

Author: Hao Zhu
Date: 2026-12-08
GitHub: `https://github.com/Arden-Zhu/search-fusion`

---

## Executive summary

I built a Data Ingestion Engine (ETL) plus a search-engine-style web GUI called **Search Fusion**. Given one search term, it collects results from four search engines (Google, Bing, Yahoo, DuckDuckGo) and four AI assistants (Claude, ChatGPT, Gemini, Copilot), cleans and de-duplicates them, saves everything into SQL Server, and presents it in a web page.

The Internet mode fuses the four engines' rankings into one combined ranking using **Reciprocal Rank Fusion (RRF)**. The AI mode turns the four answers into a summary and adds two analyses that the AIs themselves cannot do: **consensus / disagreement** (break the answers into claims and, claim by claim, mark whether each AI supports or contradicts it, verifying that the quoted sentence really appears in the answer) and a **citation check** (open every source URL an AI gives and see whether it exists and whether it also shows up in this Internet search). Two more creative features are **similar past searches** (semantic nearest-neighbor matching with embeddings, to avoid repeating a search) and **engine contribution analysis** (quantifying how many unique results each engine brought, its ad share, and the pairwise Jaccard overlap between engines).

The core findings are backed by data. In search 8, Google contributed 39 URLs that only it found, while Bing, Yahoo and DuckDuckGo overlapped heavily (Yahoo vs DuckDuckGo page-level Jaccard 0.88, site-level 0.92); Bing's results carried the most ads (11 of 50, 22%). In the citation check, most of the sources the AIs cited were not in the Internet search results, and some (Gemini in search 8) even returned 404/410, which is exactly what makes the check worthwhile.

---

## 1. Objective

The goal is a Data Ingestion Engine plus a web GUI: given one search term, automatically collect results from several search engines and several AI assistants, clean and save them through an Extract-Transform-Load pipeline, and display them in a search-engine-like web page.

Measurable goals:

1. Cover **four search engines** (Google, Bing, Yahoo, DuckDuckGo) and **four AI assistants** (Claude, ChatGPT, Gemini, Copilot), all driven by one script that loops over them automatically.
2. Show at least **50 URLs** in Internet mode (87-106 in practice), ad-free and de-duplicated, with a combined ranking.
3. Show a **summary with links** in AI mode: the summary links into each AI's full answer.
4. Record search terms, every run, raw URLs, cleaned URLs, AI outputs and summaries in the database.
5. On top of the basics, add several creative features (see §6): combined ranking, similar past searches, consensus/disagreement, citation check, engine contribution, and revisiting past results.

One design stance runs through the whole project: **don't store what you can compute**. The combined ranking, the consensus classes and the citation labels are never written to the database; they are computed from the raw data at display time. The benefits are in §3.

---

## 2. System overview

This section introduces the whole system from three complementary angles, to set up the detail that follows: the **data flow** (Figure 1, where data comes from, what processing it goes through, where it is stored), the **control flow** (Figure 2, in what order a single search happens), and the **software architecture** (Figure 3, how the code is layered and which external services it calls). One structure runs through all three figures: the system has two data paths that share a single term and a single GUI. **Internet search** goes through the search engines, **AI search** goes through the AI assistants; both paths write their results into the same database `DE_WEB_SEARCH`, and the GUI reads back from the database to display them.

![Figure 1: system data flow. One term enters both the Internet search (Extract-Transform-Load over four engines) and the AI search (four AI answers, summary, citation check); both write to SQL Server, and the Flask + Vue GUI only reads from the database.](images/data_flow.png)

**Figure 1: system data flow.** Figure 1 shows where the data goes, organized by the three **Extract / Transform / Load** stages. A term splits into two paths: the Internet path runs Extract (capture raw results plus screenshots), Transform (remove ads, de-duplicate) and Load (store the clean URL list) over four engines; the AI path collects answers from four AIs and builds the summary and citation check. Everything both paths produce is written into `DE_WEB_SEARCH` on SQL Server. On the far right, the Flask + Vue GUI **only reads from the database** and never scrapes, which fully decouples "collection" from "display".

**Figure 2 takes a different angle: the control flow, in what order a single search happens.** A term first passes two gates: does it have at least 5 meaningful words (blocked if not, with a loop back to editing), and is there a semantically similar past search (if so, the user can open the old results directly and avoid repeating a ~10-minute scrape). When a search really runs, it runs one at a time, and the Internet and AI pipelines run in parallel; each step writes its result to the database as it finishes, and everything finally lands in the GUI. Figure 2 is the orchestration; the two pipelines are drawn in full in **Figure 2b** (Internet search / ETL) and **Figure 2c** (AI search), so the decisions and recovery paths inside each are visible rather than hidden in one box.

![Figure 2: main control flow. Enter a search term -> check at least 5 meaningful words (loop back if not) -> if a similar past search exists, optionally open the saved result -> otherwise run one search at a time, forking into the Internet (ETL) and AI pipelines -> show the results in the GUI.](images/software_flowchart.png)

**Figure 2: main control flow.** The two gates (meaningful words, similar past search) decide whether a search runs at all; a real search runs one at a time and forks into the two pipelines, which rejoin at the GUI. Every step writes its result to the database as it finishes, and the GUI only reads the database. Figure 1 is about "what the data is stored as", Figure 2 about "in what order things happen"; the two pipelines are expanded next in Figures 2b and 2c.

![Figure 2b: Internet search (ETL) detail. For each of the four engines, pick the capture method (Google/Yahoo through the user's Chrome, Bing/DuckDuckGo through Playwright), page through until 50 results or no new ones with a wait between pages, save screenshots/HTML and raw results, and on a failed page record the error and skip the engine; then remove ads, canonicalize and de-duplicate, load the clean list, and compute the RRF ranking at display time.](images/software_flowchart_internet.png)

**Figure 2b: Internet search (ETL) detail.** This expands the Internet pipeline: the capture-method branch per engine, the page-by-page loop with its 10-20 s wait, the per-engine failure path (record the error, skip the engine, keep the rest), and then Transform (remove ads, canonical `url_key`, de-duplicate), Load (`clean_url` + `clean_url_source`), and the RRF ranking computed at display time (§3.2, §4, §6.1).

![Figure 2c: AI search detail. For each AI, reach it by API (Claude, ChatGPT, Copilot/Azure) or web (Gemini), with a manual-paste fallback if no answer comes; save each answer; summarize the four into claims with each AI's stance and quoted sentence; verify each quote really appears in the answer (flagged and not counted if not); then open every cited URL and classify it as in_results / not_in_results / not_found / unverified.](images/software_flowchart_ai.png)

**Figure 2c: AI search detail.** This expands the AI pipeline: the api / web / manual branch per AI, the summary that extracts claims and each AI's stance with a quoted sentence, the quote-verification gate (an unfound quote is flagged and not counted, §6.3), and the citation check that opens each cited URL and sorts it into four labels (§6.4). As everywhere else, the summary, the consensus and the citation labels are computed at display time, not stored (§3.2).

The stack and layering are shown in Figure 3:

- **Python** for the ingestion script (ETL), **Playwright** to drive the browser for scraping.
- **SQL Server 2025** for storage, accessed with **pyodbc** and plain SQL.
- **Flask** serves a set of JSON APIs, and the front end is **Vue 3 + Bootstrap 5**.
- One key constraint: **the web and the script communicate only through the database**. The script runs searches and writes the database; the page reads the database and displays. Neither calls the other directly, so a search can run from the command line or be triggered from the page without interfering.

![Figure 3: software architecture. Left column, four layers: Web page (Vue 3.5 + Bootstrap 5.3), Web server (Flask JSON API), Data Ingestion Engine (Python 3.13), Database (SQL Server 2025, VECTOR(384)); right column, the external services the engine calls: Search engines, AIs, Other tools.](images/software_architecture.png)

**Figure 3: software architecture.** On the left are the four layers (web page / web server / Data Ingestion Engine / database); on the right are the external services the engine calls: the four search engines (Google/Yahoo through the user's own Chrome, Bing/DuckDuckGo through Playwright), the four AIs, and the tools used by the summary, similar searches and citation check. The web and the script communicate only through the database.

---

## 3. Database design and data processing

The database is one of the cores of this project. This section covers how the 16 tables of `DE_WEB_SEARCH` are organized, and one principle that runs through the design: don't store what you can compute.

![Figure 4: the ER model of DE_WEB_SEARCH, 16 tables. On the left is the search skeleton (search_term, search, search_source, page_capture), in the middle the Internet search (raw_result, clean_url, clean_url_source), on the right the AI search (ai_answer, cited_url, summary, claim and so on).](images/er_model.png)

**Figure 4: database ER model (16 tables).**

### 3.1 How the tables are organized

The 16 tables fall into four groups:

- **Search skeleton**: `search_term` (the trimmed term, its meaningful-word count, its embedding), `search` (one search; the same term can be searched many times), `search_source` (one engine or one AI within a search, with its progress and errors), `search_history` (a log of user actions), `page_capture` (the screenshot and HTML path of each page), `source` (the fixed 8 rows: 4 engines + 4 AIs).
- **Internet search**: `raw_result` (the raw results, ads included, flagged by `is_ad`), `clean_url` (one row per URL after de-duplication, with a `url_key`), `clean_url_source` (which engine found this URL and at what rank).
- **AI search**: `ai_answer` (each AI's full answer, method, model, cost), `cited_url` (each source URL an AI gives, with its `http_status` and `check_result` after being opened), `answer_citation` (which AI cited which URL).
- **Summary**: `summary` (the overall summary), `answer_summary` (one summary per answer), `claim` (the extracted claims), `claim_position` (each AI's stance on each claim, its quoted sentence, and whether that sentence really is in the answer).

### 3.2 Compute at display time, don't store

**The combined ranking, the consensus classes and the citation labels are never written to the database; they are computed at query time.** For example:

- The combined ranking uses RRF, computed on the spot from each engine's rank in `clean_url_source` (§6.1).
- Whether a claim is agreement or disagreement is decided on the spot from each AI's stance in `claim_position` (§6.3).
- A citation's label (in results / not in results / not found / unverified) is computed on the spot from the `http_status` in `cited_url` and a comparison against `clean_url` (§6.4).

The reason: formulas change. The RRF parameters, the rules for classifying a claim, and the exact criteria for the citation labels were all tuned during development. If the results were stored, every change to a formula would mean backfilling historical data; as it stands, I change a single pure function in the display layer and every past search updates immediately, without touching a single row of raw data.

A few more things are worth noting at the database level:

- `clean_url.url_hash` is a **computed persisted column**, the SHA2_256 of `url_key`; together with `UNIQUE (search_id, url_hash)` it enforces at the database level that no URL repeats within one search.
- `search_term.embedding` uses SQL Server 2025's **VECTOR(384)** type to store the term's vector for similar past searches (§6.2); `embedding_model` records the model name so only vectors from the same model are compared.
- `search` has a filtered unique index `ux_one_running` that guarantees **only one search runs at a time** (a run occupies Chrome and cannot be concurrent).

---

## 4. Internet search: Data Ingestion Engine (ETL)

**This is the Internet search of the two search modes; it runs the Extract-Transform-Load (ETL) pipeline.** This section covers how the ingestion engine turns a term into a clean, de-duplicated, source-tagged list of URLs in the database, which is the Internet pipeline in Figure 2b (§2).

### 4.1 Extract (search and capture)

**I use two capture methods, chosen according to each engine's anti-bot behavior.** Google and Yahoo are sensitive to automated browsers (Playwright often hits a CAPTCHA or an HTTP 500), so for those two the results page is opened in the user's own Chrome, the whole page's HTML is copied, and then parsed; Bing and DuckDuckGo are captured by Playwright in a background window, which uses no keyboard, mouse or clipboard. Both methods **save a screenshot** of every page; the screenshot and HTML paths are recorded in `page_capture`, with the files on disk.

Each engine pages through until it has 50 raw results (ads included), so the four engines total 200 raw results (see the table in §4.4; the raw count is 200 in all three searches).

**On OCR: I did not use OCR; I extract the full URL straight from the page's HTML.** The project instruction suggests running OCR on the screenshots, but a results page does not show the full URL: it shows a truncated, abbreviated breadcrumb address. As in Figure 5, Google displays a link as `https://my.clevelandclinic.org › health › diseases › 249…` or `https://www.nature.com › … › articles`, with the real long URL cut off by `…`. OCR of a screenshot can only read these shortened addresses, not the real links you can open and de-duplicate. Parsing the page's HTML gives accurate, complete URLs, which is the more reliable engineering choice. The screenshots are still saved, as a record of the capture.

![Figure 5: a Google results page. Each result shows a truncated breadcrumb address (my.clevelandclinic.org › health › diseases › 249…, nature.com › … › articles, healthcare.utah.edu › conditions › cancer-care › d…); the real full URL is not shown, so OCR of the screenshot cannot read a usable link.](images/google_truncated_urls.png)

**Figure 5: a results page shows only truncated URLs (Google as an example).** The addresses are abbreviated breadcrumbs (`… › 249…`, `… › d…`), and OCR would only read those fragments; the complete link has to be parsed from the page HTML.

**So where does the full URL actually come from? The page shows a truncated breadcrumb, but each result's real address lives in full in its `<a href="...">` attribute.** So however the page is obtained, it all converges on one step: parse the HTML and read each result link's `href`. **The entire capture process is automated by the script, with no manual clicking, copying or screen-reading**; the two methods below only differ in how the script collects the HTML, split across engines as described at the top of §4.1:

- **Google, Yahoo** (through the user's own Chrome): the script **drives** Chrome automatically to open the results page, then programmatically issues `Ctrl+A` to select all and `Ctrl+C` to copy the **whole page's HTML** to the clipboard (the keyboard and clipboard are driven by the program, with no human involved), and then parses that HTML for the `href`.
- **Bing, DuckDuckGo** (through Playwright): the script loads the results page **automatically** in a background Playwright window, gets the page HTML directly, and parses it for the `href`.

There is one last step after the `href`: some engines do not give a direct link but wrap it in their own redirect. Bing uses `bing.com/ck/a?u=a1<base64>`, Yahoo uses `r.search.yahoo.com/…/RU=<encoded>`, DuckDuckGo uses `duckduckgo.com/l/?uddg=<encoded>`; `unwrap()` unwraps that redirect and restores the real target URL (Google's anchor is usually a direct link already). This way all four engines end up with complete URLs that can be opened and canonically de-duplicated, with OCR never in the loop.

### 4.2 Transform (cleaning)

**Cleaning has three steps: remove ads, normalize URLs, de-duplicate.**

- **Remove ads**: ad results are flagged at capture time (`raw_result.is_ad`) and excluded during cleaning. Ads are identified from each engine's own page markup: engines put sponsored results into a dedicated ad container or give them a dedicated class, and the HTML parser decides from that (Google checks the ad redirect `/aclk` or the `tads`/`bottomads` containers, Bing checks `.sb_adTA`, DuckDuckGo checks `data-testid="ad"`, Yahoo checks `div.ads`). Ads stay in the raw table and are never deleted; they just don't enter the clean list.
- **URL normalization (cleaning the URL itself)**: the same page often shows up in different "wrappings": some carry `utm_`/`gclid` tracking parameters, some have `www.`, a trailing slash or a case difference. For each URL I compute a **canonical url_key**: drop the scheme, drop `www.`, drop the trailing slash, drop `utm_` and other tracking parameters, then sort the remaining parameters. This both removes tracking noise and gives de-duplication a single basis for comparison. (Note: the `url` field stored in `clean_url` is still the **complete, real** URL, used for display and for opening; `url_key` is only used for de-duplication comparison and does not replace the displayed link.)
- **De-duplicate**: the same `url_key` means the same page. A URL can appear many times across engines, or even within one engine; rows with the same `url_key` are merged into one. De-duplication is done within a single search.

During de-duplication I record **which engines found each URL and at what rank** (`clean_url_source.engine_rank`), which is the raw material for the combined ranking and the engine contribution analysis later.

### 4.3 Load (save)

**Raw and clean live in two separate tables, and the raw data is never modified.** `raw_result` keeps every row each engine returned verbatim (ads and duplicates included); `clean_url` keeps the clean, one-row-per-URL list after ads and duplicates are removed. The benefit: if the cleaning rules change (for example an adjustment to the canonical rule), there is no need to search again, just recompute clean. Original evidence and derived results stay separate.

### 4.4 Automation

**One script takes one term and loops over the four engines automatically to run the whole ETL:**

```
python -m search_fusion.run "search term"
```

The table below is the measured ETL result of three complete searches; every number comes from a database query:

| search | term | raw | ads | duplicates removed | clean URLs | per-engine distinct (G/B/Y/D) |
|---|---|---|---|---|---|---|
| 8 | Childhood cancer treatment best hospitals Europe Asia "Latin countries" | 200 | 13 | 96 | **91** | 49 / 39 / 48 / 50 |
| 9 | Childhood cancer morbidity rate "ethnicity or race" | 200 | 17 | 77 | **106** | 50 / 39 / 44 / 50 |
| 10 | Childhood cancer early diagnosis methods | 200 | 21 | 92 | **87** | 45 / 30 / 46 / 50 |

After de-duplication all three searches give more than 87 URLs, comfortably above the required floor of 50. Ads and duplicates account for roughly half of the raw results (for example, of search 8's 200, 13 ads plus 96 duplicates leave 91), which shows the cleaning step is really doing work.

![Figure 6: the ETL yield of three searches. Four engines total 200 raw; after ad removal 187/183/179 remain; after de-duplication 91/106/87 clean URLs result.](images/etl_funnel.png)

**Figure 6: ETL cleaning yield (search 8/9/10).** All three searches start from 200 raw and, after removing ads and duplicates, settle at 87-106 clean URLs, always above the required floor of 50; most of what is cut from raw to clean is ads and duplicates, which shows the cleaning step genuinely earns its place.

---

## 5. AI search

AI mode asks the same term to four AI assistants, saves the answers, builds a summary, and then runs two analyses (§6.3, §6.4). This section covers the collection and the summary first.

**Four AIs, one shared prompt.** The four sources are reached (see Figure 3) as follows:

- **Claude**: through the Claude API (Sonnet 5.5, with web search).
- **ChatGPT**: through the OpenAI Responses API (with web search).
- **Gemini**: through its web page, captured with Playwright, not signed in.
- **Copilot**: the brief originally specified Copilot, but it has no stable programmatic interface; on the professor's advice this slot uses **Azure OpenAI (gpt-5-mini)** instead (recorded in the `source` table as `Copilot (Azure OpenAI gpt-5-mini)`).

All four AIs receive the **same prompt** (under 400 words, asked to cite sources and give full URLs), so the answers are comparable. `ai_answer.method` records whether an answer came in via api, web or manual. The API is preferred; if an AI fails, an answer can be pasted in by hand (method = manual) and the summary rebuilt.

**The summary uses Claude Sonnet 5.5.** It fuses the four answers into one overall summary and also gives each answer its own single summary.

![Figure 7: top of the AI results page. Full-answer links for the four AIs, with the overall summary of the four answers below.](images/gui_ai_summary.png)

**Figure 7: the full-answer links + overall summary at the top of the AI results page.** The four tags above the summary each link into one AI's full answer.

![Figure 8: the Full answer page, showing the complete original text of one AI's answer, with a switcher between the four AIs at the top.](images/gui_full_answer.png)

**Figure 8: the Full answer page.** Each AI's full answer is stored verbatim in `ai_answer.answer_text`, and this page shows the original text; clicking a quoted sentence in the consensus table brings you here and jumps to that sentence, highlighted (§6.3).

### 5.1 Cost of one AI search

**The Internet search uses no paid API: it scrapes pages, so it costs nothing. The AI search calls two paid APIs; the other two AI slots cost the project nothing.** Claude is reached through the Claude API and ChatGPT through the OpenAI Responses API, both paid; Gemini is read from its web page, and the Copilot slot runs on Azure credits, so both are $0 to the project. Each answer's real cost is computed from the token usage the API reports, times the rates in `config.toml`, and stored in `ai_answer.cost_usd`; the summary's cost is stored the same way in `summary.cost_usd`.

| model | input ($ / million tokens) | output ($ / million tokens) |
|---|---|---|
| Claude Sonnet 5.5 (answer + summary) | 2.00 | 10.00 |
| ChatGPT / OpenAI (answer) | 2.00 | 10.00 |

Web search is billed at about $0.01 per call and cached input at $0.10 per million tokens; Gemini (web) and Copilot (Azure credits) are $0 to the project.

The measured cost of the three searches, read back from the database (USD):

| search | Claude | ChatGPT | Gemini | Copilot | summary | total |
|---|---|---|---|---|---|---|
| 8 | 0.0520 | 0.1144 | 0 | 0 | 0.0460 | **0.21** |
| 9 | 0.0462 | 0.1052 | 0 | 0 | 0.0372 | **0.19** |
| 10 | 0.0519 | 0.0287 | 0 | 0 | 0.0415 | **0.12** |

So one full AI search (four answers plus the summary) costs about **$0.12 to $0.21**, roughly 10-20 US cents, and the Internet search adds nothing in API terms. Four things keep the cost down: **viewing a saved result reads the database and makes no API call** (§3.2, §6.6); the shared prompt asks each AI to answer in at most 400 words, bounding the output tokens; the summary is only (re)built on demand, never repeated automatically; and the `ux_one_running` lock (§3.2) stops two searches, hence two bills, from running at once.

---

## 6. Creative features

These are the extra features built on top of the basics. Each one closes a gap the basic requirements don't cover, and is illustrated with a screenshot (and, for some, a data figure).

### 6.1 Combined ranking (RRF)

**The basics only ask you to list the URLs, not to rank them; yet the four engines each give their own ranking, so whose should you trust?** I fuse the four rankings into one overall ranking with Reciprocal Rank Fusion (RRF): a URL ranked `r` on some engine scores `1/(k+r)` (k=60), and the four engines' scores are summed into a combined score. The benefit: a URL found by multiple engines and generally near the top rises to the front, while a single engine's accidental high placement doesn't dominate.

![Figure 9: the Internet results page. The header line shows 91 URLs, 200 raw, 13 ads, 96 duplicates; chips filter by engine; the tag under each result shows which engines found it and at what rank.](images/gui_internet_results.png)

**Figure 9: Internet results (combined ranking + source tags + filter chips).** Taking search 8 as an example, the top result "World's Best Pediatric Cancer Hospitals in 2026" was found at Bing #1, DuckDuckGo #1, Yahoo #1 and Google #15: the four engines nearly agree, so it ranks first overall. The tag under each result makes the ranking **explainable**; the chips above (All 91 / Google 49 / Bing 39 / Yahoo 48 / DuckDuckGo 50) let you look at a single engine. The combined score and the tags are computed at display time, not stored.

### 6.2 Similar past searches

**The basics say nothing about "don't re-search the same question"; and since one full search takes about 10 minutes, repeating it is wasteful.** So as a term is typed, the system proactively suggests semantically similar past searches and lets the user choose between viewing the old results or searching again. Each term's vector is computed with a local embedding model (fastembed's bge-small-en-v1.5, 384-dimensional) and stored in `search_term.embedding` (VECTOR(384)). A new input's vector is computed live and matched by nearest neighbor against past terms.

![Figure 10: on Home, typing "Childhood cancer incidence rate by race and ethnicity" surfaces the similar past search "Childhood cancer morbidity rate 'ethnicity or race'", with the differing words highlighted.](images/gui_home_similar.png)

**Figure 10: the similar-past-search suggestion.** In Figure 10 the new input and the past term use different words (morbidity vs incidence, different phrasing) but are semantically close, and the system finds it and **highlights the differing words**. It only suggests, never auto-substitutes: the user can still search again. This avoids spending 10 minutes repeatedly on the same question. The "6 meaningful words" indicator at the top is a live check of the meaningful-word minimum (the spec asks for at least 4-5; this project enforces 5), with fillers and AND/OR/NOT not counted.

### 6.3 Consensus and disagreement

**The basics stop at "produce a summary", which hides where the four AIs agree or conflict, and a summary may even smooth a disagreement away.** So I break the four AIs' answers into a set of anonymized claims and, claim by claim, mark whether each AI supports, contradicts or doesn't mention it, verifying that the quoted sentence really appears in the answer. This is exactly the question a summary itself cannot answer: where the four AIs agree and where they conflict.

![Figure 11: a Disagreements card. One claim "American Indian or Alaska Native children had the highest incidence, at 20.2 per 100,000", supported by ChatGPT, contradicted by Gemini, not mentioned by Claude or Copilot.](images/gui_ai_disagreement.png)

**Figure 11: a disagreement card (search 9).** Disagreements are shown first, because a disagreement carries the most information. In the one in Figure 11, ChatGPT supports and Gemini contradicts.

![Figure 12: the agreement/disagreement table. One claim per row, labelled Disagreement / Agreement / Partly mentioned; one column per AI, with a check for support, a cross for contradict, a dash for not mentioned; clicking a mark pops up that AI's own sentence.](images/gui_ai_claims.png)

**Figure 12: the consensus table + quote popover (search 9).** Clicking any mark pops up the AI's **own sentence** for that claim, with a "Show in the full answer" link that jumps to the original text. A key honesty design: the program checks whether that sentence actually appears in that AI's answer, and **if it is not found, the mark is flagged yellow and not counted** (`claim_position.quote_found = 0`), which stops the summary model from inventing a stance for an AI. Search 9's 10 claims break down into 1 disagreement, 2 agreements and 7 partly mentioned. One necessary caveat: **consensus does not equal correctness**, and the four AIs can be wrong together (this point, and the identity of the summarizing AI, are discussed in §9).

![Figure 13: the claim-consensus breakdown of three searches. Each search's claims are counted by Agreement / Partly mentioned / Disagreement.](images/consensus_breakdown.png)

**Figure 13: consensus breakdown (search 8/9/10).** Most claims fall into "partly mentioned" (only some AIs mention them), while true agreement and disagreement are both few; search 9 has 1 disagreement, and search 10 is the most unanimous (6 agreements). This quantifies "just how much the four AIs actually agree".

### 6.4 AI citation check

**The basics stop once the AI's answer is stored as a result, with no one checking whether the sources it cites are real.** So I open every source URL an AI gives, one by one, to see whether it exists, and compare it against this Internet search's results, to surface sources an AI may have fabricated or that have gone dead.

![Figure 14: Citation check. A summary table with, per AI, the number of sources given and the counts of in results / not in results / not found / unverified; below it, a per-URL detail table.](images/gui_ai_citation.png)

**Figure 14: Citation check summary + detail (search 9).** Each source URL is stored in `cited_url`; after being opened, its `http_status` and `check_result` are recorded and compared against `clean_url`, yielding four labels:

- **in results**: the page opens, and the Internet search also found the same page.
- **not in results**: the page opens, but the Internet search did not find it.
- **not found**: HTTP 404/410 or the domain doesn't exist, possibly fabricated or deleted.
- **unverified**: the other side refused the check (403/406, rate limiting, timeout, redirect to home), and the page may still exist.

What search 9 shows: the four AIs gave 16 sources in total, but most were **not in** the Internet search results (4 of Claude's 5 sources were not in, 1 of ChatGPT's 2), which means the AIs' sources differ noticeably from the search engines' top results. In search 8, 3 of Gemini's 9 sources returned not found outright: this is exactly where the check pays off. Two honesty boundaries, each stated once: **failing to open, or not being in the results, does not mean fabricated** (it may be a paywall, anti-scraping, or a moved page); and **a Gemini web URL may come from its memory rather than a real retrieval**, as noted below the table.

![Figure 15: the citation check result of search 8. Each AI's source URLs are classified as in results / not in results / not found / unverified.](images/citation_outcomes.png)

**Figure 15: citation check result (search 8).** Most of the sources the four AIs gave are **not in** the Internet search results (the amber segment dominates), with Claude matching the most; Gemini has 3 outright **not found** (red, 404/410 or a nonexistent domain). This is exactly the value of the check: without opening each one, these dead or self-contained sources would never surface.

### 6.5 Engine contribution analysis

**The basics only say "remove ads, de-duplicate, give at least 50 URLs", but never ask "which engine actually carries these results".** This feature quantifies each engine's contribution for one Internet search: how many distinct URLs it gives, how many of those only it found, how large its ad share is, and how much any two engines overlap.

![Figure 16: the Engine comparison page. At the top, stacked bars split each engine's 50 links into distinct / within-engine duplicates / ads; in the middle a contribution table gives links, distinct, only-this-engine, share, sites, ad share; at the bottom, heatmaps of the page and site Jaccard overlap matrices.](images/gui_engine_comparison.png)

**Figure 16: Engine comparison (bars + contribution table + two overlap matrices, search 8).** This page answers three questions at once:

1. **How many of each engine's 50 are useful?** The bars split the links into distinct (blue), within-engine duplicates (amber) and ads (teal). Bing has 11 ads among its 50 (22% ad share), the highest of the four; Google and DuckDuckGo have none.
2. **Who contributed unique results?** The "Only this engine" column of the contribution table: Google has 39 unique, Yahoo 2, Bing and DuckDuckGo 0. Google is the most distinctive.
3. **How much do the engines overlap?** The two Jaccard matrices (same page, same site): Google's page-level Jaccard with the other three is only 0.09-0.11, while Bing, Yahoo and DuckDuckGo overlap heavily with each other (Yahoo-DuckDuckGo page 0.88, site 0.92). So Bing/Yahoo/DuckDuckGo return similar results, while Google provides the most differentiated information.

All of these numbers are computed at display time from `clean_url_source` and `raw_result`, adding no storage. They also give a quantitative basis for one of the limitations in §9: Bing/Yahoo/DuckDuckGo overlap heavily and act like "duplicate votes" in the combined ranking.

![Figure 17: the page-level Jaccard overlap heatmap of search 8. The pairwise overlap of the four engines, darker meaning more overlap.](images/engine_overlap.png)

**Figure 17: engine overlap heatmap (search 8, page-level Jaccard).** At a glance: Google barely overlaps with the other three (0.09-0.11, light), while Bing, Yahoo and DuckDuckGo overlap heavily with each other (dark, Yahoo-DuckDuckGo reaching 0.88). So Google provides the most differentiated results, and the other three look more like "duplicate votes".

### 6.6 Revisiting past results + Run Search Again

**The basics only handle "search once, save once"; they say nothing about how to revisit a past result, nor do they warn you whether what you're looking at is stale.** Four entry points let you view a past search's saved results directly without triggering a new search; when you view old results, the time they were searched is shown clearly, with a one-click re-search.

![Figure 18: the header line of an old result. It shows the search time "Nov 25, 2026, 6:38 PM", a yellow "older result" badge, a date dropdown, and a "Run Search Again" button.](images/gui_older_result.png)

**Figure 18: the time label of an old result + Run Search Again (an improvement in this round, feature B).** The same term may have been searched many times. When viewing a result, the header line shows the **time of that search** in bold; if it is not the latest one, a yellow "older result" badge appears; a date dropdown switches between the multiple searches of the same term; and "Run Search Again" starts a new search with one click (the old results are kept). This solves a real confusion: previously, when viewing an old result, you couldn't tell how old the data was.

![Figure 19: History / Saved searches. One row per term, listing the most recent Internet and AI searches with their time and result count, clickable to open.](images/gui_history_saved.png)

**Figure 19: History / Saved searches.** Every term ever searched is gathered here, each row giving the time and count of the two search kinds (Internet / AI), clickable to open the corresponding saved result.

**History also has an append-only action log.** Saved answers "which terms were searched"; Activity answers "what actions happened, in time order". The `search_history` table records every new search and every view of an old result; it is a complete transaction log, and an audit trail of "where the data came from and when".

![Figure 20: the Activity tab of History, an append-only action log recording every new search and view result.](images/gui_history_activity.png)

**Figure 20: the History / Activity action log (transaction log).** `search_history` is append-only, never modified, recording every action (new search, view old result); together with the Saved page above (Figure 19) it lets a user fully retrace what they did.

---

## 7. The web GUI at a glance

The GUI, called Search Fusion, imitates a common search engine and then improves on it, with an English interface. This section fills in the pages not shown on their own earlier, so the whole interface can be seen at once.

The GUI is written in Vue 3 + Bootstrap 5 with no build step. Earlier sections already showed: Internet results (Figure 9), Engine comparison (Figure 16), the AI results' summary / disagreement / claims / citation (Figures 7, 10, 11, 12), the Full answer (Figure 8), and History's Saved and Activity (Figures 19, 20). Below are the starting page and the in-progress page.

![Figure 21: the Home page. A logo, a search box, two checkboxes for Internet / AI, a Search button, with recent searches below.](images/gui_home.png)

**Figure 21: the Home page.** A search-engine-style entry: type a term, check Internet and/or AI, and start the search. As you type, meaningful words are checked live (Figure 10) and similar past searches are suggested.

![Figure 22: the Progress page. While a search runs, the left column shows the four engines plus an "ad removal / de-duplication" step, the right column the four AIs plus summary and citation check; a banner at the top warns not to touch the computer while Google/Yahoo use Chrome.](images/gui_progress.png)

**Figure 22: the Progress page.** A full search takes about 10 minutes, and this page shows each engine's and AI's status live. Because Google and Yahoo use the user's Chrome (occupying the screen, keyboard and clipboard), a banner at the top prominently warns **not to touch the computer during that time**; once Google/Yahoo finish, it signals that the machine is free again. (This figure is a constructed in-progress state for illustration.)

The GUI meets three hard requirements: Internet mode shows at least 50 URLs (87-106 in practice, Figure 9); two search modes (Figure 21); and AI mode gives a summary with links (Figure 7).

---

## 8. Implementation notes

This section covers a few key engineering trade-offs. The overall layering is in Figure 3 (§2).

**Architecture: the web and the script communicate only through the database.** Flask starts the Python search script, one at a time (enforced by the database's `ux_one_running` index); the script writes the database, the page reads it. This way a search can run from the command line or be triggered from the page, and both see the same data.

**Module responsibilities** (the code listing is in the zip):

| module | responsibility |
|---|---|
| `engines/` | capture for the four engines (both Chrome-copy and Playwright) |
| `clean.py` | Transform: remove ads, merge and de-duplicate across engines |
| `urls.py` | canonical url_key normalization (pure function) |
| `similar.py` | term embedding and nearest-neighbor matching |
| `summary.py` | call the summary model, extract claims, verify quoted sentences |
| `citations.py` | open AI source URLs, decide the labels |
| `web/` | Flask JSON API (api.py, queries.py) + Vue front end (static/) |

**Testing and functional validation.** The project has **32 automated tests, all passing**, and they run fully offline: no request goes to a search engine or an AI, and a small local HTTP server stands in for the pages the citation check opens. The table below groups them by the behavior they verify.

| behavior verified | what the test checks | result |
|---|---|---|
| Meaningful-word gate | a 2-word term is rejected; the five outline terms (6/5/5/6/9 words) pass; fillers and AND/OR/NOT are not counted | pass |
| Term normalization | the saved vs searched form of a term; two terms are the same once punctuation and quotes are ignored | pass |
| Ad detection | a sponsored result in each engine's own ad container (Google `tads`/`aclk`, Bing `.b_ad`, Yahoo `div.ads`, DuckDuckGo `data-testid="ad"`) is flagged `is_ad` | pass |
| Result parsing | each engine's organic title / URL / snippet is parsed from saved HTML | pass |
| Redirect unwrap | Bing, Yahoo and DuckDuckGo redirect links unwrap to the real target URL | pass |
| Canonical de-duplication | `www`, scheme, trailing slash, `utm_*` and `gclid` are ignored, so the same page yields one `url_key` | pass |
| End-to-end cleaning | on the saved test pages, 4 x 50 raw results reduce to 33 ads and 92 merged URLs | pass |
| RRF combined ranking | a URL found by two engines beats a single engine's first place; the score is the summed `1/(k+rank)` | pass |
| Consensus classes | agreement / disagreement / partly, and a quote that is not found in the answer counts for nothing | pass |
| Quote verification | a quoted sentence is accepted only if it really appears in that AI's answer; a made-up quote is rejected | pass |
| Engine contribution | the `domain`, `jaccard` and overlap-matrix helpers (diagonal, symmetry) | pass |
| Citation labels | a local server returning 200 / 404 / 403 / 301 / timeout maps to opens / not_found / unverified, and to the four display labels | pass |
| Similar past search | a same-meaning term is suggested and an unrelated one is not; the embedding has 384 numbers | pass |

The similar-search and saved-pages tests run only where the local embedding model and the saved result pages are present; the suite skips them elsewhere. All 32 tests pass on the development machine.

A few trade-offs and why:

- **Vue with no build step**: a course project runs locally, so vendored libraries plus native ES modules remove the Node build chain, and a reviewer can just open it and run it.
- **Chrome-copy for Google/Yahoo**: these two are sensitive to headless automation, so copying the HTML from real Chrome is the most robust; the cost is occupying the keyboard and mouse, which is why the Progress page warns.
- **Centralized parameters**: all tunable parameters (engine order, the RRF `k`, 50 results per engine) live in `config.toml`; API keys and the database connection string in `.env`.

---

## 9. Limitations

This section collects the project's scope boundaries and known limitations, each stated once.

- **In the combined ranking, Bing/Yahoo/DuckDuckGo overlap heavily** (§6.5 quantifies: Yahoo-DuckDuckGo site Jaccard 0.92), which amounts to near "duplicate votes" and pushes a URL that all three found higher in RRF. Google's differentiated results may in turn be pushed down.
- **Consensus is not correctness, and the judge is also a contestant**: the comparison and summary are done by Claude Sonnet 5.5, which is itself one of the four answering AIs, so it is both judge and contestant; anonymizing the claims only reduces this bias, it cannot remove it. Besides, ChatGPT and Copilot are both based on OpenAI models and so naturally tend to agree. And the four AIs can be wrong together.
- **A citation's not found / not in results does not mean fabricated**: it may be a paywall, anti-scraping, or a moved page. A Gemini web URL may come from its memory rather than a real retrieval, as noted in the interface.
- **One Internet search takes about 10 minutes, of which Chrome takes about 7-8**, during which the user must not touch the computer. This is the cost of reliably scraping Google/Yahoo, and it also fits the "low-frequency, attended" principle (search engines block high-frequency scraping from a single IP).
- **Built by one person within a course timeline**: the scraping rules depend on each engine's current page structure, and need maintenance when a page changes substantially.

---

## 10. Future work

- Deploy the system to the cloud to support multiple users.
- Switch automatically to the Chrome-copy method when an engine is blocked.
- Add more AIs; and do a second-stage analysis by scraping the body text of the cleaned source URLs (a reasonable next step: real content scraping should happen after ad removal and de-duplication, targeting the original sources, to keep request volume to the search engines low).
- Add retry and manual review for the unverified items in the citation check.

---

## 11. Conclusion

This project delivers a working Data Ingestion Engine plus a web GUI: given one search term, it automatically collects results from four search engines and four AI assistants, cleans them through ETL, stores them in the 16 tables of SQL Server, and displays them in a search-engine-style page. It meets all the hard requirements (at least 50 ad-free, de-duplicated URLs, an AI summary with links, and a complete database record, see §13), and adds six creative features on top.

There are two core findings, both backed by data. **On the Internet side**: the four engines are not equivalent. Google provides the most unique results (39 unique in search 8) and barely overlaps with the other three (Jaccard 0.09-0.11, Figure 17), while Bing, Yahoo and DuckDuckGo overlap heavily and act like "duplicate votes"; Bing also carries the most ads (22%). **On the AI side**: most of the sources the four AIs give are not in the search engines' top results, and some (Gemini) will not even open (Figure 15), which means "the links an AI gives" need checking rather than being taken at face value; and their answers are mostly only "partly aligned", with true consensus or conflict both rare (Figure 13).

All of this rests on one consistent engineering stance: raw data is only ever stored, never modified, and the ranking, consensus and citation labels are all computed from the raw data at display time (§3.2), so a change to any criterion updates every past search immediately, with no backfill.

**Ethical considerations.** This system is built for academic research and source comparison. It keeps requests to the search engines low and attended: one search at a time (the `ux_one_running` lock), with Google and Yahoo driven in the user's own Chrome, which matches the brief's warning that engines block high-volume scraping from a single IP. It does not bypass CAPTCHAs, logins or other human checks. Any later content scraping (§10) targets the original source pages, after ad removal and de-duplication, never the search engines. Collected results keep their original source URL and title. The screenshots and page HTML under `data/` and `output/` can carry the user's IP and location, so they are kept out of version control and are never published.

**AI-assistance disclosure.** This project was built with the help of an AI coding assistant (Claude Code) for part of the implementation and for drafting and revising this report. The author designed the system, ran every search, and verified the results and the final text. Inside the system, Claude Sonnet 5.5 writes the summary and the claim analysis and is also one of the four answering AIs; that "the judge is also a contestant" overlap is discussed in §9.

---

## 12. References

- Cormack, G. V., Clarke, C. L. A., & Büttcher, S. (2009). Reciprocal Rank Fusion outperforms Condorcet and individual Rank Learning Methods. SIGIR 2009. The RRF algorithm used for the combined ranking (§6.1).
- BAAI `bge-small-en-v1.5` sentence-embedding model, called through the `fastembed` library. The 384-dimensional embedding used for similar past searches (§6.2).
- Jaccard, P. (1912). The distribution of the flora in the alpine zone. New Phytologist. The Jaccard similarity used for engine overlap (§6.5).
- DSE I2400 "Advanced Web Scraping" course project outline (the spec). Task requirements and grading criteria.
- Tools and frameworks: Playwright, Flask, Vue 3, Bootstrap 5, SQL Server 2025, pyodbc.

---

## 13. Mapping to spec steps 1-20

The table below shows that the ETL part (spec steps 1-20) is fully covered. The spec's internal cross-references are off in places, so this maps by **content**.

| step | spec requirement | how this project does it | where |
|---|---|---|---|
| 1 | create the database | `DE_WEB_SEARCH` (SQL Server, an equivalent the spec allows) | §3 |
| 2 | create tables: terms / runs / raw / clean / AI / summaries | 16 tables | §3, Figure 4 |
| 3-4 | term has at least 4-5 meaningful words | counted live on input (minimum 5 enforced), fillers and AND/OR/NOT not counted | §6.2, Figure 10 |
| 5 | persist the search terms | `search_term` table | §3 |
| 6 | Python search script taking a term | `search_fusion.run` | §4 |
| 7 | screenshot + extract result URLs | each page's screenshot saved in `page_capture`; full URL parsed directly (in place of OCR) | §4.1 |
| 8 | save the raw URL list | `raw_result` | §4.3 |
| 9 | strip ads | flagged `is_ad` and excluded | §4.2 |
| 10 | de-duplicate | canonical url_key | §4.2 |
| 11 | save the ad-free, de-duplicated list | `clean_url` + `clean_url_source` | §4.3 |
| 12-14 | extend to Bing / Yahoo / DuckDuckGo and append | four engines, results merged into the same clean table | §4, Figure 9 |
| 15 | one script loops over all engines | `run` loops over the four engines automatically | §4.4, Figure 2b |
| 16 | switch to AIs: Gemini / Copilot / ChatGPT / Claude | four AIs (Copilot replaced by Azure OpenAI) | §5, Figure 3 |
| 17 | save each AI output | `ai_answer` | §5 |
| 18-19 | summarize with a summarization engine | Claude Sonnet 5.5 produces the overall + per-answer summaries | §5, Figure 7 |
| 20 | save the summaries | `summary` + `answer_summary` | §5 |
