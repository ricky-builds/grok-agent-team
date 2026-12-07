#!/usr/bin/env bash
# Download a Short (no cookies), extract frames and channel cadence for the systematic video card.
# Usage: yt_card.sh OUTDIR ID [ID ...]      (20 s pause between videos; PAUSE=n to change it)
# Per ID it writes: yt_ID.mp4, yt_ID.info.json, ID_0-3s.png, ID_full.png, ID_meta.txt (title, duration, views,
#   likes, comments, date, channel, description, tags) and ID_channel.txt (channel Shorts: id|views|title)
#   plus a one-line summary (count, median views, how many >= 1M).
# Requires yt-dlp (override the binary with YT=/path/to/yt-dlp), ffmpeg, python3.
set -u
S=$(dirname "$(readlink -f "$0")")
YT=${YT:-yt-dlp}; out="$1"; shift; mkdir -p "$out"; cd "$out"
for id in "$@"; do
  echo "== $id"
  $YT -q --no-warnings "https://www.youtube.com/shorts/$id" -f "bv*[height<=720]+ba/b" --merge-output-format mp4 \
      --write-info-json -o "yt_%(id)s.%(ext)s" || { echo "DOWNLOAD FAILED $id"; sleep "${PAUSE:-20}"; continue; }
  STRIP_FULL= "$S/strip03.sh" . "yt_$id.mp4" >/dev/null; STRIP_FULL=1 "$S/strip03.sh" . "yt_$id.mp4" >/dev/null
  python3 - "$id" <<'PY'
import json, sys
i = sys.argv[1]
d = json.load(open(f"yt_{i}.info.json"))
keys = ["title", "duration", "view_count", "like_count", "comment_count", "upload_date", "channel", "channel_url",
        "channel_follower_count", "track", "artist", "width", "height"]
with open(f"{i}_meta.txt", "w") as f:
    for k in keys:
        f.write(f"{k}: {d.get(k)}\n")
    f.write("tags: " + ", ".join(d.get("tags") or []) + "\n")
    f.write("description:\n" + (d.get("description") or "") + "\n")
print(open(f"{i}_meta.txt").read()[:900])
open(f"{i}.chan", "w").write(d.get("channel_url") or "")
PY
  ch=$(cat "$id.chan"); sleep 5
  if [ -n "$ch" ]; then
    $YT -q --no-warnings --flat-playlist --print "%(id)s|%(view_count)s|%(title)s" "$ch/shorts" > "${id}_channel.txt" 2>/dev/null
    python3 - "${id}_channel.txt" <<'PY'
import statistics, sys
v = [int(l.split("|")[1]) for l in open(sys.argv[1]) if len(l.split("|")) > 1 and l.split("|")[1].isdigit()]
if v:
    print(f"CHANNEL: {len(v)} Shorts, median views {int(statistics.median(v))}, >=1M: {sum(x >= 1e6 for x in v)}")
else:
    print("CHANNEL: no data")
PY
  fi
  sleep "${PAUSE:-20}"
done
