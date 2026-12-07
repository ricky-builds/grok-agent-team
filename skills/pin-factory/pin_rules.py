#!/usr/bin/env python3
"""pin_rules.py - validate Pinterest pin files (.txt + .jpg) against a rule set.

A pin is a JPG plus a sidecar .txt with `Field: value` lines:
  Title, Description, Link, Board, Image  (required)   Alt text, Angle, Variant of, Proposed date, Note (optional)

CLI
  python3 pin_rules.py [DIR_OR_FILE ...] [--config config.json] [--only 68,70-72] [--strict] [--errors-only]
Errors (ERR): wrong image size/format, title length outside the configured range, too many hashtags, price or promo
  wording, board or link domain not allowed, restricted words on restricted domains, duplicate titles/descriptions,
  personal data matching the configured patterns, missing required fields, missing image.
Warnings (WARN): description not made of N sentences, the word "euro/euros" in the text, missing alt text,
  title not starting with the target keyword.
Library: from pin_rules import load_config, check_pin, load_txt, existing_texts
Exit code: 1 on any ERR (or any WARN with --strict).
"""
import argparse
import glob
import json
import os
import re
import sys
from urllib.parse import urlparse

HERE = os.path.dirname(os.path.abspath(__file__))
REQUIRED = ["Title", "Description", "Link", "Board", "Image"]
FIELD_ORDER = ["Title", "Description", "Link", "Board", "Image", "Alt text", "Angle", "Variant of",
               "Proposed date", "Note"]

DEFAULTS = {
    "pin_size": [1500, 2250], "title_min": 55, "title_max": 69, "max_hashtags": 3, "description_sentences": 3,
    "boards": [], "domains": [], "restricted_link_domains": {}, "personal_patterns": [],
    "price_patterns": [["[$€£]", "currency symbol"], ["\\bpric\\w*", "the word 'price'"],
                       ["\\b(sale|discount|coupon)\\b", "promo word"],
                       ["(?<!\\d)(?!100\\s*%)\\d{1,3}\\s*%", "percentage"]],
}


def load_config(path=None):
    cfg = dict(DEFAULTS)
    path = path or os.environ.get("PIN_CONFIG") or os.path.join(HERE, "config.json")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            cfg.update(json.load(f))
    return cfg


def load_txt(path):
    d = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            m = re.match(r"^([A-Za-z ]+?):\s?(.*)$", line.rstrip("\n"))
            if m and m.group(1) in FIELD_ORDER and m.group(1) not in d:
                d[m.group(1)] = m.group(2).strip()
    return d


def pin_txts(paths):
    out = []
    for p in paths:
        if os.path.isdir(p):
            out += sorted(glob.glob(os.path.join(p, "[0-9][0-9]*_*.txt")))
        elif p.endswith(".txt"):
            out.append(p)
    return out


def norm(s):
    return re.sub(r"\s+", " ", (s or "").strip().lower())


def existing_texts(pin_dir, exclude=()):
    """{normalised text: file} for titles and descriptions of every .txt in the folder."""
    seen = {}
    for f in pin_txts([pin_dir]):
        if os.path.basename(f) in exclude:
            continue
        d = load_txt(f)
        for k in ("Title", "Description"):
            if d.get(k):
                seen.setdefault(norm(d[k]), os.path.basename(f))
    return seen


def sentences(desc):
    body = re.sub(r"#\w+", "", desc).strip()
    return len(re.findall(r"[.!?…](\s|$)", body))


