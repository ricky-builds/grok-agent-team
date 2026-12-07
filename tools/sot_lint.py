#!/usr/bin/env python3
"""sot_lint.py - lint a source-of-truth markdown file (see templates/source-of-truth.md).

Checks
  1. required sections are present;
  2. the "Last updated" line exists and is not older than --max-age-days;
  3. every table row in the dated sections ("Upcoming", "Promotions") has a date and a status;
  4. rows that are still "planned" but whose date is already in the past are reported as STALE (drift);
  5. no row contains a placeholder such as TODO/TBD/??? .
Usage: python3 sot_lint.py FILE.md [--today YYYY-MM-DD] [--max-age-days 7]
Exit code 1 when any problem is found. Read-only.
"""
import argparse
import datetime as dt
import re
import sys

REQUIRED = ["Upcoming releases", "Promotions", "Content calendar", "Change log"]
DATED = ("Upcoming releases", "Promotions", "Content calendar")
STATUSES = {"planned", "confirmed", "done", "cancelled", "moved"}


def sections(text):
    out, cur = {}, None
    for line in text.splitlines():
        m = re.match(r"^##\s+(.*?)\s*$", line)
        if m:
            cur = m.group(1)
            out[cur] = []
        elif cur is not None:
            out[cur].append(line)
    return out


def rows(lines):
    header, out = None, []
    for ln in lines:
        if not ln.lstrip().startswith("|"):
            continue
        cells = [c.strip() for c in ln.strip().strip("|").split("|")]
        if all(re.fullmatch(r":?-{2,}:?", c) for c in cells):
            continue
        if header is None:
            header = [c.lower() for c in cells]
            continue
        out.append(dict(zip(header, cells)))
    return out


def lint(text, today, max_age_days=7):
    problems = []
    secs = sections(text)
    for name in REQUIRED:
        if not any(k.lower().startswith(name.lower()) for k in secs):
            problems.append(f"missing section: {name}")
    m = re.search(r"Last updated:\s*(\d{4}-\d{2}-\d{2})", text)
    if not m:
        problems.append("missing 'Last updated: YYYY-MM-DD' line")
    elif (today - dt.date.fromisoformat(m.group(1))).days > max_age_days:
        problems.append(f"file not updated for {(today - dt.date.fromisoformat(m.group(1))).days} days (max {max_age_days})")
    for name, lines in secs.items():
        if not name.lower().startswith(tuple(d.lower() for d in DATED)):
            continue
        for r in rows(lines):
            label = r.get("item") or next(iter(r.values()), "?")
            date = r.get("date", "")
            status = r.get("status", "").lower()
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", date):
                problems.append(f"[{name}] '{label}': missing or malformed date '{date}'")
                continue
            if status not in STATUSES:
                problems.append(f"[{name}] '{label}': status '{status}' not in {sorted(STATUSES)}")
            if status == "planned" and dt.date.fromisoformat(date) < today:
                problems.append(f"[{name}] '{label}': STALE, still 'planned' but dated {date}")
            if re.search(r"\b(TODO|TBD)\b|\?\?\?", " ".join(r.values())):
                problems.append(f"[{name}] '{label}': contains a placeholder")
    return problems


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("file")
    ap.add_argument("--today", default=dt.date.today().isoformat())
    ap.add_argument("--max-age-days", type=int, default=7)
    a = ap.parse_args(argv)
    with open(a.file, encoding="utf-8") as f:
        problems = lint(f.read(), dt.date.fromisoformat(a.today), a.max_age_days)
    for p in problems:
        print("PROBLEM", p)
    print(f"{len(problems)} problems" if problems else "OK: source-of-truth file is consistent")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
