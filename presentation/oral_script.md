# Search Fusion presentation - Oral script (slide by slide)

Spoken script, first person (Hao). Format rule: each slide starts at a line `## Slide N` and runs
to the next one. Plain prose, simple English, no em dashes.

The numbers come from search 9, the term `Childhood cancer morbidity rate "ethnicity or race"`.

`build_deck.js` puts each block into the speaker notes of its slide. This header and anything after
a `---` line are not put into the notes.

Demo cautions (not spoken):

- Before the talk: start the app (`python -m search_fusion`), wait until the home page shows, and
  keep Edge open on it.
- Type the demo term `Childhood cancer incidence rate by race and ethnicity`, but never press Enter
  or click Search: that starts a new 10-minute search with Chrome. Click the similar past search
  instead.
- If the demo fails, slides 2 and 5 show the same results.
- Slide 7 (Limitations): Hao named the first one; the other three were added by Claude for Hao to keep or delete.

---

## Slide 1: Cover

Hi, I am Hao Zhu. My project title is Search Fusion.

## Slide 2: Data flow

This is my data flow. It has three stages, extract, transform and load, and two pipelines that run at the same time. The numbers come from one real search.

In the Internet search, I take the first 50 results from each of the 4 search engines, ads included. I save these 200 raw results in raw_result, and never change them. Then I remove the ads and the duplicates, and load 106 unique URLs into clean_url.

In the AI search, I use API and browser to send the same question to 4 LLMs, and save the 4 answers.

Then I use Claude to write an overall summary and a short summary of each answer. It also lists 10 claims, with a quote from each answer that supports each claim or says the opposite.

"LLMs disagree on 1 of 10" means that for one claim, two LLMs say things that cannot both be true. For example, ChatGPT and Gemini name different groups with the highest cancer rate. 

Last, my app checks the 16 URLs that the LLMs cited. First, it compares them with clean_url from the Internet search. Only 2 of them are there. So the LLMs and the search engines mostly use different sources. Then it opens each URL. 12 of them open, so they are verified.

## Slide 3: Tables

My database has 16 tables in 4 groups.

The blue group is about searches. search_term saves each search term once, with an embedding to find similar past searches. search saves each run of a term. search_history logs every new search and every view of an old result. source lists the 4 search engines and the 4 LLMs. search_source saves the status of each source for one search. page_capture records the screenshot and the HTML file of each result page.

The green group is the Internet search. raw_result saves every result as it comes, with the ads marked. clean_url saves each unique URL of a search, after the ads and duplicates are removed. clean_url_source saves which engines found each URL.

The brown group is the AI search. ai_answer saves the full answer of each LLM. cited_url saves each URL that the LLMs cited, and the result of the URL check. answer_citation links each answer to the URLs.

The purple group is the summary. summary saves the overall summary of the 4 answers. answer_summary saves the short summary of each answer. claim saves the claims found in the answers. claim_position saves whether each LLM supports each claim, with the quote.

## Slide 4: Enhanced extraction

I enhanced the extraction. A search page shows a short address for each result, but the HTML has the full link. For example, Google shows this short address, and this is the full link in the HTML.

For Google and Yahoo, my app opens the result page in my own Chrome, like webbrowser.open. Then it selects all, copies the page, and reads the full links from the HTML on the clipboard. I do this because they blocked automated browsers.

For Bing and DuckDuckGo, my app opens the page in a browser window that Playwright controls, and reads the full links from the page's DOM. It needs no keyboard or clipboard, so I can use the computer while it runs.

## Slide 5: Extra features

Here are four extra features. 

First, similar past searches. When I type a term, saved terms with a similar meaning appear, and the different words are marked. I can open the saved results without a new search.

Second, combined ranking. The 106 URLs are in one list. The order comes from the ranks in all 4 engines, and each URL shows its rank in every engine.

Third, agreement and disagreement. Each claim has a check or a cross for every LLM. I can click it to see the quote.

Fourth, the citation check, for the URLs that the LLMs cited.

## Slide 6: Demo

Everything is saved in the database, so the webpage can show past searches without searching again.

On the home page, I type a term. It has 6 meaningful words, and a similar past search appears below. I click it, and the saved results open. There is no new search.

This is the Internet result: 106 URLs in one list, with the rank from each engine. I click Google to see only the Google results, in Google's order.

Now the AI tab. At the top is the summary, with links to the 4 full answers. Below it is the disagreement. I click Gemini's cross, and the quote appears. Then I click "Show in the full answer", and the sentence is marked in yellow.

At the bottom of the AI tab is the citation check for each LLM.

Last, the History page shows the saved searches, and every new search and view.

## Slide 7: Limitations

My app also has limits. First, Google and Yahoo need my own Chrome on the screen. For about 7 minutes, I cannot use the computer, and the app cannot run on a server.

Second, the comparison is made by an LLM, so it can miss a disagreement or get one wrong. The app checks that each quote is really in the answer, but not that the judgement is right.

Third, a verified URL only means that the page opens. It does not mean that the page supports the answer. And some websites block the check.

Fourth, if a search engine or the Gemini page changes its layout, I need to update the extraction.

## Slide 8: Backup, software architecture
