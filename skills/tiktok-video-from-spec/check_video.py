#!/usr/bin/env python3
"""check_video.py - baseline pre-publication checks for a short vertical video + its caption (READ-ONLY).

Usage
  python3 check_video.py <id>                          # video_dir/<id>_*.mp4 + caption_dir/<id>.txt
  python3 check_video.py <id> --video X.mp4 --caption Y.txt [--cta marketplace|marketplace+store|books] [--loop]
  python3 check_video.py <id> --config checks.json

Checks: video exists · 1080x1920 · duration 10-60 s · audio (a track exists; the *_music version is not silent) ·
motion at frame 0 (frame 0 differs from the frame at 0.3 s) · caption exists and is ONE line · the call-to-action
matches the product · no forbidden patterns (e.g. personal names) · at least one hashtag.
--loop additionally requires that the last frame equals the first.
The expected CTA is derived from the "Product:" line of video_dir/<name>.txt (a books-store link -> books; a
marketplace link that also has a store link in listings.csv -> marketplace+store; otherwise marketplace). --cta forces it.
Exit code: 0 = all PASS, 1 = at least one FAIL, 2 = usage error.
"""
import argparse
import csv
import glob
import json
import os
import re
import subprocess
import sys

import numpy as np

W, H = 1080, 1920
DEFAULT_CONFIG = {
    "video_dir": "video", "caption_dir": "caption", "listings_csv": "listings.csv",
    "brand": "Demo Shop", "forbidden_patterns": [],
    "wheres": {"marketplace+store": "Marketplace and Store", "marketplace": "Marketplace", "books": "Books"},
    "books_domain": "example-books.com", "marketplace_domain": "example-marketplace.com",
}


class Checker:
    def __init__(self):
        self.results = []

    def rep(self, ok, what, detail=""):
        self.results.append(ok)
        print(f"{'PASS' if ok else 'FAIL'}  {what}" + (f"  - {detail}" if detail else ""))

    @staticmethod
    def info(msg):
        print(f"INFO  {msg}")


def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height:format=duration",
                          "-of", "json", path], capture_output=True, text=True).stdout
    return json.loads(out or "{}")


def mean_volume(path):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", path, "-vn", "-af", "volumedetect", "-f", "null", "-"],
                       capture_output=True, text=True).stderr
    m = re.search(r"mean_volume:\s*(-?[\d.]+|-inf) dB", r)
    return None if not m else (-999.0 if m.group(1) == "-inf" else float(m.group(1)))