def check_pin(d, name="pin", cfg=None, image_path=None, keyword=None, seen=None, check_image=True):
    """d: dict with FIELD_ORDER keys. Returns a list of (level, message)."""
    cfg = cfg or load_config()
    iss = []

    def err(m):
        iss.append(("ERR", m))

    def warn(m):
        iss.append(("WARN", m))

    for k in REQUIRED:
        if not d.get(k):
            err(f"missing field: {k}")
    title, desc, link, board = d.get("Title", ""), d.get("Description", ""), d.get("Link", ""), d.get("Board", "")
    alt = d.get("Alt text", "")
    lo, hi = cfg["title_min"], cfg["title_max"]
    if title and not lo <= len(title) <= hi:
        err(f"title is {len(title)} characters (need {lo}-{hi}): \"{title}\"")
    if keyword and title and not norm(title).startswith(norm(keyword)):
        warn(f"title does not start with the keyword \"{keyword}\"")
    tags = re.findall(r"#\w+", desc)
    if len(tags) > cfg["max_hashtags"]:
        err(f"{len(tags)} hashtags (max {cfg['max_hashtags']})")
    n_sent = cfg["description_sentences"]
    if desc and sentences(desc) != n_sent:
        warn(f"description has {sentences(desc)} sentences (want {n_sent})")
    public = " ".join([title, desc, alt])
    for pat, label in cfg["price_patterns"]:
        m = re.search(pat, public, re.I)
        if m:
            err(f"possible price/promo in the text: {label} (\"{m.group(0)}\")")
    if re.search(r"\beuros?\b", public, re.I):
        warn('the word "euro" in the text: make sure it is not a price')
    if board and cfg["boards"] and board not in cfg["boards"]:
        err(f"board not allowed: \"{board}\"")
    if link:
        host = (urlparse(link).hostname or "").lower()
        if cfg["domains"] and not any(host == dm or host.endswith("." + dm) for dm in cfg["domains"]):
            err(f"link domain not allowed: {host or link}")
        for dom, words in cfg["restricted_link_domains"].items():
            if host == dom or host.endswith("." + dom):
                bad = sorted({m.group(0).lower() for w in words
                              for m in re.finditer(rf"\b{re.escape(w)}\w*", public, re.I)})
                if bad:
                    err(f"pin for {dom} contains restricted words: {', '.join(bad)}")
    for pat in cfg["personal_patterns"]:
        if re.search(pat, public, re.I):
            err("personal data in the text (anonymity rule)")
    if not alt:
        warn("alt text missing")
    if seen is not None:
        for k in ("Title", "Description"):
            v = norm(d.get(k))
            if v and v in seen and seen[v] != name:
                err(f"{k.lower()} duplicates {seen[v]}")
    img = image_path or d.get("Image")
    if check_image and img:
        if not os.path.exists(img):
            err(f"image missing: {img}")
        else:
            from PIL import Image
            with Image.open(img) as im:
                size, fmt = im.size, im.format
            if list(size) != list(cfg["pin_size"]):
                err(f"image is {size[0]}x{size[1]} (need {cfg['pin_size'][0]}x{cfg['pin_size'][1]})")
            if fmt != "JPEG":
                err(f"image is not a JPG ({fmt})")
    return iss


def wanted_numbers(spec):
    want = set()
    for part in spec.split(","):
        if "-" in part:
            x, y = part.split("-")
            want |= set(range(int(x), int(y) + 1))
        else:
            want.add(int(part))
    return want


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("paths", nargs="*", default=["pins"])
    ap.add_argument("--config")
    ap.add_argument("--only", help="pin numbers, e.g. 61,68-70")
    ap.add_argument("--strict", action="store_true", help="exit 1 on warnings too")
    ap.add_argument("--errors-only", action="store_true")
    a = ap.parse_args(argv)
    cfg = load_config(a.config)
    files = pin_txts(a.paths)
    if a.only:
        want = wanted_numbers(a.only)
        files = [f for f in files if int(re.match(r"(\d+)", os.path.basename(f)).group(1)) in want]
    # duplicate index over ALL files of the folders, not only the filtered ones
    idx = {}
    for f in dict.fromkeys(pin_txts([os.path.dirname(f) or "." for f in files])):
        d = load_txt(f)
        for k in ("Title", "Description"):
            if d.get(k):
                idx.setdefault(norm(d[k]), []).append(os.path.basename(f))
    n_err = n_warn = 0
    for f in files:
        d, name = load_txt(f), os.path.basename(f)
        img = d.get("Image") or f[:-4] + ".jpg"
        if not os.path.exists(img) and os.path.exists(f[:-4] + ".jpg"):
            img = f[:-4] + ".jpg"
        iss = check_pin(d, name, cfg, img)
        for k in ("Title", "Description"):
            others = [x for x in idx.get(norm(d.get(k)), []) if x != name]
            if others:
                iss.append(("ERR", f"{k.lower()} duplicates {', '.join(others)}"))
        if a.errors_only:
            iss = [i for i in iss if i[0] == "ERR"]
        for lv, m in iss:
            print(f"{lv:4} {name}: {m}")
        n_err += sum(1 for i in iss if i[0] == "ERR")
        n_warn += sum(1 for i in iss if i[0] == "WARN")
    print(f"\n{len(files)} pins checked · {n_err} errors · {n_warn} warnings")
    return 1 if n_err or (a.strict and n_warn) else 0


if __name__ == "__main__":
    sys.exit(main())
