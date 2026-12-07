#!/usr/bin/env python3
"""Baseline Amazon KDP preflight for a paperback (interior PDF + full cover PDF). Read-only.

Usage:
  python3 kdp_check.py --interior interior.pdf --cover cover.pdf --trim 6x9 --paper white --bleed no

Exit code: 0 = all OK (warnings do not block), 1 = at least one ERROR, 2 = invalid arguments/files.
Numbers come from the public KDP help pages "Paperback cover/manuscript templates" and
"Set trim size, bleed and margins". Re-check them when KDP changes its rules.

Requires: PyMuPDF, numpy, poppler-utils (pdffonts, pdfimages).
"""
import argparse
import os
import subprocess
import sys
import warnings

import numpy as np

warnings.filterwarnings("ignore")
try:
    import pymupdf as fitz
except ImportError:  # older PyMuPDF
    import fitz

TRIMS = {"8.5x11": (8.5, 11.0), "6x9": (6.0, 9.0), "A5": (5.83, 8.27), "5.83x8.27": (5.83, 8.27)}
SPINE_PER_PAGE = {"white": 0.002252, "cream": 0.0025}   # inches per page
COVER_BLEED = 0.125                # cover bleed, per side (in)
INT_BLEED_W, INT_BLEED_H = 0.125, 0.25   # interior with bleed: +0.125 in width, +0.25 in height
SIZE_TOL = 0.01                    # size tolerance (in)
SPINE_TEXT_MIN_PAGES = 80          # spine text only above 79 pages
SPINE_TEXT_CLEAR = 0.0625          # minimum clearance of spine text from the folds (in)
RENDER_DPI = 72                    # low-res render used for the ink-margin check
INK_LEVEL = 245                    # pixels darker than this count as ink (light antialiasing ignored)
INK_TOL_PX = 1                     # one pixel of tolerance for rounding/antialiasing
SPINE_DPI = 600                    # render spine text at this dpi to measure real glyph extents
SPINE_TOL = 2 / SPINE_DPI


def gutter_min(pages: int) -> float:
    """Minimum inside margin (in) required by KDP for a given page count."""
    for limit, gutter in ((150, 0.375), (300, 0.5), (500, 0.625), (700, 0.75)):
        if pages <= limit:
            return gutter
    return 0.875


class Report:
    def __init__(self):
        self.errors = 0
        self.warnings = 0

    def ok(self, name, msg):
        print(f"OK      | {name}: {msg}")

    def err(self, name, msg):
        self.errors += 1
        print(f"ERROR   | {name}: {msg}")

    def warn(self, name, msg):
        self.warnings += 1
        print(f"WARNING | {name}: {msg}")

    def check(self, cond, name, ok_msg, err_msg):
        (self.ok if cond else self.err)(name, ok_msg if cond else err_msg)


def fmt(x: float) -> str:
    return f"{x:.3f}"


def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)


def spine_ink_extent(page, words):
    """Horizontal extent (in) of the real ink of the spine words.

    PyMuPDF word boxes include font ascenders/descenders and would raise false alarms, so each word is
    rendered and the extent is measured where the colour differs from the background."""
    lo, hi = 1e9, -1e9
    for w in words:
        clip = fitz.Rect(w[0] - 4, w[1], w[2] + 4, w[3]) & page.rect
        pix = page.get_pixmap(dpi=SPINE_DPI, clip=clip, colorspace=fitz.csRGB, alpha=False)
        a = np.frombuffer(pix.samples, np.uint8).reshape(pix.height, pix.stride)[:, :pix.width * 3]
        a = a.reshape(pix.height, pix.width, 3).astype(int)
        vals, cnt = np.unique(a.reshape(-1, 3), axis=0, return_counts=True)
        ink = np.abs(a - vals[cnt.argmax()]).sum(2) > 60
        cols = np.where(ink.any(0))[0]
        if len(cols):
            lo = min(lo, clip.x0 / 72 + cols.min() / SPINE_DPI)
            hi = max(hi, clip.x0 / 72 + (cols.max() + 1) / SPINE_DPI)
    if lo > hi:  # no measurable ink: fall back to the word boxes
        lo, hi = min(w[0] for w in words) / 72, max(w[2] for w in words) / 72
    return lo, hi


def check_fonts(R, pdf, label):
    p = run(["pdffonts", pdf])
    if p.returncode != 0:
        R.err(f"Fonts {label}", f"pdffonts cannot read the file ({p.stderr.strip()[:80]})")
        return
    lines = p.stdout.splitlines()
    if len(lines) < 2:
        R.ok(f"Fonts {label}", "no fonts (no text, or text converted to outlines)")
        return
    col = lines[0].index("emb")
    fonts = [(ln[:36].strip(), ln[col:col + 3].strip()) for ln in lines[2:] if ln.strip()]
    bad = sorted({n for n, emb in fonts if emb != "yes"})
    R.check(not bad, f"Fonts {label}", f"{len(fonts)} fonts, all embedded", "not embedded: " + ", ".join(bad))


