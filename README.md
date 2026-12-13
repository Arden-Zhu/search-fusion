# Search Fusion

**A data ingestion engine and web GUI that runs one query against four search engines and four AI assistants, cleans and merges the results, and shows them side by side.**

Search Fusion is a course project for DSE I2400 (Advanced Web Scraping). Given one search term, it collects results from Google, Bing, Yahoo and DuckDuckGo and answers from Claude, ChatGPT, Gemini and Copilot, runs them through an Extract-Transform-Load (ETL) pipeline into SQL Server, and presents them in a search-engine-style web page.

## Features

**Internet search**

- Scrapes four engines, removes ads, and de-duplicates by a canonical URL key.
- Combines the four rankings into one with Reciprocal Rank Fusion (RRF).
- Engine contribution analysis: per-engine unique results, ad share, and pairwise Jaccard overlap.

**AI search**

- Asks four AI assistants the same prompt and stores each full answer.
- Builds a summary of the four answers, with links into each full answer.
- Consensus / disagreement: splits the answers into claims and marks each AI's stance, verifying that the quoted sentence really appears in the answer.
- Citation check: opens every cited source URL and classifies it against the Internet results (in results / not in results / not found / unverified).

**Both modes**

- Similar past searches via local embeddings, to avoid repeating a ~10-minute search.
- History with saved results, an append-only activity log, and one-click re-search.

## Screenshots

Internet results with combined ranking and per-engine source tags:

![Internet results](report/images/gui_internet_results.png)

AI results: a summary of the four assistants with links into each full answer:

![AI summary](report/images/gui_ai_summary.png)

## How it works

A Python ETL script scrapes the engines and queries the AIs, then writes to SQL Server; a Flask JSON API plus a Vue 3 front end reads from the same database. The web and the script communicate **only** through the database, so a search can run from the command line or be triggered from the page, and both see the same data. Rankings, consensus classes and citation labels are not stored; they are computed from the raw data at display time. See [`report/report_en.md`](report/report_en.md) for the full design, database schema, and data-backed findings.

## Requirements

- Windows 11
- Python 3.13 (a conda environment is provided)
- Microsoft SQL Server with ODBC Driver 18 (the database is named `DE_WEB_SEARCH`)
- Microsoft Edge (Playwright drives the installed Edge, so `playwright install` is not needed)
- Google Chrome (used to scrape Google and Yahoo; see the caveats below)
- API keys for Anthropic, OpenAI, Google Gemini, and Azure OpenAI (which stands in for Copilot)

## Setup

```powershell
# 1. Create and activate the conda environment
conda env create -f environment.yml
conda activate de-web-search

# 2. Install the package and dev tools
uv pip install -e ".[dev]"

# 3. Configure secrets: copy the example and fill it in
copy .env.example .env    # then edit .env (API keys + DB_CONNECTION)

# 4. Create the database and its tables (run once)
python -m search_fusion.db create
```

Tunable parameters (engine order, the RRF `k`, results per engine) live in `config.toml`. Secrets (API keys and the database connection string) live in `.env`, which is git-ignored.

> The embedding model for "similar past searches" lives in `data/models` (git-ignored). Without it the app runs fine; it simply makes no similar-search suggestions.

## Usage

Command line:

```powershell
# Run a full search (four engines and four AIs)
python -m search_fusion.run "childhood cancer immunotherapy success rate"

# Only one kind
python -m search_fusion.run "..." --engines none   # AI only
python -m search_fusion.run "..." --ais none        # Internet only

# Rebuild the summary, or re-check citations, for an existing search id
python -m search_fusion.summary 12
python -m search_fusion.citations 12
```

Web GUI:

```powershell
python -m search_fusion               # serves http://127.0.0.1:5000/ and opens Edge
python -m search_fusion --no-browser  # serve without opening a browser
```

A full search takes about 10 minutes, roughly 7 of them in Chrome.

## Testing

```powershell
python -m pytest
```

The tests run offline against saved pages and send no requests to search engines.

## Project structure

```
src/search_fusion/   ingestion engine (engines, clean, summary, citations, similar, ...) and web/ (Flask API + Vue)
sql/                 database schema
tests/               offline pytest suite
config.toml          tunable parameters
.env.example         template for API keys and the DB connection string
report/              the project report (report_en.md) and its figures
doc/                 design notes
```

## Caveats

- **Attended scraping.** A search that includes Google or Yahoo drives your own Chrome (screen, keyboard, clipboard) for several minutes. Start it only when you can leave the computer alone, and do not touch it until Google and Yahoo finish. Bing and DuckDuckGo run headless in Playwright and need no attention.
- **Low request volume.** Search engines block high-volume scraping from a single IP, so searches are meant to be run occasionally and attended.
- **Privacy.** `output/` and `data/` are git-ignored and may contain personal data (your IP and location from a results-page footer). Do not commit or share them.
- **Consensus is not correctness.** Agreement among the AIs does not make an answer right, and a citation marked "not found" is not proof of fabrication. The GUI states these caveats.

## Documentation

The full report, covering the system design, database schema, the six creative features, and the data-backed findings, is in [`report/report_en.md`](report/report_en.md) (English) and `report/report.md` (Chinese).

## License

No license yet. Add one (for example MIT) if you want to allow reuse of the code.
