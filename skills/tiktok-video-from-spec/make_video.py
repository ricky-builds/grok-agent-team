#!/usr/bin/env python3
"""make_video.py - render a vertical short-form video (1080x1920, 30 fps) from a JSON spec, using real PDF pages
animated in code. No generative imagery.

Typical structure (the rule from the analysis agent: MOTION ALREADY AT FRAME 0):
  1) "falling": real pages of a PDF fall onto a pile; a full-opacity text hook is visible from frame 0
  2) 2-4 "page"/"image" scenes: a rasterised PDF page (or image) with a zoom that starts immediately and optional
     highlight boxes that glide from one box to the next
  3) optional "loop": a closing scene that returns exactly to frame 0 (pages fall again, same hook) so the video loops
Music is synthesised (a soft chord pad), so there is nothing to license. A silent track is always present.

Usage
  python3 make_video.py spec.json                 # render into ./video (refuses to overwrite)
  python3 make_video.py spec.json --out /tmp/x    # render elsewhere (tests)
  python3 make_video.py spec.json --preview       # only PNGs of key moments in ./preview_<name>/ (fast)
  python3 make_video.py spec.json --force         # overwrite an existing video (only when intended)
  python3 make_video.py spec.json --fps 10        # lower frame rate for quick tests
Spec: see example_spec.json. Total duration must be 13-25 s. Source folders are only ever read.
Requires: PyMuPDF, Pillow, numpy, ffmpeg.
"""
import argparse
import json
import math
import os
import random
import subprocess
import sys
import wave

import numpy as np
from PIL import Image, ImageDraw, ImageFont

try:
    import pymupdf as fitz
except ImportError:
    import fitz

W, H, FPS = 1080, 1920, 30
BG, INK, ACCENT = (246, 241, 234), (36, 43, 51), (146, 74, 56)
BW, BH = 900, 1150            # card box for page/image scenes
MIN_DUR, MAX_DUR = 13.0, 25.0
TR = 0.35                     # slide duration between two card scenes
FONTS = ["/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
         "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
         "/System/Library/Fonts/Supplemental/Arial Bold.ttf", "C:/Windows/Fonts/arialbd.ttf"]
BANNED = []  # words that must never appear in a spec (set in the spec's "banned" list or here)


def ease(t):
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


def ease_out(t):
    t = min(1.0, max(0.0, t))
    return 1 - (1 - t) ** 3