def check_images(R, pdf, label):
    p = run(["pdfimages", "-list", pdf])
    if p.returncode != 0:
        R.err(f"Images {label}", "pdfimages cannot read the file")
        return
    rows = [ln.split() for ln in p.stdout.splitlines()[2:] if ln.strip()]
    if not rows:
        R.ok(f"Images {label}", "no raster images (all vector)")
        return
    low = []
    for c in rows:
        try:
            page, typ, xppi, yppi = c[0], c[2], float(c[12]), float(c[13])
        except (ValueError, IndexError):
            continue
        if typ in ("smask", "stencil"):   # transparency masks: the useful resolution is the image's
            continue
        if min(xppi, yppi) < 299.5:       # pdfimages rounds: 299.5 = effective 300 dpi
            low.append(f"p.{page} {int(min(xppi, yppi))} dpi")
    R.check(not low, f"Images {label}", f"{len(rows)} images, all >= 300 effective dpi",
            f"{len(low)} below 300 dpi: " + ", ".join(low[:8]) + (" ..." if len(low) > 8 else ""))


def check_interior(R, path, tw, th, bleed):
    """Interior checks. Returns the page count."""
    doc = fitz.open(path)
    n = len(doc)
    pw, ph = (tw + INT_BLEED_W, th + INT_BLEED_H) if bleed else (tw, th)
    wrong = []
    for i, pg in enumerate(doc):
        w, h = pg.rect.width / 72, pg.rect.height / 72
        if abs(w - pw) > SIZE_TOL or abs(h - ph) > SIZE_TOL:
            wrong.append(f"p.{i + 1} {fmt(w)}x{fmt(h)}")
    R.check(not wrong, "Interior page size", f"{n} pages, all {fmt(pw)} x {fmt(ph)} in",
            f"{len(wrong)} pages differ from {fmt(pw)} x {fmt(ph)} in: " + ", ".join(wrong[:6]))
    R.check(n % 2 == 0 and 24 <= n <= 828, "Page count", f"{n}, even and between 24 and 828",
            f"{n} pages ({'odd' if n % 2 else 'even'}); need an even count between 24 and 828")
    check_fonts(R, path, "interior")
    check_images(R, path, "interior")

    # margins: inside (gutter) depends on page count; outside/top/bottom 0.25 in (0.375 in with bleed)
    g = gutter_min(n)
    o = 0.375 if bleed else 0.25
    ex_w = INT_BLEED_W if bleed else 0.0
    ex_h = INT_BLEED_H / 2 if bleed else 0.0

    def safe_rect(i, W, H):
        """Safe area (in) for 0-based page i. Odd pages (recto) are bound on the left."""
        recto = (i % 2 == 0)
        left, right = (g, o + ex_w) if recto else (o + ex_w, g)
        top = bottom = o + ex_h
        return left, top, W - right, H - bottom

    # 1) text (precise, valid with bleed too)
    txt_out = []
    for i, pg in enumerate(doc):
        W, H = pg.rect.width / 72, pg.rect.height / 72
        L, T, Rr, B = safe_rect(i, W, H)
        for x0, y0, x1, y1, word, *_ in pg.get_text("words"):
            if x0 / 72 < L - 0.01 or x1 / 72 > Rr + 0.01 or y0 / 72 < T - 0.01 or y1 / 72 > B + 0.01:
                txt_out.append(f"p.{i + 1} '{word[:15]}'")
                break
    # 2) ink (low-res render); with bleed, full-bleed backgrounds are allowed so it is only a warning
    ink_out = []
    worst = {"inside": 99.0, "outside": 99.0, "top": 99.0, "bottom": 99.0}
    px = 1 / RENDER_DPI
    for i, pg in enumerate(doc):
        pix = pg.get_pixmap(dpi=RENDER_DPI, colorspace=fitz.csGRAY, alpha=False)
        img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.stride)[:, :pix.width]
        ys, xs = np.where(img < INK_LEVEL)
        if not len(xs):
            continue
        W, H = pix.width * px, pix.height * px
        left, top = xs.min() * px, ys.min() * px
        right, bottom = W - (xs.max() + 1) * px, H - (ys.max() + 1) * px
        recto = (i % 2 == 0)
        inner, outer = (left, right) if recto else (right, left)
        for k, v in (("inside", inner), ("outside", outer - ex_w), ("top", top - ex_h), ("bottom", bottom - ex_h)):
            worst[k] = min(worst[k], v)
        tol = INK_TOL_PX * px
        if inner < g - tol or outer < o + ex_w - tol or top < o + ex_h - tol or bottom < o + ex_h - tol:
            ink_out.append(f"p.{i + 1}")
    meas = ", ".join(f"{k} {fmt(v)}" for k, v in worst.items() if v < 99)
    req = f"KDP minimums for {n} pages: inside {fmt(g)} in, others {fmt(o)} in"
    if txt_out:
        R.err("Margins (text)", f"text outside the safe area ({req}): " + ", ".join(txt_out[:8]))
    else:
        R.ok("Margins (text)", f"all text inside the safe area ({req})")
    if not ink_out:
        R.ok("Margins (ink)", f"no marks outside the safe area; measured minimums (in): {meas}")
    elif bleed:
        R.warn("Margins (ink)", f"marks outside the safe area on {len(ink_out)} pages ({', '.join(ink_out[:8])}): "
                                "fine for full-bleed backgrounds/images, not for important content")
    else:
        R.err("Margins (ink)", f"marks outside the safe area on {len(ink_out)} pages "
                               f"({', '.join(ink_out[:8])}{' ...' if len(ink_out) > 8 else ''}); "
                               f"measured minimums (in): {meas}; {req}")
    return n


