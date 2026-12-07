#!/usr/bin/env python3
"""Critical reviews for competitor ASINs (the 8-10 featured reviews on each product page; no login, no cookies).

Usage: python3 amz_reviews.py OUTDIR ASIN [ASIN ...] [--domain amazon.it] [--max-star 3] [--since YYYY-MM-DD]
Pages are cached in OUTDIR/dp/ so re-runs do not hit the site again. Ships with amazon.it labels/dates.
"""
import argparse
import os
import re
import subprocess
import time
from datetime import datetime

from bs4 import BeautifulSoup

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/129.0 Safari/537.36")
MONTHS = {m: i + 1 for i, m in enumerate(
    "gennaio febbraio marzo aprile maggio giugno luglio agosto settembre ottobre novembre dicembre".split())}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("dir")
    ap.add_argument("asins", nargs="+")
    ap.add_argument("--domain", default="amazon.it")
    ap.add_argument("--since")
    ap.add_argument("--max-star", type=int, default=4)
    a = ap.parse_args(argv)
    os.makedirs(f"{a.dir}/dp", exist_ok=True)
    since = datetime.fromisoformat(a.since) if a.since else None
    for asin in a.asins:
        f = f"{a.dir}/dp/{asin}.html"
        if not os.path.exists(f) or os.path.getsize(f) < 50000:
            h = subprocess.run(["curl", "-s", "--compressed", "-A", UA, "-H", "Accept-Language: it-IT,it;q=0.9",
                                f"https://www.{a.domain}/dp/{asin}"], capture_output=True).stdout.decode("utf-8", "ignore")
            with open(f, "w", encoding="utf-8") as fh:
                fh.write(h)
            time.sleep(2)
        with open(f, encoding="utf-8") as fh:
            s = BeautifulSoup(fh.read(), "html.parser")
        t = re.sub(r"\s+", " ", s.get_text(" "))
        ti = s.select_one("#productTitle")
        ti = ti.get_text(strip=True) if ti else "NOT LOADED"
        rc = re.search(r"([\d\.]+) valutazion", t)
        st = re.search(r"([\d,]+) su 5 stelle", t)
        bsr = re.search(r"Posizione nella classifica Bestseller di Amazon:\s*n\. ([\d\.]+) in Libri", t)
        print(f"\n## {asin} | {ti[:80]} | reviews {rc.group(1) if rc else 0} | {st.group(1) if st else '-'} stars | "
              f"BSR Books {bsr.group(1) if bsr else '-'} | https://www.{a.domain}/dp/{asin}")
        for r in s.select('[data-hook="review"]'):
            def g(h, r=r):
                el = r.select_one(f'[data-hook="{h}"]')
                return el.get_text(" ", strip=True) if el else ""
            star = int(g("review-star-rating")[:1] or 0)
            d = g("review-date")
            m = re.search(r"il (\d+) (\w+) (\d{4})", d)
            dt = datetime(int(m.group(3)), MONTHS.get(m.group(2), 1), int(m.group(1))) if m else None
            if star > a.max_star or (since and dt and dt < since):
                continue
            print(f"  [{star}* {dt.date() if dt else d}] {g('reviewTitle')[:70]} | "
                  f"{g('reviewRichContentContainer')[:350]}")


if __name__ == "__main__":
    main()
