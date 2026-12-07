#!/usr/bin/env python3
"""YouTube Shorts research helper (YouTube Data API v3, standard library only).

Usage
  yt_shorts.py search "<query>" [--max 25] [--region US] [--lang en] [--order viewCount|relevance|date]
                                [--after YYYY-MM-DD] [--csv out.csv]
  yt_shorts.py stats <id|url> [...] [--csv out.csv]
  yt_shorts.py card <id|url> [--out card.md]        # analysis sheet to fill in by hand / with a video-watching tool
  yt_shorts.py cadence <UC...channel id> [...]      # upload cadence of a channel over the last 30 days

Credentials: set the environment variable YOUTUBE_DATA_KEY, or put the key alone in a file whose path is in
YOUTUBE_DATA_KEY_FILE. The key is never printed.

Quota (default 10,000 units/day): search.list = 100 units; videos.list / channels.list = 1 unit per call of up to 50 ids.
"""
import argparse
import csv
import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone

API = "https://www.googleapis.com/youtube/v3/"


def data_key():
    k = os.environ.get("YOUTUBE_DATA_KEY")
    if not k and os.environ.get("YOUTUBE_DATA_KEY_FILE"):
        with open(os.environ["YOUTUBE_DATA_KEY_FILE"], encoding="utf-8") as f:
            k = f.read().strip()
    if not k:
        sys.exit("Set YOUTUBE_DATA_KEY (or YOUTUBE_DATA_KEY_FILE) first.")
    return k


