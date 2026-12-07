#!/usr/bin/env bash
# Hook diagnosis: first 3 seconds of a video as a strip of 6 frames (fps=2).
# Usage:      strip03.sh OUTDIR video1.mp4 [video2.mp4 ...]   -> OUTDIR/<name>_0-3s.png
# Full video: STRIP_FULL=1 strip03.sh OUTDIR v.mp4            -> fps=1 over the whole video, 8-column tile
set -euo pipefail
out="$1"; shift; mkdir -p "$out"
for v in "$@"; do
  n=$(basename "${v%.*}")
  if [ -n "${STRIP_FULL:-}" ]; then
    d=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$v")
    rows=$(python3 -c "import math,sys;print(max(1,math.ceil(float(sys.argv[1])/8)))" "$d")
    ffmpeg -loglevel error -y -i "$v" -vf "fps=1,scale=180:-2,tile=8x${rows}" -frames:v 1 "$out/${n}_full.png"
    echo "$out/${n}_full.png (${d}s)"
  else
    ffmpeg -loglevel error -y -i "$v" -vf "fps=2,trim=0:3,scale=270:-2,tile=6x1" -frames:v 1 "$out/${n}_0-3s.png"
    echo "$out/${n}_0-3s.png"
  fi
done
