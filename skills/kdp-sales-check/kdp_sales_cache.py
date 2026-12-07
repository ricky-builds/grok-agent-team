#!/usr/bin/env python3
"""Freshness cache for KDP sales checks, so an agent answers "any new sales?" from a file instead of
re-opening the dashboard every time.

Principle: a figure is only recorded together with its time and source, and is never estimated.

Commands
  status                       Print FRESH/STALE and the cached figures (exit 0 = fresh, 1 = stale/missing)
  record  --source dashboard|export --month YYYY-MM --month-units N --month-royalty X
          [--today-orders N --today-royalty X] [--yesterday-orders N --yesterday-royalty X]
          [--title ASIN:units:royalty[:name]]... [--when ISO8601] [--note TEXT]
                               Store a new reading and report whether it contains NEW SALES vs. the previous one
  from-export --file report.csv --month YYYY-MM
                               Build a reading from a CSV export with columns asin,title,units,royalty

Cache location: --cache-dir (default ./reports). Files: last_check.json (source of truth) and last_check.md.
"""
import argparse
import csv
import datetime as dt
import json
import os
import sys
from zoneinfo import ZoneInfo

TZ = ZoneInfo(os.environ.get("AGENT_TZ", "Europe/Rome"))
FRESH_HOURS = 24.0


def now():
    return dt.datetime.now(TZ)


def cache_paths(cache_dir):
    return os.path.join(cache_dir, "last_check.json"), os.path.join(cache_dir, "last_check.md")


def load(cache_dir):
    path, _ = cache_paths(cache_dir)
    if not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def age_hours(reading, ref=None):
    ref = ref or now()
    when = dt.datetime.fromisoformat(reading["checked_at"])
    if when.tzinfo is None:
        when = when.replace(tzinfo=TZ)
    return (ref - when).total_seconds() / 3600


def is_fresh(reading, ref=None, limit=FRESH_HOURS):
    return reading is not None and 0 <= age_hours(reading, ref) < limit


def parse_title(s):
    parts = s.split(":", 3)
    if len(parts) < 3:
        raise ValueError(f"--title must be ASIN:units:royalty[:name], got {s!r}")
    return {"asin": parts[0], "units": int(parts[1]), "royalty": float(parts[2]),
            "name": parts[3] if len(parts) > 3 else ""}


def new_sales(prev, cur):
    """Return a list of human-readable differences if the current reading shows more units/royalty."""
    if prev is None or prev.get("month") != cur.get("month"):
        return []
    out = []
    du = cur["month_units"] - prev["month_units"]
    dr = round(cur["month_royalty"] - prev["month_royalty"], 2)
    if du > 0 or dr > 0:
        out.append(f"month: +{du} units, +{dr:.2f} royalty")
    pt = {t["asin"]: t for t in prev.get("titles", [])}
    for t in cur.get("titles", []):
        d = t["units"] - pt.get(t["asin"], {"units": 0})["units"]
        if d > 0:
            out.append(f"{t['asin']} {t.get('name', '')}: +{d} units".strip())
    return out


def render_md(r):
    lines = [f"# KDP sales check ({r['checked_at']})", f"Source: {r['source']}",
             f"Month {r['month']}: {r['month_units']} units, royalty {r['month_royalty']:.2f}"]
    for label, key in (("Today", "today"), ("Yesterday", "yesterday")):
        if r.get(f"{key}_orders") is not None:
            lines.append(f"{label}: {r[f'{key}_orders']} orders, royalty {r.get(f'{key}_royalty', 0):.2f}")
    if r.get("titles"):
        lines += ["", "| ASIN | Title | Units | Royalty |", "|---|---|---|---|"]
        lines += [f"| {t['asin']} | {t.get('name', '')} | {t['units']} | {t['royalty']:.2f} |" for t in r["titles"]]
    if r.get("note"):
        lines += ["", f"Note: {r['note']}"]
    return "\n".join(lines) + "\n"


def save(cache_dir, reading):
    os.makedirs(cache_dir, exist_ok=True)
    jp, mp = cache_paths(cache_dir)
    with open(jp, "w", encoding="utf-8") as f:
        json.dump(reading, f, indent=2)
    with open(mp, "w", encoding="utf-8") as f:
        f.write(render_md(reading))


def cmd_status(a):
    r = load(a.cache_dir)
    if r is None:
        print("MISSING: no cached check; do a live check and `record` it")
        return 1
    fresh = is_fresh(r)
    print(f"{'FRESH' if fresh else 'STALE'}: checked {age_hours(r):.1f} h ago ({r['checked_at']}, source {r['source']})")
    print(render_md(r))
    return 0 if fresh else 1


def cmd_record(a):
    when = a.when or now().isoformat(timespec="seconds")
    titles = [parse_title(t) for t in a.title]
    cur = {"checked_at": when, "source": a.source, "month": a.month, "month_units": a.month_units,
           "month_royalty": a.month_royalty, "titles": titles, "note": a.note or ""}
    for key in ("today", "yesterday"):
        for suffix in ("orders", "royalty"):
            v = getattr(a, f"{key}_{suffix}")
            if v is not None:
                cur[f"{key}_{suffix}"] = v
    diff = new_sales(load(a.cache_dir), cur)
    save(a.cache_dir, cur)
    print("NEW SALES: " + "; ".join(diff) if diff else "no new sales since the previous check")
    return 0


def cmd_from_export(a):
    units, royalty, titles = 0, 0.0, []
    with open(a.file, encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            u, ry = int(row["units"]), float(row["royalty"])
            units += u
            royalty += ry
            titles.append({"asin": row["asin"], "name": row.get("title", ""), "units": u, "royalty": ry})
    mtime = dt.datetime.fromtimestamp(os.path.getmtime(a.file), TZ).isoformat(timespec="seconds")
    cur = {"checked_at": mtime, "source": "export", "month": a.month, "month_units": units,
           "month_royalty": round(royalty, 2), "titles": titles,
           "note": "built from export file date, not from now; an old export stays STALE"}
    diff = new_sales(load(a.cache_dir), cur)
    save(a.cache_dir, cur)
    print("NEW SALES: " + "; ".join(diff) if diff else "no new sales since the previous check")
    return 0


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cache-dir", default=os.environ.get("KDP_CACHE_DIR", "./reports"))
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status").set_defaults(fn=cmd_status)
    r = sub.add_parser("record")
    r.add_argument("--source", required=True, choices=["dashboard", "export"])
    r.add_argument("--when")
    r.add_argument("--month", required=True)
    r.add_argument("--month-units", type=int, required=True)
    r.add_argument("--month-royalty", type=float, required=True)
    for k in ("today", "yesterday"):
        r.add_argument(f"--{k}-orders", type=int)
        r.add_argument(f"--{k}-royalty", type=float)
    r.add_argument("--title", action="append", default=[])
    r.add_argument("--note")
    r.set_defaults(fn=cmd_record)
    e = sub.add_parser("from-export")
    e.add_argument("--file", required=True)
    e.add_argument("--month", required=True)
    e.set_defaults(fn=cmd_from_export)
    return ap


def main(argv=None):
    a = build_parser().parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
