#!/usr/bin/env python3
"""Merge the CSVs written by `yt_shorts.py search --csv`, drop IDs that were already analysed, and add channel
subscriber counts plus the views/subscribers ratio (channels.list, 1 quota unit per 50 channels).

Usage: yt_candidates.py OUTDIR [--min-view 20000] [--known DIR_OR_FILE ...]
  reads   OUTDIR/search/q*.csv
  "known" IDs = every 11-character video id found in file names and text/CSV content under the --known paths
  writes  OUTDIR/candidates.csv (ratio,id,views,subs,duration_s,date,channel,title,query,known)
  prints  the new candidates with at least --min-view views.
"""
import argparse
import csv
import glob
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "youtube-shorts-stats"))
import yt_shorts as Y  # noqa: E402

ID_RE = re.compile(r"(?:shorts/|v=|\b)([A-Za-z0-9_-]{11})\b")


def known_ids(paths, skip_dir):
    known = set()
    for base in paths:
        files = [base] if os.path.isfile(base) else glob.glob(os.path.join(base, "**", "*"), recursive=True)
        for f in files:
            if os.path.abspath(f).startswith(os.path.abspath(skip_dir)) or not os.path.isfile(f):
                continue
            known |= set(re.findall(r"[A-Za-z0-9_-]{11}", os.path.basename(f)))
            if f.endswith((".md", ".txt", ".tsv", ".csv")):
                with open(f, errors="ignore") as fh:
                    known |= set(ID_RE.findall(fh.read()))
    return known


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("outdir")
    ap.add_argument("--min-view", type=int, default=20000)
    ap.add_argument("--known", nargs="*", default=[], help="folders/files with already analysed videos")
    a = ap.parse_args(argv)
    known = known_ids(a.known, a.outdir)
    rows = {}
    for f in sorted(glob.glob(f"{a.outdir}/search/q*.csv")):
        with open(f, encoding="utf-8") as fh:
            for r in csv.DictReader(fh):
                vid = r["url"][-11:]
                rows.setdefault(vid, dict(r, query=os.path.basename(f)[:-4], known="1" if vid in known else ""))
    items = Y.videos(list(rows))
    channel_of = {it["id"]: it["snippet"]["channelId"] for it in items}
    channels = list(set(channel_of.values()))
    subs = {}
    for k in range(0, len(channels), 50):
        for c in Y.call("channels", part="statistics", id=",".join(channels[k:k + 50])).get("items", []):
            subs[c["id"]] = int(c["statistics"].get("subscriberCount", 0))
    out = sorted(((int(r["views"]) / max(subs.get(channel_of.get(i), 0), 1), i, int(r["views"]),
                   subs.get(channel_of.get(i), 0), r["duration_s"], r["date"], r["channel"], r["title"],
                   r["query"], r["known"]) for i, r in rows.items()), key=lambda x: -x[2])
    with open(f"{a.outdir}/candidates.csv", "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh)
        w.writerow(["ratio", "id", "views", "subs", "duration_s", "date", "channel", "title", "query", "known"])
        w.writerows(out)
    for o in out:
        if o[2] >= a.min_view and not o[9]:
            print(f"{o[1]} views={o[2]} subs={o[3]} ratio={o[0]:.1f} dur={o[4]}s {o[5]} {o[8]} | {o[6][:22]} | {o[7][:70]}")


if __name__ == "__main__":
    main()
