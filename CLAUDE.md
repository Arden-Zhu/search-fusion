# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project status

The application is in `src/search_fusion/` on the branch `feature/search-fusion`; `experiments/` holds the earlier test scripts it was built from. Implemented: the database, the Internet search (four engines, raw results, ads and duplicates removed, combined rank), the AI search (four AIs), the summary with agreement and disagreement, the citation check, similar past searches, and the GUI (Flask JSON API in `web/`, Vue page in `web/static/`, no build step). A full search (all four engines and four AIs) takes about 10 minutes, about 7 of them in Chrome; it has been run from the GUI and from the command line.

The embedding model for similar past searches is in `data/models` (git-ignored, no download needed); without it there are simply no suggestions.

```powershell
uv pip install -e ".[dev]"                      # the package, and pytest
python -m search_fusion.db create               # the database DE_WEB_SEARCH and its tables, once
python -m pytest                                # offline tests; no requests to search engines
python -m search_fusion.run "search term"       # Internet and AI search; --engines none or --ais none for one kind
python -m search_fusion.summary 12              # make the summary of search 12 again
python -m search_fusion.citations 12            # check the URLs of search 12 that are not checked yet
python -m search_fusion                         # the GUI at http://127.0.0.1:5000/, opened in Edge; --no-browser to skip that
```

The presentation is in `presentation/`: `oral_script.md` (one `## Slide N` block per slide, which becomes the speaker notes), `data_flow.svg`, and `build_deck.js`, which writes `search_fusion.pptx`. Rebuild with `python presentation/make_images.py` (the GUI must be running; it only opens saved results) and then `node presentation/build_deck.js`; `presentation/render.ps1` exports the slides to PNG through PowerPoint for checking. pptxgenjs is read from the eisele_sers_ml project's `node_modules`, so nothing is installed here. Older decks are in `presentation/archive/`; planned deck changes are in `presentation/deck-todo.md`.

- Parameters are in `config.toml`; keys and the database connection string in `.env` (see `.env.example`).
- A run with Google or Yahoo drives the user's own Chrome (screen, keyboard, clipboard) for several minutes. Ask the user before starting one, and warn them not to touch the computer. Bing and DuckDuckGo run in their own Playwright window and need no keyboard.
- In PowerShell 5.1, double quotes inside a command-line argument get split; pass such terms from Git Bash.

Read these first:

- `doc/DSE I2400 PROJECT  OUTLINE.docx` (note the double space in the filename): the course spec.
- `doc/requirements-digest.md`: what the spec asks, our understanding of it, test results, and the features we plan to build. No decisions here.
- `doc/database-design.md` and `sql/schema.sql`: the 16 tables of `DE_WEB_SEARCH`. Pending table changes are in `doc/table-design-todo.md`.
- `doc/gui-design.md` and `doc/gui-layout.html`: the GUI (named Search Fusion), its pages and operations, and a clickable layout demo.
- `doc/decisions.md`: every decision with its reason and date, plus what is still pending. The only place to record a decision. Where it differs from the spec (for example SQL Server instead of MySQL/PostgreSQL, and no OCR), it wins.

These are in Chinese with tech terms, code and URLs kept in English. Keep them short: only what the spec says plus what the user explicitly approves, no requirement ID codes.

Pandoc is not installed. To read the spec, extract the text with Python (Python 3.13 from miniconda, a Windows build: pass Windows or relative paths, not `/c/...` Git Bash paths):

```bash
python -c "import zipfile,re;x=zipfile.ZipFile(r'doc/DSE I2400 PROJECT  OUTLINE.docx').read('word/document.xml').decode();[print(t) for p in re.findall(r'<w:p[ >].*?</w:p>',x,flags=re.S) if (t:=''.join(re.findall(r'<w:t[^>]*>([^<]*)</w:t>',p))).strip()]"
```

## What the project must deliver (DSE I2400, "Advanced Web Scraping")

Two parts: a Python **Data Ingestion Engine** (ETL) and a **web GUI** on top of it.

### Data Ingestion Engine (spec steps 1-20)

1. Database named `MY_CUSTOM_BOT` in MySQL or PostgreSQL.
2. Tables for: search terms, script run data, raw captured URLs, cleaned URLs, AI search outputs, summaries.
3. Search terms must have at least 4-5 *meaningful* words. Fillers, discourse markers, and Boolean operators (AND/OR/NOT) do not count toward the word count. The spec's example topic is childhood cancer (morbidity by ethnicity/race, early diagnosis methods, immunotherapy success rate, best hospitals in the USA / Europe, Asia, Latin countries).
4. (Rule for step 3, see above.)
5. Persist the search terms.
6. Python search script taking the search term as input. The spec's starting point is `webbrowser.open("http://google.com/search?q=" + term)`.
7. **Extract**: capture result URLs by (a) automated screenshot of the results page, then (b) OCR of the screenshots.
8. Save the raw URL list to the DB.
9. **Transform**: strip ad results.
10. De-duplicate URLs.
11. Save the ad-free, de-duplicated URL list to the DB.
12. Extend the search script to Bing, Yahoo, DuckDuckGo, etc.
13. Re-run search + capture for the new engines.
14. Append the new engines' URLs to the stored data.
15. Automate the whole ETL so one script **loops over search engines**.
16. Repeat the capture using AI assistants instead of search engines: Google Gemini, Microsoft Copilot, ChatGPT, Claude.
17. Save each AI output to the DB.
18. Summarize the AI outputs with a summarization engine (spec suggests Copilot, since CUNY has licenses).
19. (Licensing note for step 18.)
20. Save the summaries to the DB.

The spec's internal cross-references are off by one or more in places (e.g. "save the URL list generated by step 6" means the results extracted in step 7; "modify the script from step 3" means the search script of step 6). Interpret by content, not by the cited number.

### Web GUI

- Search-engine-style UI (aesthetic, modeled on common search engines and then improved).
- Two modes: **Internet search** and **AI search**. Both feed the user's term into the ingestion engine.
- Internet mode displays at least **50 URLs**.
- AI mode displays the **summary with embedded links** to each individual AI assistant's stored output.

## Design constraints from the spec's discussion topics

- Search engines block high-volume scraping from a single IP, so keep requests to them low and attended.
- Any actual content scraping should happen only *after* ad removal and de-duplication, and should target the original source URLs, not the search engines, to keep request volume minimal.

## Environment

Windows 11. Shells available are PowerShell and Git Bash; mind path style when calling Windows-native tools such as Python from Git Bash.

```powershell
conda env create -f environment.yml
conda activate de-web-search
uv pip install -e .
```

- `experiments/chrome_copy.py` drives the user's own Chrome (screen, keyboard, clipboard). Warn the user not to touch the computer before running it.
- `output/` is git-ignored and may contain personal data (IP address, location). Never share or publish it.
- `data/` (screenshots and HTML of each search) is git-ignored too, and Google's page footer in it shows the user's location. Never share or publish it.
