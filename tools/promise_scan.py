#!/usr/bin/env python3
"""promise_scan.py - find dated commitments in agent messages and show which ones are overdue or untracked.

Rule it supports: "every dated promise goes in a routine or a tracked task". Agents often write things like
"I'll upload the new batch by 18/12" in chat; if that sentence is not backed by a routine or a tracked task it can
silently expire. This scanner reads a message log, extracts such sentences, resolves their due date, and reports:
  overdue   - due date before --today and not marked as done
  upcoming  - due date today or later
  untracked - the promise cannot be matched with any line of the --tracked file (routines / task list)

Input (JSON Lines, one message per line):  {"agent": "Nina", "ts": "2026-12-01T10:30:00", "text": "..."}
Usage:
  python3 promise_scan.py messages.jsonl [--today 2026-12-07] [--tracked routines.md] [--done done.txt] [--agent Nina]
Read-only. Date formats understood: 18/12, 18/12/2026, "18 December", "December 18", weekday names, tomorrow, tonight.
"""
import argparse
import datetime as dt
import json
import re
import sys

MONTHS = {m: i + 1 for i, m in enumerate(
    ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"])}
WEEKDAYS = {d: i for i, d in enumerate(["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"])}
MONTH_RE = "|".join(MONTHS)
DAY_RE = "|".join(WEEKDAYS)
DATE_RE = (rf"(?P<dmy>\d{{1,2}}/\d{{1,2}}(?:/\d{{2,4}})?)|(?P<dm>\d{{1,2}}(?:st|nd|rd|th)?\s+(?:of\s+)?(?P<m1>{MONTH_RE}))"
           rf"|(?P<md>(?P<m2>{MONTH_RE})\s+(?P<d2>\d{{1,2}})(?:st|nd|rd|th)?)|(?P<wd>{DAY_RE})|(?P<rel>tomorrow|tonight|today)")
DATE_PLAIN = re.sub(r"\(\?P<\w+>", "(?:", DATE_RE)   # same pattern without group names, for embedding
VERBS = r"(?:send|upload|publish|post|prepare|deliver|update|finish|ship|launch|release|write|draft|report|share|set up)"
PROMISE = re.compile(
    rf"[^.!?\n]*\b(?:(?:by|before|until|due(?: on)?)\s+(?:the\s+)?(?:{DATE_PLAIN})"
    rf"|(?:I|we)(?:'ll| will| am going to|'m going to)\s+{VERBS}\b[^.!?\n]{{0,60}}?\b(?:on|by|before)?\s*(?:the\s+)?(?:{DATE_PLAIN}))"
    r"[^.!?\n]*", re.I)
DATE = re.compile(DATE_RE, re.I)


def resolve(text, ref):
    """Resolve the first date expression in `text` to a date, relative to message date `ref`. None if unclear."""
    m = DATE.search(text)
    if not m:
        return None
    try:
        if m.group("dmy"):
            parts = [int(x) for x in m.group("dmy").split("/")]
            day, month = parts[0], parts[1]
            year = (2000 + parts[2] if parts[2] < 100 else parts[2]) if len(parts) > 2 else ref.year
            d = dt.date(year, month, day)
        elif m.group("dm"):
            day = int(re.match(r"\d+", m.group("dm")).group(0))
            d = dt.date(ref.year, MONTHS[m.group("m1").lower()], day)
        elif m.group("md"):
            d = dt.date(ref.year, MONTHS[m.group("m2").lower()], int(m.group("d2")))
        elif m.group("wd"):
            delta = (WEEKDAYS[m.group("wd").lower()] - ref.weekday()) % 7 or 7
            return ref + dt.timedelta(days=delta)
        else:
            return ref + dt.timedelta(days=1 if m.group("rel").lower() == "tomorrow" else 0)
    except ValueError:
        return None
    if d < ref - dt.timedelta(days=180):   # written in December about "January 5": next year
        d = d.replace(year=d.year + 1)
    return d


def words(s):
    return {w for w in re.findall(r"[a-z]{4,}", s.lower())}


def is_tracked(sentence, tracked_text):
    if not tracked_text:
        return False
    w = words(sentence)
    return bool(w) and len(w & words(tracked_text)) / len(w) >= 0.5


def scan(messages, today, tracked_text="", done_text="", agent=None):
    out = []
    for msg in messages:
        if agent and msg.get("agent", "").lower() != agent.lower():
            continue
        ref = dt.datetime.fromisoformat(msg["ts"]).date()
        for m in PROMISE.finditer(msg["text"]):
            sentence = " ".join(m.group(0).split())[:220]
            due = resolve(sentence, ref)
            done = bool(done_text) and is_tracked(sentence, done_text)
            status = "unresolved" if due is None else ("done" if done else ("overdue" if due < today else "upcoming"))
            out.append({"agent": msg.get("agent", "?"), "said_on": ref.isoformat(), "due": due.isoformat() if due else "?",
                        "status": status, "tracked": is_tracked(sentence, tracked_text), "text": sentence})
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("messages")
    ap.add_argument("--today", default=dt.date.today().isoformat())
    ap.add_argument("--tracked", help="text/markdown file listing routines and tracked tasks")
    ap.add_argument("--done", help="text file with promises that were kept (one per line)")
    ap.add_argument("--agent")
    a = ap.parse_args(argv)
    today = dt.date.fromisoformat(a.today)
    with open(a.messages, encoding="utf-8") as f:
        msgs = [json.loads(line) for line in f if line.strip()]
    read = lambda p: open(p, encoding="utf-8").read() if p else ""  # noqa: E731
    rows = scan(msgs, today, read(a.tracked), read(a.done), a.agent)
    print("| agent | said on | due | status | tracked | promise |\n|---|---|---|---|---|---|")
    for r in sorted(rows, key=lambda r: (r["agent"], r["due"])):
        print(f"| {r['agent']} | {r['said_on']} | {r['due']} | {r['status']} | {'yes' if r['tracked'] else 'NO'} | {r['text']} |")
    bad = [r for r in rows if r["status"] == "overdue" or not r["tracked"]]
    print(f"\n{len(rows)} promises · {sum(1 for r in rows if r['status'] == 'overdue')} overdue · "
          f"{sum(1 for r in rows if not r['tracked'])} untracked")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
