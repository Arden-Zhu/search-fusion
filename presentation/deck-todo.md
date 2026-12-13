# Deck todo

Changes to make in `build_deck.js` and the pptx. Apply them only when Hao says so, then rebuild with
`node presentation/build_deck.js` (close PowerPoint first).

## Rebuild

- [x] Speaker notes from the latest `oral_script.md` (Hao's edits, and the slide 3 table order). (11-29)
- [x] Page numbers: Demo is 6 and Limitations is 7. (11-29)

## Slide 4: Enhanced extraction

- [x] Google and Yahoo box: remove the step "Take a long screenshot". Three steps are left. (11-29)
- [x] Bing and DuckDuckGo box: remove the step "Take a screenshot". Two steps are left. (11-29)
- [x] Remove the bottom line "Like a person: one term at a time, 10 to 20 seconds between pages, and the
  app stops at a CAPTCHA." (11-29)
- [x] Drop "Edge": "Open the page in a browser window that Playwright controls". (11-29)
- [x] The steps are 16 pt instead of 14 pt, to fill the space left by the removed steps. (11-29)

## Slide 5: Extra features

- [x] Combined ranking caption names the method in full: "All URLs in one list, ranked by Reciprocal Rank
  Fusion. Each URL shows its rank in every engine." (11-29)
- [x] Agreement and disagreement caption says what a claim is: "A claim is one fact from the answers. Each LLM
  gets a check or a cross for it. Click one to see the quote." (11-29)
- [x] Citation check caption starts with the words of the oral script: "Checks the URLs cited in the LLM
  answers: does each one open, and did the search engines find it too?" (11-29)

## Slides 8 and 9

- [x] Split "Backup: software architecture" into a "Backup" divider (slide 8) and "Software architecture"
  (slide 9). (11-29)

## Slide 7: Limitations

- [x] Item 3 heading: "Verified means only that the page opens" becomes "URL verification only checks that the
  page opens". (11-29)
- [x] Item 4: "If a search engine or the Gemini page changes its HTML, ..." becomes "If a search engine changes
  its HTML, the extraction must be updated." (11-29)
- [x] Item 3: remove "Some websites block the check: 4 of 16 here.", as in the oral script. (11-29)

## Slide 6: Demo

- [x] Remove step 5 "History", as in the oral script. Four steps are left. (11-29)

## The professor's slide list (email, 12-04)

He grades from the slides, the report and the code only; he will not see the GUI. His list: overall plan with
feature highlights; software flowchart (1-2 slides); ER model; Internet search GUI with the search term; its
output; the same two for AI search, where the AI output shows the file handles of each model's result
followed by the summary. The deck of 11-29 is in `archive/search_fusion_2026-11-29.pptx`.

- [x] New slide 2 "Overall plan and feature highlights": the plan (term, Internet search, AI search, database
  and GUI) and the five highlights. (12-04)
- [x] New slide 3 "Software flowchart" in the style of his sample: terminator, Yes / No diamonds (5 meaningful
  words, open saved results, 50 results or no new ones, at least 2 answers), process boxes, the GUI as a
  document. (12-04)
- [x] "Data flow" kept as the second flowchart slide (4); "Tables" renamed "ER model" (5). (12-04)
- [x] New slides 6 to 9: Internet search GUI, Internet search output, AI search GUI (with the prompt sent to
  each LLM), AI search output. Screenshots of search 9 from `make_images.py`, with numbered notes. (12-04)
- [x] GUI: "Full answer of each LLM" links above the summary, as he asks for the file handles first. (12-04)
- [x] "Enhanced extraction" (10) and "Extra features" (11) kept, with shorter oral scripts. (12-04)
- [x] "Limitations" (12), then the backup: divider (13), software architecture (14), Demo (15). (12-04)

## Changes of 12-06

- [x] Flowchart (3): no "At least 2 answers?" check; the AI search goes straight to the summary. (12-06)
- [x] One search GUI slide (6) instead of two: the search page with "children cancer" typed, both kinds of
  search checked, the similar and recent searches. The prompt for the LLMs is note 4. The AI search GUI
  slide is removed, so the slides after it move up by one: AI search output 8, Enhanced extraction 9, Extra
  features 10, Limitations 11, backup 12 to 14. (12-06)
- [x] A second AI output slide (9) "AI search output: agreement and citation check": the claims table with
  Gemini's quote, and the citation check table. Then Limitations (10). (12-06)
- [x] Backup divider (11) lists the four backup slides: Backup 1 Extra features (12), Backup 2 Enhanced
  extraction (13), Backup 3 Software architecture (14), Backup 4 Demo (15). Their scripts stay in the notes,
  not spoken. (12-06)
- [x] AI search output (8) also shows the summary of each answer: the top of the page (links, summary) on the
  left, the "Summary of each AI" cards on the right, three notes below. The disagreement is on slide 9 only.
  (12-06)

## Changes of 12-07

- [x] "AI" instead of "LLM" on the slides, in the oral script and in the notes ("4 AIs", "each AI", "the AI
  answers"), and in `data_flow.svg`. (12-07)
- [x] GUI label "Full answer of each AI" (was "LLM") in `app.js` and `doc/gui-design.md`; the screenshots are
  taken again with `make_images.py`, so slide 8 shows the new label. (12-07)
