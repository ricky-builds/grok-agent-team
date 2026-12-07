#!/usr/bin/env python3
"""index_append.py - print (or, on request, append) an INDEX.md section built from a pin_factory spec.

CLI
  python3 index_append.py SPEC.json --heading "Pins 68-70" [--intro "Why: ..."]      # print only
  python3 index_append.py SPEC.json --heading "..." --index pins/INDEX.md --write    # append at the end of the index
Columns: Proposed date | File | Title | Angle | Board. Never rewrites the rest of the index.
"""
import argparse
import datetime
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from pin_factory import basename, merge  # noqa: E402


def section(spec, heading, intro=None):
    pins = [merge(spec.get("defaults", {}), p) for p in spec["pins"]]
    out = [f"\n## {heading} · added {datetime.date.today().isoformat()} · nothing published, the publisher decides\n"]
    if intro:
        out.append(intro + "\n")
    out += ["| Proposed date | File | Title | Angle | Board |", "|---|---|---|---|---|"]
    for p in pins:
        t = p["txt"]
        out.append(f"| {t.get('date', '')} | {basename(p)}.jpg | {t['title']} | {t.get('angle', '')} | {t['board']} |")
    return "\n".join(out) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("spec")
    ap.add_argument("--heading", required=True)
    ap.add_argument("--intro")
    ap.add_argument("--index", default="pins/INDEX.md")
    ap.add_argument("--write", action="store_true", help="really append the section to the index")
    a = ap.parse_args(argv)
    with open(a.spec, encoding="utf-8") as f:
        s = section(json.load(f), a.heading, a.intro)
    if a.write:
        with open(a.index, "a", encoding="utf-8") as f:
            f.write(s)
        print(f"Section appended to {a.index}")
    else:
        print(s)
    return 0


if __name__ == "__main__":
    sys.exit(main())
