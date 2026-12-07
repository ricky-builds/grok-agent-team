#!/usr/bin/env python3
"""Read title, price, best-seller rank (main + sub-categories), review count and rating for one or more ASINs.

Usage: python3 amazon_bsr.py ASIN [ASIN ...] [--domain amazon.it] [--format tsv|md] [--append] [--history FILE]

Ships with the amazon.it page labels (LOCALE below). Values that cannot be read stay empty, never estimated;
`--append` adds the rows to a dated CSV history so rank can be followed over time (a BSR is a snapshot).
"""
import argparse
import csv
import datetime
import html as html_lib
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from amz_common import fetch, text_of, to_int  # noqa: E402

DEFAULT_HISTORY = "data/bsr_history.csv"
FIELDS = ["date", "asin", "title", "price", "bsr_main", "bsr_main_cat", "subcats", "reviews", "rating", "status"]

LOCALE = {
    "rank_label": r"Posizione nella classifica Bestseller di Amazon:?",
    "rank_item": r"n\.\s*([\d\.]+)\s+in\s+(.+?)(?=\s+n\.\s*[\d\.]+\s+in\s+|$)",
    "see_link": r"\(\s*Visualizza[^)]*\)",
    "reviews_block": r"Recensioni dei clienti:\s*([\d,]+)\s*[\d,]*\s*su 5 stelle\s*\(?\s*([\d\.]+)",
    "rating_title": r'id="acrPopover"[^>]*title="([\d,]+) su 5 stelle',
    "currency": "€",
}


def parse(asin, h, loc=LOCALE):
    t = text_of(h)
    d = dict(asin=asin, title="", price="", bsr_main="", bsr_main_cat="", subcats="", reviews="", rating="", status="ok")
    m = re.search(r'id="productTitle"[^>]*>\s*([^<]+)', h)
    d["title"] = html_lib.unescape(m.group(1).strip()) if m else ""
    cur = re.escape(loc["currency"])
    for pat in (rf'id="corePrice[^"]*".*?class="a-offscreen">\s*([\d\.,]+\s*{cur})',
                rf'id="price"[^>]*>\s*([\d\.,]+\s*{cur})',
                rf'class="a-offscreen">\s*([\d\.,]+\s*{cur})'):
        m = re.search(pat, h, re.S)
        if m:
            d["price"] = re.sub(rf"\s*{cur}", f" {loc['currency']}", m.group(1).replace("\xa0", " ")).strip()
            break
    # two layouts: bullet list ("...: </span> n. X in ...") and table ("...</th><td> n. X ...")
    for m in re.finditer(loc["rank_label"], h):
        seg = h[m.end(): m.end() + 4000]
        u = seg.find("zg_hrsr")
        if u >= 0:
            cut = seg.find("</ul>", u)
        else:
            cands = [c for c in (seg.find("</li>"), seg.find("</td>")) if c > 0]
            cut = min(cands) if cands else -1
        seg = seg[:cut] if cut > 0 else seg[:800]
        blk = re.sub(loc["see_link"], "", text_of(seg))
        ranks = re.findall(loc["rank_item"], blk.strip())
        if ranks:
            d["bsr_main"] = str(to_int(ranks[0][0]))
            d["bsr_main_cat"] = ranks[0][1].strip()
            d["subcats"] = "; ".join(f"#{to_int(n)} {c.strip()}" for n, c in ranks[1:])
            break
    m = re.search(loc["reviews_block"], t)
    if m:
        d["rating"], d["reviews"] = m.group(1), str(to_int(m.group(2)))
    else:
        m1 = re.search(r'id="acrCustomerReviewText"[^>]*>\s*\(?([\d\.]+)', h)
        m2 = re.search(loc["rating_title"], h)
        if m1:
            d["reviews"] = str(to_int(m1.group(1)))
        if m1 and m2:
            d["rating"] = m2.group(1)
        if not m1:
            d["reviews"] = "0"  # no review block on the page = 0 reviews
    if not d["title"]:
        d["status"] = "page without title (different layout, or blocked)"
    return d


def blocked_row(asin, reason):
    return dict(asin=asin, title="", price="", bsr_main="", bsr_main_cat="", subcats="", reviews="", rating="",
                status="BLOCKED: " + reason)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("asins", nargs="+")
    ap.add_argument("--domain", default="amazon.it")
    ap.add_argument("--format", choices=["tsv", "md"], default="tsv")
    ap.add_argument("--append", action="store_true", help="append the rows to the history CSV")
    ap.add_argument("--history", default=DEFAULT_HISTORY)
    ap.add_argument("--sleep", type=float, default=2.0)
    ap.add_argument("--tries", type=int, default=4, help="attempts when the page arrives without the details block")
    a = ap.parse_args(argv)
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    rows = []
    for i, asin in enumerate(a.asins):
        asin = asin.strip().upper()
        d = None
        for attempt in range(1, a.tries + 1):
            h, blk = fetch(f"https://www.{a.domain}/dp/{asin}")
            if blk:
                d = blocked_row(asin, blk)
                break
            d = parse(asin, h)
            if d["bsr_main"]:
                break
            if re.search(LOCALE["rank_label"], h):
                d["status"] = "rank present but not parsed (check by hand)"
                break
            d["status"] = f"no rank after {attempt} reads (reduced page, or title not ranked)"
            time.sleep(a.sleep + 2)
        d["date"] = now
        rows.append(d)
        if i < len(a.asins) - 1:
            time.sleep(a.sleep)
    if a.format == "tsv":
        print("\t".join(FIELDS))
        for d in rows:
            print("\t".join(str(d[f]) for f in FIELDS))
    else:
        print(f"{a.domain} reading of {now}\n")
        print("| ASIN | Title | Price | Main rank | Rank category | Sub-categories | Reviews | Rating | Status |")
        print("|---|---|---|---|---|---|---|---|---|")
        for d in rows:
            print(f"| {d['asin']} | {d['title'][:60]} | {d['price']} | {d['bsr_main']} | {d['bsr_main_cat']} | "
                  f"{d['subcats']} | {d['reviews']} | {d['rating']} | {d['status']} |")
    if a.append:
        os.makedirs(os.path.dirname(a.history) or ".", exist_ok=True)
        new = not os.path.exists(a.history)
        with open(a.history, "a", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=FIELDS)
            if new:
                w.writeheader()
            for d in rows:
                w.writerow({k: d[k] for k in FIELDS})
        print(f"\n[append] {len(rows)} rows added to {a.history}", file=sys.stderr)
    blocked = sum(1 for d in rows if d["status"].startswith("BLOCKED"))
    if blocked:
        print(f"\nWARNING: {blocked}/{len(rows)} ASINs blocked (values left empty, not estimated).", file=sys.stderr)
        return 2 if blocked == len(rows) else 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
