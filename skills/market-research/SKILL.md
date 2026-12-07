---
name: market-research
description: >-
  Use to read best-seller ranks (BSR), reviews or best-seller lists from Amazon, Google search suggestions and Google
  Trends values for a niche-research or periodic-monitoring task.
---
# Market research: Amazon rank, Google Suggest and Trends

Scripts in this folder. Python 3 with `requests`, `beautifulsoup4`, `lxml`, `pytrends`, `pandas` (see `requirements.txt`).
The Amazon parsers ship with the amazon.it page labels (`LOCALE` in `amazon_bsr.py`); adding a marketplace means adding
its domain and label regexes. Read-only; no logins.

1. **Rank of specific ASINs**: `python3 amazon_bsr.py ASIN [ASIN...] --append --history data/bsr_history.csv`. A BSR is a snapshot: the history
   file is what makes it useful.
2. **Best sellers of a category**: `python3 amazon_bestsellers.py <URL or node id> --top 50`. Add `--fill` only when
   ranks 31-50 are needed, because it is slower.
3. **Search queries**: `python3 google_suggest.py "seed" --az --lang en --country us`. Discard suggestions in other languages by hand.
4. **Trends**: `python3 gtrends.py "kw1" "kw2" --geo US --timeframe "today 3-m"`. With more than 5 keywords add
   `--bridge`, choosing a medium-volume keyword as the bridge. Use `--single` to see each keyword on its own scale.
5. **Competitor critical reviews**: `python3 amz_reviews.py OUTDIR ASIN... --max-star 3` (only the 8-10 featured reviews per page).
6. **Saving**: save results in a dated file, stating the reading date and the links.

## Rules
- Never invented numbers: a missing value stays missing. BSR is a snapshot and Trends values are relative: say so when you report them.
- Blocks (CAPTCHA, HTTP 429/503) are reported as blocks; the scripts leave the value empty and exit non-zero when everything is blocked.
- If a script breaks, fix it and note the change in the docstring.

## Done list
1. Every value has its reading date and source.
2. Blocks and missing data are declared.
3. The BSR history is updated.
4. The results file is saved with the date.