def call(endpoint, **params):
    params["key"] = data_key()
    url = API + endpoint + "?" + urllib.parse.urlencode(params)
    try:
        with urllib.request.urlopen(url, timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        body = e.read().decode(errors="replace")
        sys.exit(f"API error {e.code} on {endpoint}: {body[:400]}")  # the key is not echoed in the body


def vid_id(s):
    m = re.search(r"(?:v=|shorts/|youtu\.be/|embed/)([A-Za-z0-9_-]{11})", s)
    return m.group(1) if m else s.strip()


def iso_duration(d):
    m = re.match(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", d or "")
    if not m:
        return None
    days, h, mi, s = (int(x or 0) for x in m.groups())
    return days * 86400 + h * 3600 + mi * 60 + s


def videos(ids):
    out = []
    for i in range(0, len(ids), 50):
        r = call("videos", part="statistics,contentDetails,snippet", id=",".join(ids[i:i + 50]))
        out += r.get("items", [])
    return out


def row(item):
    sn, st, cd = item["snippet"], item.get("statistics", {}), item["contentDetails"]
    views = int(st.get("viewCount", 0))
    likes = int(st["likeCount"]) if "likeCount" in st else None
    comments = int(st["commentCount"]) if "commentCount" in st else None
    return {"url": f"https://www.youtube.com/shorts/{item['id']}", "title": sn["title"],
            "channel": sn["channelTitle"], "date": sn["publishedAt"][:10],
            "duration_s": iso_duration(cd.get("duration")), "views": views, "likes": likes, "comments": comments,
            "like_view_pct": round(100 * likes / views, 2) if (likes is not None and views) else None}


def output(rows, csv_path):
    rows.sort(key=lambda r: r["views"], reverse=True)
    cols = list(rows[0].keys()) if rows else []
    print("| " + " | ".join(cols) + " |")
    print("|" + "---|" * len(cols))
    for r in rows:
        print("| " + " | ".join(str(r[c]).replace("|", "/") if r[c] is not None else "-" for c in cols) + " |")
    if csv_path and rows:
        with open(csv_path, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=cols)
            w.writeheader()
            w.writerows(rows)
        print(f"\nCSV: {csv_path}", file=sys.stderr)


def cmd_search(a):
    p = dict(part="id", q=a.query, type="video", videoDuration="short", maxResults=min(a.max, 50),
             order=a.order, regionCode=a.region, relevanceLanguage=a.lang)
    if a.after:
        p["publishedAfter"] = a.after + "T00:00:00Z"
    ids = [i["id"]["videoId"] for i in call("search", **p).get("items", [])]
    output([row(i) for i in videos(ids)], a.csv)
    units = 100 + max(1, -(-len(ids) // 50))
    print(f"\nEstimated quota: {units} units", file=sys.stderr)


def cmd_stats(a):
    output([row(i) for i in videos([vid_id(x) for x in a.ids])], a.csv)


CARD = """# Video card: {title}
_Generated {today} by yt_shorts.py (API data)_

## API data
- URL: {url}
- Channel: {channel} · Published: {date}
- Duration: {duration_s} s
- Views: {views} · Likes: {likes} · Comments: {comments} · Like/view: {like_view_pct}%
- Tags: {tags}
- Caption / description:
> {description}

## To fill in (observation)
- Text hook 0-2 s:
- Visual hook 0-2 s:
- Scenes (timestamp -> content):
  -
- On-screen text:
- Audio (voice / music / trend):
- CTA:
- Loop (yes/no, how):
- Format (POV, tutorial, flip-through, ASMR, before/after...):

## Observed vs. inferred
- Observed:
- Inferred:

## Limits
- (YouTube does not expose saves or shares; say what you could not see)
"""


def cmd_card(a):
    items = videos([vid_id(a.id)])
    if not items:
        sys.exit("Video not found")
    it = items[0]
    r = row(it)
    md = CARD.format(today=date.today(), tags=", ".join(it["snippet"].get("tags", [])) or "-",
                     description=(it["snippet"].get("description") or "-").replace("\n", "\n> "), **r)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(md)
        print(f"Card: {a.out}")
    else:
        print(md)


def cmd_cadence(a):
    """Last 50 uploads of a channel (uploads playlist UU..., 1 unit per 50 videos)."""
    for ch in a.channels:
        ch = ch.rstrip("/").split("/")[-1]
        r = call("playlistItems", part="contentDetails", playlistId="UU" + ch[2:], maxResults=50)
        ids = [i["contentDetails"]["videoId"] for i in r.get("items", [])]
        rows = [row(i) for i in videos(ids)]
        now = datetime.now(timezone.utc)
        last30 = [x for x in rows if datetime.fromisoformat(x["date"]).replace(tzinfo=timezone.utc) > now - timedelta(days=30)]
        shorts = [x for x in rows if (x["duration_s"] or 999) <= 62]
        v = sorted(x["views"] for x in shorts)
        median = v[len(v) // 2] if v else None
        print(f"{ch}: last {len(rows)} uploads; {len(last30)} in the last 30 days (~{len(last30) / 4.3:.1f}/week); "
              f"Shorts <=62 s: {len(shorts)}, median views {median}; "
              f"first {rows[-1]['date'] if rows else '-'} latest {max((x['date'] for x in rows), default='-')}")


def build_parser():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = ap.add_subparsers(dest="cmd", required=True)
    s = sp.add_parser("search")
    s.add_argument("query")
    s.add_argument("--max", type=int, default=25)
    s.add_argument("--region", default="US")
    s.add_argument("--lang", default="en")
    s.add_argument("--order", default="relevance", choices=["viewCount", "relevance", "date"])
    s.add_argument("--after", help="YYYY-MM-DD: only videos published after this date")
    s.add_argument("--csv")
    s.set_defaults(f=cmd_search)
    t = sp.add_parser("stats")
    t.add_argument("ids", nargs="+")
    t.add_argument("--csv")
    t.set_defaults(f=cmd_stats)
    c = sp.add_parser("card")
    c.add_argument("id")
    c.add_argument("--out")
    c.set_defaults(f=cmd_card)
    c = sp.add_parser("cadence")
    c.add_argument("channels", nargs="+")
    c.set_defaults(f=cmd_cadence)
    return ap


def main(argv=None):
    a = build_parser().parse_args(argv)
    a.f(a)


if __name__ == "__main__":
    main()
