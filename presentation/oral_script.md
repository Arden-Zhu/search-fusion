# Search Fusion presentation - Oral script (slide by slide)

Spoken script, first person (Hao). Format rule: each slide starts at a line `## Slide N` and runs
to the next one. Plain prose, simple English, no em dashes.

The numbers come from search 9, the term `Childhood cancer morbidity rate "ethnicity or race"`.

`build_deck.js` puts each block into the speaker notes of its slide. This header and anything after
a `---` line are not put into the notes.

Cautions (not spoken):

- Before the talk: start the app (`python -m search_fusion`), wait until the home page shows, and
  keep Edge open on it.
- Type the demo term `Childhood cancer incidence rate by race and ethnicity`, but never press Enter
  or click Search: that starts a new 10-minute search with Chrome. Click the similar past search
  instead.
- The live demo is in the backup (slide 15): only if there is time. Slides 6 to 9 show the same pages.
- Slide 10 (Limitations): Hao named the first one; the other three were added by Claude for Hao to keep or delete.

---

## Slide 1: Cover

Hi, I am Hao Zhu. My project title is Search Fusion.

## Slide 2: Overall plan and feature highlights

Here is my plan. One search term goes into two pipelines: the Internet and the AI search. Everything is saved in the database, and the web GUI shows new and past results. On the right are my five feature highlights.

## Slide 3: Software flowchart

This is the software flowchart. The term needs at least 5 meaningful words. If the same or a similar term was searched before, I can open the saved results.

Otherwise, the Internet search opens the result pages of each engine until it has 50 results, removes the ads and the duplicates, and ranks the URLs.

The AI search asks the 4 LLMs and writes the summary. Then it checks the cited URLs.

## Slide 4: Data flow

This is my data flow. Three stages, extract, transform and load. 

In the Internet search, take the first 50 results from each of the 4 search engines, ads included. Save the 200 raw results in raw_result. Then remove the ads and the duplicates, and load unique URLs into clean_url.

In the AI search, I use API and browser to send the same question to 4 LLMs, and save the answers. Then I write an overall summary and a short summary of each answer. It also lists 10 claims, with a quote from each answer that supports each claim or says the opposite. "LLMs disagree on 1 of 10" means that for one claim, two LLMs say things that cannot both be true. For example, ChatGPT and Gemini name different groups with the highest cancer rate. 

Last, my app checks the 16 URLs that the LLMs cited against the Internet search result and check whether they can be opened.

## Slide 5: ER model

The ER model has 16 entities in 4 groups.

The blue group is about searches. search_term saves each search term with an embedding to find similar past searches. search saves each run of a term. search_history logs every search activity. source lists the search engines and the LLMs. search_source saves the status of each source for one search. page_capture records the screenshot and the HTML file of each result page.

The green group is the Internet search. raw_result saves every result as it comes. clean_url saves each unique URL of a search, after the ads and duplicates are removed. clean_url_source saves which engines found each URL.

The brown group is the AI search. ai_answer saves the full answer of each LLM. cited_url saves each URL that the LLMs cited, and the result of the URL check. answer_citation links each answer to the URLs.

The purple group is the summary. summary saves the overall summary. answer_summary saves the short summary of each answer. claim saves the claims found in the answers. claim_position saves whether each LLM supports each claim, with the quote.

## Slide 6: Search GUI, Internet and AI search

This is the search page. I type the term, and it counts the meaningful words. From two words, similar past searches appear, and I can open their saved results. With both options checked, one click sends the term to the 4 search engines and the 4 LLMs.

## Slide 7: Internet search output

This is the Internet search output: 106 unique URLs from 200 raw results, ranked with Reciprocal Rank Fusion. The first 50 are shown, and each URL shows its rank in every engine.

## Slide 8: AI search output

This is the AI search output. At the top are the links to the full answer of each LLM. Below them is the summary of the 4 answers. Further down, each answer also has its own short summary.

## Slide 9: AI search output: agreement and citation check

Here the answers are compared. A claim is one fact from the answers. Each claim has a check or a cross for every LLM, and I can click it to see the quote. Below is the citation check of the URLs cited in the LLM answers.

## Slide 10: Limitations

Honest limits. First, Google and Yahoo need my own Chrome on the screen, so I cannot use the computer during the search, and the app cannot run on a server.

Second, the comparison is made by an LLM, so it can miss a disagreement or get one wrong. 

Third, URL verification only checks that the page opens. It does not mean that the page supports the answer. 

Fourth, if a search engine changes its layout, I need to update the extraction.

## Slide 11: Backup

## Slide 12: Backup 1: Extra features (not spoken)

Here are four extra features. First, similar past searches: saved terms with a similar meaning appear while I type, so I can open old results without a new search. Second, Reciprocal Rank Fusion ranks all URLs in one list. Third, each claim, one fact from the answers, has a check or a cross for every LLM. Last, the citation check of the URLs in the LLM answers.

## Slide 13: Backup 2: Enhanced extraction (not spoken)

I enhanced the extraction. A search page shows only a short address, but the HTML has the full link. For Google and Yahoo, my app copies the page from my own Chrome, because they blocked automated browsers. For Bing and DuckDuckGo, it reads the page with Playwright.

## Slide 14: Backup 3: Software architecture

## Slide 15: Backup 4: Demo (only if there is time)

Everything is saved in the database, so the webpage can show past searches without searching again.

On the home page, I type a term. It has 6 meaningful words, and a similar past search appears below. I click it, and the saved results open. There is no new search.

This is the Internet result: 106 URLs in one list, with the rank from each engine. I click Google to see only the Google results, in Google's order.

Now the AI tab. At the top is the summary, with links to the 4 full answers. Below it is the disagreement. I click Gemini's cross, and the quote appears. Then I click "Show in the full answer", and the sentence is marked in yellow.

At the bottom of the AI tab is the citation check for each LLM.
