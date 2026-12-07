#!/usr/bin/env python3
"""Top-N of an Amazon best-seller list: rank, ASIN, title, author, price, rating, review count.

Usage: python3 amazon_bestsellers.py URL_or_NODE [--domain amazon.it] [--top 50] [--format tsv|md] [--fill] [--out FILE]
  URL_or_NODE: a best-sellers URL, or just the numeric category node id (books department)
  --fill: for ranks that Amazon does not put in the HTML (usually 31-50, loaded by JS), read the product page
          with amazon_bsr to get title/price/reviews (slower).
Ships with the amazon.it labels ("su 5 stelle" = "out of 5 stars").
"""
import argparse
import datetime
import html as html_lib
import json
import os
import re
import sys
import time

from bs4 import BeautifulSoup

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from amz_common import fetch, to_int  # noqa: E402

RATING_LABEL = re.compile(r"([\d,]+) su 5 stelle,\s*([\d\.]+)")


def norm_url(u, pg, domain="amazon.it"):
    if re.fullmatch(r"\d+", u):
        u = f"https://www.{domain}/gp/bestsellers/books/{u}"
    u = re.sub(r"/ref=.*$", "", u.split("?")[0])
    return u + (f"?pg={pg}" if pg > 1 else "")


def parse_page(h, domain="amazon.it"):
    s = BeautifulSoup(h, "lxml")
    tt = s.find("title")
    cat = re.sub(rf"^Amazon\.{domain.split('.')[-1]}\s*[-:]\s*", "", tt.get_text(" ", strip=True) if tt else "")
    rows = {}
    # full order (including ranks that are not rendered) from the data-client-recs-list JSON
    m = re.search(r'data-client-recs-list="([^"]+)"', h)
    if m:
        try:
            for it in json.loads(html_lib.unescape(m.group(1))):
                r = to_int(it.get("metadataMap", {}).get("render.zg.rank", ""))
                if r:
                    rows[r] = dict(rank=r, asin=it["id"], title="", author="", price="", rating="", reviews="", src="json")
        except (ValueError, KeyError, TypeError):
            pass
    for card in s.select('div[id^="p13n-asin-index"]'):
        a = card.select_one("[data-asin]")
        asin = a.get("data-asin") if a else ""
        if not asin:
            mm = re.search(r"/dp/([A-Z0-9]{10})", str(card))
            asin = mm.group(1) if mm else ""
        b = card.select_one(".zg-bdg-text")
        rank = to_int(b.get_text()) if b else None
        if not rank:
            continue
        clamps = [x.get_text(" ", strip=True) for x in card.select('div[class*="line-clamp"]')]
        img = card.select_one("img")
        title = clamps[0] if clamps else (img.get("alt", "") if img else "")
        author = clamps[1] if len(clamps) > 1 else ""
        rv = card.select_one('a[aria-label*="su 5 stelle"]')
        rating = reviews = ""
        if rv:
            mm = RATING_LABEL.match(rv.get("aria-label", ""))
            if mm:
                rating, reviews = mm.group(1), str(to_int(mm.group(2)))
        else:
            reviews = "0"
        pr = card.select_one('span[class*="p13n-sc-price"]') or card.select_one("span.a-color-price")
        price = pr.get_text(" ", strip=True).replace("\xa0", " ") if pr else ""
        rows[rank] = dict(rank=rank, asin=asin, title=title, author=author, price=price, rating=rating,
                          reviews=reviews, src="html")
    return cat, rows


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("url")
    ap.add_argument("--domain", default="amazon.it")
    ap.add_argument("--top", type=int, default=50)
    ap.add_argument("--format", choices=["tsv", "md"], default="tsv")
    ap.add_argument("--fill", action="store_true")
    ap.add_argument("--out", help="also save to a file")
    a = ap.parse_args(argv)
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    allrows, cat, notes = {}, "", []
    pg = 1
    while len([r for r in allrows if r <= a.top]) < a.top and pg <= 2:
        url = norm_url(a.url, pg, a.domain)
        h, blk = fetch(url)
        if blk:
            notes.append(f"BLOCKED on {url}: {blk}")
            break
        c, rows = parse_page(h, a.domain)
        if not rows:
            notes.append(f"no products read on {url} (layout changed?)")
            break
        cat = cat or c
        allrows.update(rows)
        if max(rows) >= a.top:
            break
        pg += 1
        time.sleep(3)
    sel = [allrows[r] for r in sorted(allrows) if r <= a.top]
    missing = [r for r in sel if r["src"] == "json"]
    if missing and a.fill:
        from amazon_bsr import parse as pdp_parse
        for r in missing:
            time.sleep(2)
            h, blk = fetch(f"https://www.{a.domain}/dp/{r['asin']}")
            if blk:
                r["src"] = "json; pdp " + blk
                continue
            d = pdp_parse(r["asin"], h)
            r.update(title=d["title"], price=d["price"], rating=d["rating"], reviews=d["reviews"], src="pdp")
    elif missing:
        notes.append(f"{len(missing)} ranks ({missing[0]['rank']}-{missing[-1]['rank']}) have the ASIN only: "
                     "Amazon loads them via JS; use --fill for details")
    cols = ["rank", "asin", "title", "author", "price", "rating", "reviews", "src"]
    lines = []
    if a.format == "tsv":
        lines.append(f"# {cat} | {norm_url(a.url, 1, a.domain)} | read {now}")
        lines.append("\t".join(cols))
        lines += ["\t".join(str(r[c]) for c in cols) for r in sel]
    else:
        lines.append(f"### {cat}\n{norm_url(a.url, 1, a.domain)} | read {now}\n")
        lines.append("| # | ASIN | Title | Author | Price | Rating | Reviews |")
        lines.append("|---|---|---|---|---|---|---|")
        lines += [f"| {r['rank']} | {r['asin']} | {r['title'][:70]} | {r['author'][:25]} | {r['price']} | "
                  f"{r['rating']} | {r['reviews']} |" for r in sel]
    lines += [f"NOTE: {n}" for n in notes]
    out = "\n".join(lines)
    print(out)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(out + "\n")
    return 0 if sel else 2


if __name__ == "__main__":
    sys.exit(main())
