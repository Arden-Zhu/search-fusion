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
