#!/usr/bin/env python3
"""Create offline sample data for the quickstart checks (no network, no credentials, nothing to download).

Writes into samples/generated/ (git-ignored; recreated on every run):
  interior.pdf, cover.pdf    a 24-page 6x9 in paperback interior and its full cover, fonts embedded (kdp-pdf-check)
  pins/                      three demo pins made by pin-factory from its example spec (pinterest-pin-check)
  pins_log.md                a log with one earlier published pin
  listings.csv               the active listings the pin gate accepts as links

Usage (from anywhere): python3 samples/make_samples.py
"""
import os
import shutil
import sys

try:
    import pymupdf as fitz
except ImportError:
    import fitz

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "samples", "generated")
sys.path.insert(0, os.path.join(ROOT, "skills", "pin-factory"))
sys.path.insert(0, os.path.join(ROOT, "skills", "pin-factory", "examples"))
sys.path.insert(0, os.path.join(ROOT, "skills", "kdp-pdf-check"))

import make_demo_pdf  # noqa: E402
import pin_factory  # noqa: E402

PAGES, TRIM_W, TRIM_H, SPINE_PER_PAGE = 24, 6.0, 9.0, 0.002252   # white paper, same numbers as kdp_check.py


def new_page_with_text(doc, w_in, h_in, xy, text, fontsize):
    page = doc.new_page(width=w_in * 72, height=h_in * 72)
    page.insert_font(fontname="F0", fontbuffer=fitz.Font("helv").buffer)    # embedded font, no system font needed
    page.insert_text(xy, text, fontname="F0", fontsize=fontsize)
    return page


def make_book(out_dir):
    doc = fitz.open()
    for i in range(PAGES):
        new_page_with_text(doc, TRIM_W, TRIM_H, (72, 200), f"Sample interior page {i + 1}", 14)
    doc.save(os.path.join(out_dir, "interior.pdf"))
    spine = PAGES * SPINE_PER_PAGE
    cover = fitz.open()
    new_page_with_text(cover, 0.25 + 2 * TRIM_W + spine, TRIM_H + 0.25, (100, 100), "Sample cover", 20)
    cover.save(os.path.join(out_dir, "cover.pdf"))


def make_pins(out_dir):
    ex = os.path.join(ROOT, "skills", "pin-factory", "examples")
    work = os.path.join(out_dir, "_spec")
    os.makedirs(work)
    make_demo_pdf.build(os.path.join(work, "demo_planner.pdf"))
    shutil.copy(os.path.join(ex, "example_spec.json"), work)
    rc = pin_factory.main([os.path.join(work, "example_spec.json"),
                           "--config", os.path.join(ROOT, "skills", "pin-factory", "config.example.json"),
                           "--out", os.path.join(os.path.relpath(out_dir, os.getcwd()), "pins")])
    shutil.rmtree(work)
    if rc:
        raise SystemExit("pin-factory failed on the sample spec")


def main():
    shutil.rmtree(OUT, ignore_errors=True)
    os.makedirs(OUT)
    make_book(OUT)
    make_pins(OUT)
    shutil.copy(os.path.join(ROOT, "skills", "pinterest-pin-check", "listings.example.csv"), os.path.join(OUT, "listings.csv"))
    with open(os.path.join(OUT, "pins_log.md"), "w", encoding="utf-8") as f:
        f.write("| Date | Image | Title | Link | Board | Pin URL |\n|---|---|---|---|---|---|\n"
                "| 2026-12-06 | 00_earlier.jpg | An earlier sample pin that is already published | "
                "https://example-shop.com/p/demo-tracker | Weekly planners and printables | "
                "https://www.pinterest.com/pin/sample-1/ |\n")
    print(f"samples written to {os.path.relpath(OUT, os.getcwd())}")


if __name__ == "__main__":
    main()
