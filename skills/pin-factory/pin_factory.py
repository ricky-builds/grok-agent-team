#!/usr/bin/env python3
"""pin_factory.py - generate Pinterest pins (JPG 1500x2250, quality 95, plus a .txt sidecar) from a JSON spec.

CLI
  python3 pin_factory.py SPEC.json                 # validate, then write JPG + TXT (never overwrites)
  python3 pin_factory.py SPEC.json --check         # validation only, no files
  python3 pin_factory.py SPEC.json --out /tmp/x    # different output folder
  python3 pin_factory.py SPEC.json --only 2,3      # only some pin numbers
  python3 pin_factory.py SPEC.json --force         # allow overwriting (only when really intended)
  python3 pin_factory.py --layouts                 # list layouts and their fields

Built-in rules (shared with pin_rules.py): sources are only ever scaled down (upscaling is an error), no prices or
promo wording, title length range, max hashtags, allowed boards/domains, restricted words per domain, duplicate
titles/descriptions against every .txt already in the output folder.
Nothing is published by this tool.
"""
import argparse
import json
import os
import sys

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pin_rules as PR  # noqa: E402
from pdf_pages import page_image  # noqa: E402

W, H = 1500, 2250
PALETTE = {"SAGE": (62, 88, 76), "TERRA": (146, 74, 56), "NAVY": (30, 40, 72), "PLUM": (107, 69, 89),
           "SLATE": (52, 64, 80), "DARK": (24, 28, 34), "CREAM": (246, 241, 234), "INK": (36, 43, 51),
           "OCHRE": (209, 146, 46)}
CREAM, INK = PALETTE["CREAM"], PALETTE["INK"]
FONT_CANDIDATES = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/lato/Lato-Bold.ttf",
    "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
    "C:/Windows/Fonts/arialbd.ttf",
]


class SourceTooSmall(Exception):
    pass


def font(size):
    path = os.environ.get("PIN_FONT") or next((p for p in FONT_CANDIDATES if os.path.exists(p)), None)
    if path:
        return ImageFont.truetype(path, size)
    return ImageFont.load_default(size)  # Pillow >= 10.1 scalable fallback


def color(v, default=None):
    if v is None:
        return default
    if isinstance(v, str):
        if v.upper() in PALETTE:
            return PALETTE[v.upper()]
        v = v.lstrip("#")
        return tuple(int(v[i:i + 2], 16) for i in (0, 2, 4))
    return tuple(v)


def wrap(d, text, f, max_w):
    lines, cur = [], ""
    for word in text.split():
        trial = (cur + " " + word).strip()
        if d.textlength(trial, font=f) <= max_w or not cur:
            cur = trial
        else:
            lines.append(cur)
            cur = word
    return lines + ([cur] if cur else [])


def draw_centered(d, y, text, f, fill, max_w=W - 200, gap=1.18):
    """Draw wrapped, horizontally centred text starting at y; returns the y after the last line."""
    for line in wrap(d, text, f, max_w):
        d.text(((W - d.textlength(line, font=f)) / 2, y), line, font=f, fill=fill)
        y += int(f.size * gap)
    return y


def load_source(src, base_dir, dpi=300):
    """Return an RGB image from {"pdf": path, "page": n} or {"img": path}."""
    if "pdf" in src:
        return page_image(os.path.join(base_dir, src["pdf"]), int(src["page"]), dpi)
    with Image.open(os.path.join(base_dir, src["img"])) as im:
        return im.convert("RGB")


def scaled(img, scale, label):
    if scale > 1.0 + 1e-6:
        raise SourceTooSmall(f"{label}: would need upscaling x{scale:.2f}; use a larger source or a smaller panel")
    return img.resize((max(1, round(img.width * scale)), max(1, round(img.height * scale))), Image.LANCZOS)


def contain(img, w, h, label):
    return scaled(img, min(w / img.width, h / img.height), label)


def cover(img, w, h, label):
    im = scaled(img, max(w / img.width, h / img.height), label)
    x, y = (im.width - w) // 2, (im.height - h) // 2
    return im.crop((x, y, x + w, y + h))


# ---------------------------------------------------------------- layouts
def layout_band(p, base_dir):
    """Coloured headline band on top, framed source image below, optional footer line."""
    bg, fg = color(p.get("palette"), PALETTE["SAGE"]), color(p.get("text_color"), CREAM)
    im = Image.new("RGB", (W, H), CREAM)
    d = ImageDraw.Draw(im)
    top = 560
    d.rectangle((0, 0, W, top), fill=bg)
    y = 90
    if p.get("kicker"):
        y = draw_centered(d, y, p["kicker"].upper(), font(46), fg) + 20
    draw_centered(d, y, p["headline"], font(p.get("headline_size", 104)), fg)
    panel_w, panel_h = W - 200, H - top - 300
    src = contain(load_source(p["source"], base_dir), panel_w, panel_h, "source")
    px, py = (W - src.width) // 2, top + 90 + (panel_h - src.height) // 2
    d.rectangle((px - 12, py - 12, px + src.width + 12, py + src.height + 12), fill=(255, 255, 255), outline=bg, width=4)
    im.paste(src, (px, py))
    if p.get("footer"):
        draw_centered(d, H - 170, p["footer"], font(48), INK)
    return im


def layout_closeup(p, base_dir):
    """Full-bleed crop of the source with a caption bar at the bottom."""
    bg = color(p.get("palette"), PALETTE["INK"])
    src = cover(load_source(p["source"], base_dir), W, H, "source")
    im = src.copy()
    d = ImageDraw.Draw(im, "RGBA")
    bar = 420
    d.rectangle((0, H - bar, W, H), fill=bg + (235,))
    draw_centered(d, H - bar + 80, p["headline"], font(p.get("headline_size", 96)), CREAM, max_w=W - 240)
    return im


