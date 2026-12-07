#!/usr/bin/env python3
"""Retroactive results table built from the agents' real CSV files (read-only).

Usage: retro_table.py --config retro_config.json [--target 3.0]

The config maps a channel name to a CSV file. The special channel "video" is a per-video tracking CSV with columns
  video,date,views,likes,note   where `note` may contain "avg watch 2.8 s" and "comments 4" (see retro_config.example.json);
the video duration comes from ffprobe when a matching .mp4 exists in `video_dir`.
All other channels are printed as they are, last rows included. Missing numbers stay missing ("-"), never estimated.
"""
import argparse
import csv
import glob
import json
import os
import re
import subprocess


def duration(video_dir, name):
    files = sorted(glob.glob(os.path.join(video_dir, f"{name}.mp4")))
    if not files:
        return None
    try:
        out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", files[0]],
                             capture_output=True, text=True).stdout
        return float(out)
    except ValueError:
        return None


def video_table(cfg, target):
    last = {}
    with open(cfg["video_csv"], encoding="utf-8") as f:
        for r in csv.DictReader(f):
            last[r["video"]] = r  # last reading per video wins
    lines = [f"### Video (last reading per video; average-watch-time threshold {target} s)",
             "| video | reading | views | likes | comments | avg watch s | duration s | % watched | verdict |",
             "|---|---|---|---|---|---|---|---|---|"]
    for v, r in sorted(last.items()):
        note = r.get("note", "")
        m = re.search(r"avg watch ([\d.,]+) s", note)
        avg = float(m.group(1).replace(",", ".")) if m else None
        c = re.search(r"comments (\d+)", note)
        d = duration(cfg.get("video_dir", "."), v)
        pct = f"{100 * avg / d:.0f}%" if avg and d else "-"
        verdict = "n/a" if avg is None else ("OK" if avg >= target else "below")
        if r.get("views") and int(r["views"]) < 50:
            verdict += " (sample too small)"
        lines.append(f"| {v} | {r['date'][:16]} | {r['views']} | {r['likes']} | {c.group(1) if c else '-'} | "
                     f"{avg if avg is not None else '-'} | {round(d, 1) if d else '-'} | {pct} | {verdict} |")
    return "\n".join(lines)


def plain_table(name, path):
    with open(path, encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    lines = [f"\n### {name} ({os.path.basename(path)}, {len(rows)} rows)"]
    if not rows:
        return "\n".join(lines)
    keys = [k for k in rows[0] if k != "note"]
    lines += ["| " + " | ".join(keys) + " |", "|" + "---|" * len(keys)]
    lines += ["| " + " | ".join((r[k] or "-") for k in keys) + " |" for r in rows]
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", required=True)
    ap.add_argument("--target", type=float, default=3.0)
    a = ap.parse_args(argv)
    with open(a.config, encoding="utf-8") as f:
        cfg = json.load(f)
    if cfg.get("video_csv"):
        print(video_table(cfg, a.target))
    for name, path in cfg.get("channels", {}).items():
        print(plain_table(name, path))


if __name__ == "__main__":
    main()