def lerp(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def font(size):
    path = os.environ.get("VIDEO_FONT") or next((p for p in FONTS if os.path.exists(p)), None)
    return ImageFont.truetype(path, size) if path else ImageFont.load_default(size)


def validate(spec):
    """Return (errors, total_duration)."""
    err = []
    for k in ("id", "name", "scenes"):
        if k not in spec:
            err.append(f"missing field '{k}'")
    sc = spec.get("scenes", [])
    if sc and sc[0].get("type") != "falling":
        err.append("the first scene must be 'falling' (motion from frame 0)")
    if sc and not sc[0].get("h"):
        err.append("the first scene needs the hook 'h' (full text from frame 0)")
    mid = [s for s in sc[1:] if s.get("type") in ("page", "image")]
    if not 2 <= len(mid) <= 4:
        err.append(f"need 2-4 page/image scenes after the opening (found {len(mid)})")
    total = sum(s.get("dur", 0) for s in sc) + (spec.get("loop", {}).get("dur", 0) if spec.get("loop") else 0)
    if not MIN_DUR <= total <= MAX_DUR:
        err.append(f"total duration {total:.1f} s outside {MIN_DUR:.0f}-{MAX_DUR:.0f} s")
    for s in sc:
        if s.get("type") not in ("falling", "page", "image"):
            err.append(f"unknown scene type: {s.get('type')}")
        for k in ("pdf", "img"):
            if s.get(k) and not os.path.exists(s[k]):
                err.append(f"file not found: {s[k]}")
    blob = json.dumps(spec, ensure_ascii=False).lower()
    for bad in list(BANNED) + [b.lower() for b in spec.get("banned", [])]:
        if bad.lower() in blob:
            err.append(f"banned text in spec: '{bad}'")
    return err, total


# ---------------------------------------------------------------- drawing helpers
def render_page(pdf, page, dpi):
    doc = fitz.open(pdf)
    pix = doc[page - 1].get_pixmap(dpi=dpi, alpha=False)
    im = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
    doc.close()
    return im, dpi / 72


def wrap(d, text, f, max_w):
    lines, cur = [], ""
    for word in text.split():
        t = (cur + " " + word).strip()
        if d.textlength(t, font=f) <= max_w or not cur:
            cur = t
        else:
            lines.append(cur)
            cur = word
    return lines + ([cur] if cur else [])


def draw_text_block(im, s, alpha=1.0):
    """kicker (small, accent), headline `h`, sub: centred in the top area. alpha<1 fades the block in."""
    layer = Image.new("RGBA", im.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    y, a = 110, int(255 * alpha)
    if s.get("kicker"):
        f = font(44)
        d.text(((W - d.textlength(s["kicker"].upper(), font=f)) / 2, y), s["kicker"].upper(), font=f, fill=ACCENT + (a,))
        y += 80
    f = font(s.get("hsize", 96))
    for line in wrap(d, s["h"], f, W - 140):
        d.text(((W - d.textlength(line, font=f)) / 2, y), line, font=f, fill=INK + (a,))
        y += int(f.size * 1.15)
    if s.get("sub"):
        f = font(48)
        y += 20
        for line in wrap(d, s["sub"], f, W - 200):
            d.text(((W - d.textlength(line, font=f)) / 2, y), line, font=f, fill=(90, 96, 104, a))
            y += 62
    base = im.convert("RGBA")
    base.alpha_composite(layer)
    im.paste(base.convert("RGB"))


def sprite(img, width, angle):
    r = width / img.width
    im = img.resize((width, round(img.height * r)), Image.LANCZOS).convert("RGBA")
    pad = Image.new("RGBA", (im.width + 12, im.height + 12), (0, 0, 0, 60))   # soft edge/shadow
    pad.paste(im, (6, 6))
    return pad.rotate(angle, expand=True, resample=Image.BICUBIC)


def build_falling(s, seed):
    rnd = random.Random(seed)
    sprites = []
    for p in s["pages"]:
        im, _ = render_page(s["pdf"], p, s.get("dpi", 110))
        sprites.append((sprite(im, s.get("width", 560), rnd.uniform(-5, 5)), rnd.uniform(-60, 60), rnd.uniform(-30, 30)))
    t0, gap, fall = s.get("t0", -0.40), s.get("gap", 0.12), s.get("fall", 0.28)
    rest_y = 1000

    def frame(lt, dur):
        fr = Image.new("RGB", (W, H), BG)
        for j, (sp, dx, dy) in enumerate(sprites):
            u = (lt - (t0 + j * gap)) / fall
            if u <= 0:
                continue
            e = ease_out(u)
            cy = -sp.height + (rest_y + dy + sp.height) * e      # centre of the page, from above the frame to the pile
            fr.paste(sp, (int(W / 2 + dx - sp.width / 2), int(cy - sp.height / 2)), sp)
        return fr
    return frame, None


def view(img, box, ow, oh):
    x0, y0, x1, y1 = (max(0, box[0]), max(0, box[1]), min(img.width, box[2]), min(img.height, box[3]))
    return img.crop((int(x0), int(y0), int(x1), int(y1))).resize((ow, oh), Image.LANCZOS)


def highlight(im, scale, boxes, lt, t0, per, width=10):
    """Accent rectangle that glides from one box (PDF points) to the next."""
    if not boxes or lt < t0:
        return im
    i = int(min(len(boxes) - 1, (lt - t0) // per))
    k = (lt - t0 - i * per) / 0.22
    a = boxes[i - 1] if i > 0 else boxes[0]
    e = ease_out(min(1, k)) if i > 0 else 1
    r = tuple(v * scale for v in lerp(a, boxes[i], e))
    ov = Image.new("RGBA", im.size, (0, 0, 0, 0))
    ImageDraw.Draw(ov).rounded_rectangle(r, int(6 * scale), fill=ACCENT + (40,), outline=ACCENT + (255,), width=width)
    b = im.convert("RGBA")
    b.alpha_composite(ov)
    return b.convert("RGB")


def build_page(s):
    if s["type"] == "page":
        im, scale = render_page(s["pdf"], s["page"], s.get("dpi", 190))
    else:
        im, scale = Image.open(s["img"]).convert("RGB"), 1.0
    base = tuple(v * scale for v in s["clip"]) if s.get("clip") else (0, 0, im.width, im.height)
    z0, z1 = s.get("zoom", [1.12, 1.0])
    zt = s.get("zoom_time", 0.45)
    boxes = s.get("highlights", [])
    h0, hper = s.get("hl_start", 0.1), s.get("hl_per", 0.6)

    def card(lt, dur):
        z = z1 + (z0 - z1) * (1 - ease_out(lt / zt))     # zoom that starts at once, then settles
        z *= 1 + 0.03 * (lt / dur)                        # slight "breathing" until the end of the scene
        cx, cy = (base[0] + base[2]) / 2, (base[1] + base[3]) / 2
        w, h = (base[2] - base[0]) / z, (base[3] - base[1]) / z
        src = highlight(im, scale, boxes, lt, h0, hper) if boxes else im
        asp = (base[2] - base[0]) / (base[3] - base[1])
        ow, oh = (BW, int(BW / asp)) if asp > BW / BH else (int(BH * asp), BH)
        return view(src, (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2), ow, oh)

    def frame(lt, dur):
        fr = Image.new("RGB", (W, H), BG)
        paste_card(fr, card(lt, dur))
        return fr
    return frame, card


def paste_card(fr, card, cx=W // 2, cy=1080):
    shadow = Image.new("RGBA", (card.width + 24, card.height + 24), (0, 0, 0, 40))
    fr.paste(shadow, (cx - card.width // 2 - 12, cy - card.height // 2 - 4), shadow)
    fr.paste(card, (cx - card.width // 2, cy - card.height // 2))


def build(spec):
    seed = spec.get("seed", 1)
    scenes = []
    for i, s in enumerate(spec["scenes"]):
        fr, card = build_falling(s, seed + i) if s["type"] == "falling" else build_page(s)
        scenes.append(dict(s, frame=fr, card=card))
    lp = spec.get("loop")
    if lp:  # closing scene: the same pages fall again; the last rendered frame is exactly frame 0 (perfect loop)
        hook, d = scenes[0], lp.get("dur", 1.4)
        scenes.append(dict(type="loop", dur=d, kicker=hook.get("kicker"), h=hook["h"], sub=hook.get("sub"),
                           hsize=hook.get("hsize", 96), frame=lambda lt, dur: hook["frame"](lt - dur + 1 / FPS, hook["dur"]),
                           card=None, textfix=True))
    return scenes


def frame_at(scenes, starts, t):
    i = max(k for k in range(len(scenes)) if starts[k] <= t + 1e-9)
    sc, lt = scenes[i], t - starts[i]
    prev = scenes[i - 1] if i > 0 else None
    if sc["card"] and prev is not None and prev["card"] and lt < TR:        # slide: page -> page
        fr = Image.new("RGB", (W, H), BG)
        e = ease(lt / TR)
        paste_card(fr, prev["card"](prev["dur"], prev["dur"]), W // 2 - int(e * 1100))
        paste_card(fr, sc["card"](lt, sc["dur"]), W // 2 + int((1 - e) * 1100))
    elif sc["card"] and prev is not None and lt < TR:                        # pile -> page: enters from the right
        fr = prev["frame"](prev["dur"], prev["dur"])
        paste_card(fr, sc["card"](lt, sc["dur"]), W // 2 + int((1 - ease_out(lt / TR)) * 1100))
    else:
        fr = sc["frame"](lt, sc["dur"])
    alpha = 1.0 if (i == 0 or sc.get("textfix") or lt >= 0.2) else ease(lt / 0.2)
    text = {k: v for k, v in sc.items() if k in ("kicker", "h", "sub", "hsize") and v}
    if "h" in text:
        draw_text_block(fr, text, alpha)
    return fr


def music(path, total, seed=1, sr=22050):
    """Soft synthesised chord pad (nothing to license)."""
    rnd = random.Random(seed)
    root = rnd.choice([196.0, 220.0, 246.9])
    t = np.arange(int(sr * total)) / sr
    sig = sum(np.sin(2 * math.pi * root * r * t) * a for r, a in ((1, 0.5), (1.25, 0.3), (1.5, 0.3), (2, 0.15)))
    sig *= (0.8 + 0.2 * np.sin(2 * math.pi * 0.25 * t)) * np.minimum(1, np.minimum(t / 0.5, (total - t) / 0.8)) * 0.35
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes((np.clip(sig, -1, 1) * 32767).astype("<i2").tobytes())


def main(argv=None):
    global FPS
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("spec")
    ap.add_argument("--out", default="video")
    ap.add_argument("--preview", action="store_true")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--write-caption", action="store_true", help="write caption/<id>.txt from the spec 'caption'")
    a = ap.parse_args(argv)
    FPS = a.fps
    with open(a.spec, encoding="utf-8") as f:
        spec = json.load(f)
    os.chdir(os.path.dirname(os.path.abspath(a.spec)))      # relative file paths in the spec are relative to it
    errors, total = validate(spec)
    if errors:
        print("Spec errors:\n- " + "\n- ".join(errors))
        return 1
    scenes = build(spec)
    starts, acc = [], 0.0
    for sc in scenes:
        starts.append(acc)
        acc += sc["dur"]
    name = spec["name"]
    if a.preview:
        d = f"preview_{name}"
        os.makedirs(d, exist_ok=True)
        times = sorted({0.0, 0.3} | {s + min(sc["dur"] - 1 / FPS, 1.2) for s, sc in zip(starts, scenes)} | {total - 1 / FPS})
        for t in times:
            frame_at(scenes, starts, t).save(f"{d}/t{t:05.2f}.png")
        print(f"previews in {d} ({len(times)} PNGs), duration {total:.1f} s")
        return 0
    os.makedirs(a.out, exist_ok=True)
    path = f"{a.out}/{name}.mp4"
    if os.path.exists(path) and not a.force:
        print(f"{path} already exists: use another 'name' or --force")
        return 1
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS),
           "-i", "-", "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
           "-c:v", "libx264", "-profile:v", "high", "-pix_fmt", "yuv420p", "-crf", "18", "-preset", "medium",
           "-c:a", "aac", "-b:a", "128k", "-shortest", "-movflags", "+faststart", "-t", f"{total:.2f}", path]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for fi in range(int(round(total * FPS))):
        p.stdin.write(frame_at(scenes, starts, fi / FPS).tobytes())
    p.stdin.close()
    p.wait()
    wav = f"{a.out}/{name}.wav"
    music(wav, total, seed=spec.get("seed", 1))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", path, "-i", wav, "-map", "0:v", "-map", "1:a",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart",
                    f"{a.out}/{name}_music.mp4"], check=True)
    os.remove(wav)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "0.8", "-i", path, "-frames:v", "1", "-q:v", "2",
                    f"{a.out}/{name}_thumb.jpg"], check=True)
    if a.write_caption and spec.get("caption"):
        os.makedirs("caption", exist_ok=True)
        cp = f"caption/{spec['id']}.txt"
        if os.path.exists(cp):
            print(f"caption {cp} already exists: not touching it")
        else:
            with open(cp, "w", encoding="utf-8") as f:
                f.write(" ".join(spec["caption"].split()) + "\n")
            print("caption written:", cp)
    print(f"OK {path} ({total:.1f} s) + _music.mp4 + _thumb.jpg")
    return 0


if __name__ == "__main__":
    sys.exit(main())
