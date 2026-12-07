---
name: tiktok-video-from-spec
description: >-
  Use when you need to create a vertical short video from real PDF pages (pages that fall from frame 0, a hook, 2-4
  text pages, a loop), or to check a video and its caption before queueing it on a scheduler.
---
# Short video from a spec + pre-publication check

Scripts: `make_video.py` (generator) and `check_video.py` (read-only checks). Example spec: `example_spec.json`.
Requires PyMuPDF, Pillow, numpy and ffmpeg.

## Try it
```
python3 ../pin-factory/examples/make_demo_pdf.py demo_planner.pdf     # git-ignored demo input
python3 make_video.py example_spec.json --out /tmp/video --fps 15
python3 check_video.py demo01 --video /tmp/video/demo01_weekly_planner.mp4 --caption caption/demo01.txt   # after --write-caption
```

## Steps
1. Copy the example spec to `specs/<id>.json`. Change `id`, `name`, the PDFs and pages, texts and durations (total 13-25 s).
   Scene 1 = `falling` with a hook (`h`) visible from frame 0; then 2-4 `page` or `image` scenes (`zoom`, `highlights`,
   `kicker`, `h`, `sub`, `dur`); `loop: {"dur": 1.5}` for a seamless loop. Texts and numbers only from the PDFs and the
   listings, never invented.
2. Preview: `python3 make_video.py specs/<id>.json --preview`, then look at the PNGs in `preview_<name>/` and fix texts and zoom.
3. Render: `python3 make_video.py specs/<id>.json` (output in `video/`: silent video, `_music` version, thumbnail).
   `--force` only to redo a video on purpose; `--out /tmp/x` for trials; `--fps 10` for a quick trial.
4. One-line caption with hashtags in `caption/<id>.txt` (or the `caption` field plus `--write-caption`). Add a
   `video/<name>.txt` with a `Product: <link>` line and a note that the video uses real pages animated in code.
5. Check: `python3 check_video.py <id> [--loop] [--config checks.json]`. Queue on the scheduler **only on ALL PASS**
   (exit 0); on a FAIL, fix and re-check. See `checks.example.json`.
6. Source folders are read-only. No faces, no undisclosed AI, no personal names or data of the owner, no brands that
   must not be promoted.

## What the checker verifies
1080x1920, duration 10-60 s, an audio track (and a non-silent music version), motion at frame 0, one-line caption,
the right call to action for the product, forbidden patterns (configurable, e.g. personal names), at least one hashtag,
and with `--loop` that the last frame equals the first.

## Done list
- [ ] preview PNGs were looked at
- [ ] `check_video.py` ends with ALL PASS
- [ ] the caption and the `Product:` line match the real listing
