#!/usr/bin/env python3
"""pdf_pages.py - extract PDF pages as PNG with poppler (pdftoppm), with a cache.

CLI
  python3 pdf_pages.py FILE.pdf                      # all pages, 300 dpi, into the cache folder
  python3 pdf_pages.py FILE.pdf -p 1,3-5 -r 300 -o DIR
  python3 pdf_pages.py FILE.pdf --info               # page count and pixel size at the chosen dpi
Library
  from pdf_pages import page_image, page_png
  img = page_image("file.pdf", 3, dpi=300)           # PIL.Image RGB (1-based page)
Cache folder: $PDF_PAGES_CACHE or ./pdf_cache (git-ignored).
"""
import argparse
import hashlib
import os
import re
import subprocess

from PIL import Image

CACHE = os.environ.get("PDF_PAGES_CACHE", "pdf_cache")


def page_count(pdf):
    out = subprocess.run(["pdfinfo", pdf], capture_output=True, text=True, check=True).stdout
    return int(re.search(r"^Pages:\s+(\d+)", out, re.M).group(1))


def _key(pdf):
    st = os.stat(pdf)
    return hashlib.sha1(f"{os.path.abspath(pdf)}|{st.st_size}|{int(st.st_mtime)}".encode()).hexdigest()[:10]


def page_png(pdf, page, dpi=300, out_dir=None):
    """Rasterise one page (1-based); returns the PNG path (cached: not redone if it exists)."""
    n = page_count(pdf)
    if not 1 <= page <= n:
        raise ValueError(f"{pdf}: page {page} out of range (1-{n})")
    out_dir = out_dir or CACHE
    os.makedirs(out_dir, exist_ok=True)
    base = os.path.join(out_dir, f"{os.path.splitext(os.path.basename(pdf))[0]}_{_key(pdf)}_p{page:03d}_{dpi}dpi")
    if not os.path.exists(base + ".png"):
        subprocess.run(["pdftoppm", "-r", str(dpi), "-f", str(page), "-l", str(page), "-png", "-singlefile",
                        "-aa", "yes", "-aaVector", "yes", pdf, base], check=True)
    return base + ".png"


def page_image(pdf, page, dpi=300):
    with Image.open(page_png(pdf, page, dpi)) as im:
        return im.convert("RGB")


def parse_pages(s, n):
    if not s:
        return list(range(1, n + 1))
    out = []
    for part in s.split(","):
        if "-" in part:
            a, b = part.split("-")
            out += range(int(a), int(b) + 1)
        else:
            out.append(int(part))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pdf")
    ap.add_argument("-p", "--pages", help="e.g. 1,3-5 (default: all)")
    ap.add_argument("-r", "--dpi", type=int, default=300)
    ap.add_argument("-o", "--out", help="output folder (default: cache)")
    ap.add_argument("--info", action="store_true", help="page info only")
    a = ap.parse_args(argv)
    n = page_count(a.pdf)
    if a.info:
        out = subprocess.run(["pdfinfo", "-f", "1", "-l", str(n), a.pdf], capture_output=True, text=True).stdout
        print(f"{a.pdf}: {n} pages")
        for m in re.finditer(r"Page\s+(\d+) size:\s+([\d.]+) x ([\d.]+)", out):
            p, w, h = int(m.group(1)), float(m.group(2)), float(m.group(3))
            print(f"  p{p}: {w:.0f}x{h:.0f} pt -> {round(w / 72 * a.dpi)}x{round(h / 72 * a.dpi)} px at {a.dpi} dpi")
        return 0
    for p in parse_pages(a.pages, n):
        path = page_png(a.pdf, p, a.dpi, a.out)
        with Image.open(path) as im:
            print(path, im.size)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
