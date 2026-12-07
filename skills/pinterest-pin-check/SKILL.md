---
name: pinterest-pin-check
description: >-
  Use before publishing any Pinterest pin, or when choosing the next pin of the day, to run the automatic pre-publication
  gate on a prepared pin (image + .txt) against the published-pins log, the active-listings CSV and the calendar rules.
  Read-only; it never publishes.
---
# Pinterest pin check

Script: `check_pin.py` (Python 3 + Pillow). It reuses the content rules of `../pin-factory/pin_rules.py`.
Paths are parameters: `--pins-dir` (prepared pins), `--log` (published pins), `--listings` (active listings CSV),
`--rules` (calendar rules, see `rules.example.json`), `--config` (content rules). `--date YYYY-MM-DD` defaults to today.

1. Pins already out that day: `python3 check_pin.py --today-count [--date D]` (cap in the rules file).
2. Candidates for the day: `python3 check_pin.py --next [--date D] [--all]`. To plan tomorrow as if today's pin is out:
   `--assume <number>@<date>` (repeatable).
3. Before publishing the chosen pin: `python3 check_pin.py <number|path> --date D`. Publish only on `RESULT: PASS`
   (exit 0). Read every WARN and decide.
4. `--online` does a HEAD request to the link. Marketplaces often answer 403 to scripts: treat that as "check by
   hand", not as an error.
5. After publishing, add the row to the log (Date | Image | Title | Link | Board | Pin URL) with the **real Pin URL**;
   without it the script does not count the pin.

Checks: content rules (image size, title, hashtags, no prices/promo, allowed board and link domain, no personal data),
not already published (image name or title), link is an active listing (or an explicitly allowed extra link), calendar
rules (`not_before`, `not_after`, `only_on`, `avoid`, `planned`), daily cap, and product variety (not the same product
twice within N days).

To change the rules, edit `rules.json` (copy of `rules.example.json`). When new pins with date rules are added to
the index, add them to `date_rules`.

## Done list
- [ ] `--today-count` is below the cap for the day
- [ ] the chosen pin shows `RESULT: PASS` and every WARN was read
- [ ] the pin is published on the board named in its .txt
- [ ] the log row with the Pin URL exists, and re-running the check on that pin gives FAIL "already in the log"