def check_cover(R, path, n, tw, th, paper):
    spine = n * SPINE_PER_PAGE[paper]
    exp_w = 2 * COVER_BLEED + 2 * tw + spine
    exp_h = 2 * COVER_BLEED + th
    R.ok("Expected spine", f"{n} x {SPINE_PER_PAGE[paper]} = {fmt(spine)} in ({spine * 25.4:.2f} mm)")
    cdoc = fitz.open(path)
    if len(cdoc) != 1:
        R.err("Cover pages", f"the PDF has {len(cdoc)} pages, it must have exactly 1")
    cp = cdoc[0]
    cw, ch = cp.rect.width / 72, cp.rect.height / 72
    R.check(abs(cw - exp_w) <= SIZE_TOL, "Cover width",
            f"{fmt(cw)} in (expected {fmt(exp_w)} = 0.125+{tw}+{fmt(spine)}+{tw}+0.125)",
            f"{fmt(cw)} in, expected {fmt(exp_w)} in (off by {fmt(cw - exp_w)}, tolerance 0.010)")
    R.check(abs(ch - exp_h) <= SIZE_TOL, "Cover height", f"{fmt(ch)} in (expected {fmt(exp_h)})",
            f"{fmt(ch)} in, expected {fmt(exp_h)} in (off by {fmt(ch - exp_h)}, tolerance 0.010)")
    check_fonts(R, path, "cover")
    check_images(R, path, "cover")

    # spine text: words whose centre falls between the two folds
    x0 = (COVER_BLEED + tw) * 72
    x1 = x0 + spine * 72
    words = [w for w in cp.get_text("words") if x0 <= (w[0] + w[2]) / 2 <= x1]
    if n < SPINE_TEXT_MIN_PAGES:
        R.check(not words, "Spine text", f"absent (correct: {n} pages, more than 79 are required)",
                f"present with only {n} pages (KDP allows it above 79): " + " ".join(w[4] for w in words[:6]))
    elif not words:
        R.ok("Spine text", f"absent ({n} pages: allowed, free choice)")
    else:
        lo, hi = spine_ink_extent(cp, words)
        a_lo, a_hi = x0 / 72 + SPINE_TEXT_CLEAR, x1 / 72 - SPINE_TEXT_CLEAR
        if lo >= a_lo - SPINE_TOL and hi <= a_hi + SPINE_TOL:
            R.ok("Spine text", f"allowed ({n} pages); glyphs between {fmt(lo)} and {fmt(hi)} in, inside the spine "
                               f"with at least 0.0625 in per side ({fmt(lo - x0 / 72)} / {fmt(x1 / 72 - hi)})")
        else:
            R.err("Spine text", f"glyphs run from x={fmt(lo)} to {fmt(hi)} in, must stay between {fmt(a_lo)} and "
                                f"{fmt(a_hi)} in (distance from folds {fmt(lo - x0 / 72)} / {fmt(x1 / 72 - hi)} in, "
                                "minimum 0.0625)")


def main(argv=None):
    ap = argparse.ArgumentParser(description="Baseline KDP preflight for paperbacks")
    ap.add_argument("--interior", required=True, help="interior PDF")
    ap.add_argument("--cover", required=True, help="full cover PDF (back + spine + front)")
    ap.add_argument("--trim", required=True, choices=sorted(TRIMS), help="trim size: 8.5x11, 6x9, A5 (=5.83x8.27)")
    ap.add_argument("--paper", required=True, choices=["white", "cream"], help="interior paper")
    ap.add_argument("--bleed", default="no", choices=["no", "yes"], help="interior with bleed (default: no)")
    a = ap.parse_args(argv)
    for f in (a.interior, a.cover):
        if not os.path.isfile(f):
            print(f"ERROR   | file not found: {f}")
            return 2

    R = Report()
    tw, th = TRIMS[a.trim]
    bleed = a.bleed == "yes"
    print(f"KDP check | trim {a.trim} ({tw} x {th} in) | {a.paper} paper | bleed {a.bleed}")
    print(f"Interior: {a.interior}\nCover:    {a.cover}\n")
    n = check_interior(R, a.interior, tw, th, bleed)
    check_cover(R, a.cover, n, tw, th, a.paper)
    print()
    if R.errors:
        print(f"RESULT: ERRORS FOUND ({R.errors} errors, {R.warnings} warnings)")
        return 1
    print("RESULT: ALL OK" + (f" ({R.warnings} warnings to review)" if R.warnings else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