def layout_collage(p, base_dir):
    """Two or three sources stacked under a headline band."""
    bg = color(p.get("palette"), PALETTE["NAVY"])
    srcs = p["sources"]
    if not 2 <= len(srcs) <= 3:
        raise ValueError("collage needs 2 or 3 sources")
    im = Image.new("RGB", (W, H), CREAM)
    d = ImageDraw.Draw(im)
    top = 420
    d.rectangle((0, 0, W, top), fill=bg)
    draw_centered(d, 110, p["headline"], font(p.get("headline_size", 96)), CREAM)
    cell_h = (H - top - 80 - 40 * (len(srcs) + 1)) // len(srcs)
    y = top + 80
    for i, s in enumerate(srcs):
        tile = contain(load_source(s, base_dir), W - 240, cell_h, f"sources[{i}]")
        im.paste(tile, ((W - tile.width) // 2, y + (cell_h - tile.height) // 2))
        y += cell_h + 40
    return im


LAYOUTS = {"band": layout_band, "closeup": layout_closeup, "collage": layout_collage}
LAYOUT_FIELDS = {
    "band": "headline, [kicker], [footer], [palette], [headline_size], source{pdf,page|img}",
    "closeup": "headline, [palette], [headline_size], source{pdf,page|img}",
    "collage": "headline, [palette], [headline_size], sources[2-3]{pdf,page|img}",
}


# ---------------------------------------------------------------- spec handling
def merge(defaults, pin):
    out = {**defaults, **pin}
    out["txt"] = {**defaults.get("txt", {}), **pin.get("txt", {})}
    return out


def basename(p):
    return f"{int(p['number']):02d}_{p['slug']}"


def txt_fields(p, img_path):
    t = p["txt"]
    return {"Title": t.get("title", ""), "Description": t.get("description", ""), "Link": t.get("link", ""),
            "Board": t.get("board", ""), "Image": img_path, "Alt text": t.get("alt", ""),
            "Angle": t.get("angle", ""), "Proposed date": t.get("date", "")}


def txt_render(d):
    return "".join(f"{k}: {d[k]}\n" for k in PR.FIELD_ORDER if d.get(k))


def validate(spec, cfg, out, force, only=None):
    """Return (plans, n_errors, messages)."""
    seen = PR.existing_texts(out) if os.path.isdir(out) else {}
    batch, plans, msgs = {}, [], []
    n_err = 0
    for raw in spec["pins"]:
        p = merge(spec.get("defaults", {}), raw)
        if only and int(p["number"]) not in only:
            continue
        name = basename(p)
        img_path = os.path.join(out, name + ".jpg")
        d = txt_fields(p, img_path)
        iss = PR.check_pin(d, name + ".txt", cfg, check_image=False, keyword=p["txt"].get("keyword"), seen=seen)
        for k in ("Title", "Description"):
            v = PR.norm(d[k])
            if v in batch:
                iss.append(("ERR", f"{k.lower()} identical to {batch[v]} in the same spec"))
            batch[v] = name
        if p.get("layout") not in LAYOUTS:
            iss.append(("ERR", f"unknown layout: {p.get('layout')} (valid: {', '.join(LAYOUTS)})"))
        for f in (img_path, img_path[:-4] + ".txt"):
            if os.path.exists(f) and not force:
                iss.append(("ERR", f"{f} already exists (not overwriting; use another number or --out)"))
        msgs += [f"{lv:4} {name}: {m}" for lv, m in iss]
        n_err += sum(1 for i in iss if i[0] == "ERR")
        plans.append((p, d, img_path))
    return plans, n_err, msgs


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("spec", nargs="?")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--out")
    ap.add_argument("--only")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--layouts", action="store_true")
    ap.add_argument("--config")
    a = ap.parse_args(argv)
    if a.layouts:
        for k, v in LAYOUT_FIELDS.items():
            print(f"{k:8} {v}")
        return 0
    if not a.spec:
        ap.error("SPEC.json is required")
    with open(a.spec, encoding="utf-8") as f:
        spec = json.load(f)
    base_dir = os.path.dirname(os.path.abspath(a.spec))
    cfg = PR.load_config(a.config)
    out = a.out or os.path.join(base_dir, spec.get("defaults", {}).get("out_dir", "pins"))
    only = PR.wanted_numbers(a.only) if a.only else None
    plans, n_err, msgs = validate(spec, cfg, out, a.force, only)
    print("\n".join(msgs))
    if n_err:
        print(f"\n{n_err} errors: no files written.")
        return 1
    if a.check:
        print(f"{len(plans)} valid pins (check only).")
        return 0
    os.makedirs(out, exist_ok=True)
    for p, d, img_path in plans:
        try:
            im = LAYOUTS[p["layout"]](p, base_dir)
        except SourceTooSmall as e:
            print(f"ERR  {basename(p)}: {e}")
            return 1
        assert im.size == (W, H)
        im.convert("RGB").save(img_path, "JPEG", quality=95, subsampling=0, optimize=True)
        with open(img_path[:-4] + ".txt", "w", encoding="utf-8") as f:
            f.write(txt_render(d))
        post = [i for i in PR.check_pin(d, basename(p) + ".txt", cfg, check_image=True) if i[0] == "ERR"]
        for lv, m in post:
            print(f"{lv:4} {basename(p)}: {m}")
        print(f"OK   {img_path} {im.size} · title {len(d['Title'])} chars")
    return 0


if __name__ == "__main__":
    sys.exit(main())