def _gray_frame(args):
    raw = subprocess.run(["ffmpeg", "-v", "error", *args, "-vf", "scale=270:480", "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                         capture_output=True).stdout
    n = 270 * 480
    if len(raw) < n:
        return None
    k = len(raw) // n * n
    return np.frombuffer(raw[k - n:k], np.uint8).astype(np.float32)


def frame(path, t):
    return _gray_frame(["-ss", f"{t}", "-i", path, "-frames:v", "1"])


def last_frame(path):
    return _gray_frame(["-sseof", "-0.3", "-i", path])


def cta_regex(cfg):
    wheres = "|".join(re.escape(w) for w in sorted(cfg["wheres"].values(), key=len, reverse=True))
    return re.compile(rf"Search\s+(?:(?P<title>[^.\n]*?)\s+)?{re.escape(cfg['brand'])}\s+on\s+(?P<where>{wheres})\b", re.I)


def expected_cta(txt_path, cfg):
    if not txt_path or not os.path.exists(txt_path):
        return None, "no video .txt: CTA cannot be verified against the product"
    with open(txt_path, encoding="utf-8") as f:
        line = next((ln for ln in f.read().splitlines() if ln.startswith("Product")), "")
    if cfg["books_domain"] in line:
        return "books", "books link in the .txt"
    mk = re.search(rf"{re.escape(cfg['marketplace_domain'])}\S*", line)
    if mk and os.path.exists(cfg["listings_csv"]):
        with open(cfg["listings_csv"], encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                if row.get("link_marketplace") and row["link_marketplace"] in mk.group(0):
                    return ("marketplace+store" if row.get("link_store", "").strip() else "marketplace"), \
                        f"listings.csv ({row['slug']})"
    if mk:
        return "marketplace", "Product line of the .txt"
    return None, "no 'Product:' line in the .txt"


def run_checks(a, cfg, ck):
    vid = a.id
    path = a.video
    if not path:
        c = [p for p in sorted(glob.glob(os.path.join(cfg["video_dir"], f"{vid}_*.mp4"))) if not p.endswith("_music.mp4")]
        path = c[0] if c else None
        if len(c) > 1:
            ck.info(f"several videos for {vid}: using {os.path.basename(path)}")
    ok = bool(path and os.path.exists(path))
    ck.rep(ok, "video exists", path or f"no {cfg['video_dir']}/{vid}_*.mp4")
    music_path = path[:-4] + "_music.mp4" if path else None
    txt = a.txt or (path[:-4] + ".txt" if path else None)
    if ok:
        pr = probe(path)
        vs = [s for s in pr.get("streams", []) if s["codec_type"] == "video"]
        aus = [s for s in pr.get("streams", []) if s["codec_type"] == "audio"]
        wh = (vs[0].get("width"), vs[0].get("height")) if vs else None
        ck.rep(wh == (W, H), "resolution 1080x1920", f"{wh[0]}x{wh[1]}" if wh else "no video stream")
        dur = float(pr.get("format", {}).get("duration", 0))
        ck.rep(10 <= dur <= 60, "duration 10-60 s", f"{dur:.1f} s")
        # audio: the main file has a (silent) track, the sound is chosen in the app; the *_music version must play
        mv = mean_volume(music_path) if music_path and os.path.exists(music_path) else None
        main_mv = mean_volume(path) if aus else None
        if main_mv is not None and main_mv > -60:
            ck.rep(True, "audio", f"track in the video, mean volume {main_mv:.1f} dB")
        else:
            ck.rep(bool(aus) and mv is not None and mv > -60, "audio",
                   f"track in the video: {'yes (silent)' if aus else 'NO'}; music version: " +
                   (f"{mv:.1f} dB" if mv is not None and mv > -60 else ("silent" if mv is not None else "missing")))
        f0, f3 = frame(path, 0), frame(path, 0.3)
        if f0 is None or f3 is None:
            ck.rep(False, "motion at frame 0", "frames not readable")
        else:
            d = float(np.abs(f0 - f3).mean())
            ch = float((np.abs(f0 - f3) > 12).mean() * 100)
            ck.rep(d >= 1.0 or ch >= 2.0, "motion at frame 0 (0 s vs 0.3 s)", f"mean diff {d:.2f}, changed pixels {ch:.1f}%")
        fl = last_frame(path)
        if f0 is not None and fl is not None:
            dl = float(np.abs(f0 - fl).mean())
            cl = float((np.abs(f0 - fl) > 12).mean() * 100)
            if a.loop:
                ck.rep(dl < 1.0 and cl < 0.5, "loop: last frame = first frame", f"mean diff {dl:.2f}, different pixels {cl:.2f}%")
            else:
                ck.info(f"loop (optional): last vs first frame mean diff {dl:.2f}, different pixels {cl:.2f}%")
        elif a.loop:
            ck.rep(False, "loop: last frame = first frame", "frames not readable")
    else:
        for w in ("resolution 1080x1920", "duration 10-60 s", "audio", "motion at frame 0"):
            ck.rep(False, w, "video missing")

    cp = a.caption or os.path.join(cfg["caption_dir"], f"{vid}.txt")
    if not a.caption and not os.path.exists(cp):
        base = re.match(r"\d+", vid)
        alt = os.path.join(cfg["caption_dir"], f"{base.group(0)}.txt") if base else None
        if alt and os.path.exists(alt):
            ck.info(f"caption {vid}.txt missing: using {os.path.basename(alt)} (same content as the base video)")
            cp = alt
    if not os.path.exists(cp):
        ck.rep(False, "caption exists", cp)
        for w in ("caption is one line", "right CTA", "no forbidden pattern", "hashtags"):
            ck.rep(False, w, "caption missing")
        return
    ck.rep(True, "caption exists", cp)
    with open(cp, encoding="utf-8") as f:
        cap = f.read()
    lines = cap.strip().splitlines()
    ck.rep(len(lines) == 1 and lines[0].strip() != "", "caption is one line", f"{len(lines)} lines, {len(cap.strip())} characters")
    found = [(m.group("title"), m.group("where").lower()) for m in cta_regex(cfg).finditer(cap)]
    exp, why = (a.cta, "--cta") if a.cta else expected_cta(txt, cfg)
    where_to_key = {v.lower(): k for k, v in cfg["wheres"].items()}
    got = where_to_key[found[-1][1]] if found else None
    if not found:
        ck.rep(False, "right CTA", f"no 'Search ... {cfg['brand']} on {'/'.join(cfg['wheres'].values())}'")
    elif exp is None:
        ck.rep(True, "right CTA", f"found '{got}', product not determinable ({why})")
    else:
        ck.rep(got == exp, "right CTA", f"found '{got}', expected '{exp}' ({why})")
    low = cap.lower()
    bad = [p for p in cfg["forbidden_patterns"] if re.search(p, low)]
    ck.rep(not bad, "no forbidden pattern (e.g. personal names)", ", ".join(bad))
    tags = re.findall(r"(?<!\w)#\w+", cap)
    ck.rep(len(tags) >= 1, "hashtags", f"{len(tags)}: {' '.join(tags)}")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("id")
    ap.add_argument("--video")
    ap.add_argument("--caption")
    ap.add_argument("--txt")
    ap.add_argument("--cta", choices=sorted(DEFAULT_CONFIG["wheres"]))
    ap.add_argument("--loop", action="store_true", help="require last frame = first frame")
    ap.add_argument("--config")
    a = ap.parse_args(argv)
    cfg = dict(DEFAULT_CONFIG)
    if a.config:
        with open(a.config, encoding="utf-8") as f:
            cfg.update(json.load(f))
    print(f"== check_video {a.id} ==")
    ck = Checker()
    run_checks(a, cfg, ck)
    nf = ck.results.count(False)
    print(f"== {'ALL PASS' if nf == 0 else f'{nf} FAIL'} ({len(ck.results)} checks) ==")
    return 0 if nf == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
