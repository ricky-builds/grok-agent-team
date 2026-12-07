---
name: modeling-kit
description: >-
  Use in modeling / viral-analysis rounds to build video cards (frames + metadata + channel cadence), first-3-second
  strips, a retroactive results table from the agents' CSVs, and to find new candidate videos, by running the existing
  scripts instead of redoing them by hand.
---
# Modeling kit

Everything is read-only, without cookies or logins. `yt-dlp` and `ffmpeg` are needed for the shell scripts.
Scripts import `../youtube-shorts-stats/yt_shorts.py`.

1. **Find and count Shorts**: `python3 ../youtube-shorts-stats/yt_shorts.py search "<query>" --order viewCount --after YYYY-MM-DD --max 25`
   then `stats <id...>`; channel cadence with `cadence UC...`. For several queries save each search with
   `--csv OUTDIR/search/qN.csv`, then `python3 yt_candidates.py OUTDIR --min-view 20000 --known notes/` (merges, drops
   already-analysed ids, adds subscribers and views/subscribers -> `OUTDIR/candidates.csv`).
2. **Systematic video card**: `./yt_card.sh OUTDIR ID [ID...]` (20 s pause, `PAUSE=n` to change it). Produces the mp4,
   info.json, `ID_0-3s.png` (hook), `ID_full.png` (whole video at 1 fps), `ID_meta.txt`, `ID_channel.txt`. Look at the PNGs and fill in:
   URL, duration, counts, hook 0-2 s text/visual, scenes, on-screen text, audio, CTA, loop, format, caption/hashtags, cadence;
   keep observed and inferred apart and state the limits (YouTube does not expose saves or shares).
3. **Opening diagnosis of our own videos**: `./strip03.sh OUTDIR video.mp4...` (first 3 s, 6 frames); `STRIP_FULL=1` for the whole video.
4. **Retroactive table**: `python3 retro_table.py --config retro_config.json --target 3.0` reads the real CSVs of the
   channels (video, pins, marketplace, books) and prints markdown with the verdict against the average-watch-time threshold.
   Missing numbers stay "-".

If a site or selector changes, fix the script and note the date in its docstring.

## Done list
- [ ] every figure has its source and reading date
- [ ] observed and inferred are separated and the limits are written down
- [ ] cards and tables are saved next to the report, with the date
