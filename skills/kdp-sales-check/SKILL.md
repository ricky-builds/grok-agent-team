---
name: kdp-sales-check
description: >-
  Use when someone asks whether there are new Amazon KDP sales or royalties, or before opening the KDP dashboard again,
  so the answer comes from the cache file if it is less than 24 hours old.
---
# KDP sales check

`kdp_sales_cache.py` keeps copies, royalties and the time of the last check in `reports/last_check.json` (and a readable
`.md`). Same principle as the rank checks: a figure is recorded with its time and source, and never estimated.
The tool never opens a browser and never touches KDP; the live reading is done by the agent (read-only).

## When asked about sales
1. `python3 kdp_sales_cache.py status`.
2. If the first line is `FRESH` (checked less than 24 hours ago) answer from it: month copies and royalty, Today and
   Yesterday if read, and the time of the check. Do not open KDP.
3. If it is `STALE` or `MISSING`, do a live read of KDP Reports (dashboard: Today, Yesterday, Month to date) and, if possible,
   download the month's royalty export. Then record it:
   ```
   python3 kdp_sales_cache.py record --source dashboard --month YYYY-MM --month-units N --month-royalty X \
       [--today-orders N --today-royalty X] [--yesterday-orders N --yesterday-royalty X] \
       --title ASIN:units:royalty[:name] --note "..."
   ```
4. The tool compares with the previous reading and prints `NEW SALES: ...` or says there are none. Answer only with
   verified numbers; a missing figure stays missing.

## From an export only
`python3 kdp_sales_cache.py from-export --file report.csv --month YYYY-MM` (CSV columns `asin,title,units,royalty`)
updates the cache using the **file's date**, not "now": an old export stays STALE. An orders report covers a range,
not the whole month: do not present it as the month total.

## Rules for a live check
- Read-only. Check whether the session is already active; never click "Sign out".
- Never write login codes, credentials or tax data in chat.
- Never invent sales. If KDP does not open, say so and leave the cache as it is.

## Done list
- [ ] `status` is FRESH, or the live reading was just recorded
- [ ] the time of the check is in the owner's time zone, with the source (dashboard or export)
- [ ] month copies and royalty match the dashboard or the month's royalty export
- [ ] the answer quotes the time of the check
