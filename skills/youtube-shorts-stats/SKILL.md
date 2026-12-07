---
name: youtube-shorts-stats
description: >-
  Use when you need searches, counts (views, likes, comments, duration), channel cadence or an analysis card of YouTube
  Shorts, to study viral content: run the existing script instead of calling the API by hand.
---
# YouTube Shorts: search, counts and video card

Script: `yt_shorts.py` (standard library only). Credentials: set `YOUTUBE_DATA_KEY` (or `YOUTUBE_DATA_KEY_FILE`).
**Never print the key.**

## Commands
- Search: `python3 yt_shorts.py search "<query>" --max 25 --region US --lang en --order viewCount --csv out.csv`
- Counts for known videos: `python3 yt_shorts.py stats <id_or_url> [...] --csv out.csv` (accepts ids and shorts/, youtu.be/, watch?v= links)
- Systematic card: `python3 yt_shorts.py card <id_or_url> --out card.md`, then fill in the empty fields by hand or with a
  video-watching tool: text and visual hook at 0-2 s, scenes, on-screen text, audio, CTA, loop, format, observed vs inferred, limits.
- Channel cadence: `python3 yt_shorts.py cadence <UC...channel id>`

## Caveats
- `videoDuration=short` includes videos up to 4 minutes: for Shorts keep only those with duration <= 60 s.
- `--lang` does not exclude other languages: discard out-of-language results by hand.
- Quota: search ~101 units, stats/card 1 unit per 50 ids; default limit 10,000/day.

## Typical flow
1. `search` with 3-5 queries from the niche, ordered by view count.
2. Filter to <= 60 s and the right language; take the top 3-5.
3. `card` for each, download with yt-dlp and analyse the video to complete the card.
4. Save the cards next to the report, with the date.
