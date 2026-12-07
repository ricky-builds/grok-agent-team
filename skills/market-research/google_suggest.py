#!/usr/bin/env python3
"""Google Suggest (autocomplete) for seed queries, with optional a-z expansion.

Usage: python3 google_suggest.py "seed" ["seed2" ...] [--lang it] [--country it] [--az] [--digits] [--prefix]
                                 [--format txt|tsv|json] [--sleep 0.3]
  --az      appends " a" ... " z" after the seed (digits too with --digits)
  --prefix  also tries "a seed" ... "z seed" (words before the seed)
Suggestions in other languages sometimes slip in: discard them by hand.
"""
import argparse
import datetime
import json
import string
import sys
import time

import requests

URL = "https://suggestqueries.google.com/complete/search"
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/130.0 Safari/537.36")


def suggest(q, session, lang="en", country="us", tries=3):
    err = None
    for i in range(tries):
        try:
            r = session.get(URL, params=dict(client="firefox", hl=lang, gl=country, q=q), timeout=15)
            if r.status_code == 200:
                return json.loads(r.content.decode("utf-8", "ignore"))[1], None
            err = f"HTTP {r.status_code}"
        except (requests.RequestException, ValueError) as e:
            err = e.__class__.__name__
        time.sleep(3 * (i + 1))
    return [], err


def expansions(seed, az=False, digits=False, prefix=False):
    letters = string.ascii_lowercase + (string.digits if digits else "")
    queries = [("", seed)]
    if az:
        queries += [(f"+{c}", f"{seed} {c}") for c in letters]
    if prefix:
        queries += [(f"{c}+", f"{c} {seed}") for c in letters]
    return queries


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("seeds", nargs="+")
    ap.add_argument("--lang", default="en")
    ap.add_argument("--country", default="us")
    ap.add_argument("--az", action="store_true")
    ap.add_argument("--digits", action="store_true")
    ap.add_argument("--prefix", action="store_true")
    ap.add_argument("--format", choices=["txt", "tsv", "json"], default="txt")
    ap.add_argument("--sleep", type=float, default=0.3)
    a = ap.parse_args(argv)
    s = requests.Session()
    s.headers["User-Agent"] = UA
    s.headers["Accept-Language"] = f"{a.lang};q=0.9"
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    res, errors = {}, []
    for seed in a.seeds:
        rows = []
        for tag, q in expansions(seed, a.az, a.digits, a.prefix):
            sug, err = suggest(q, s, a.lang, a.country)
            if err:
                errors.append(f"{q}: {err}")
            rows += [dict(seed=seed, query=q, exp=tag or "base", pos=i + 1, suggestion=x) for i, x in enumerate(sug)]
            time.sleep(a.sleep)
        res[seed] = rows
    if a.format == "json":
        print(json.dumps(dict(date=now, results=res, errors=errors), ensure_ascii=False, indent=1))
    elif a.format == "tsv":
        print("date\tseed\texp\tpos\tsuggestion")
        for seed, rows in res.items():
            for r in rows:
                print(f"{now}\t{seed}\t{r['exp']}\t{r['pos']}\t{r['suggestion']}")
    else:
        print(f"Google Suggest hl={a.lang} gl={a.country}, read {now}")
        for seed, rows in res.items():
            base = [r["suggestion"] for r in rows if r["exp"] == "base"]
            uniq = list(dict.fromkeys(r["suggestion"] for r in rows))
            print(f"\n## {seed}\nbase ({len(base)}): " + " ; ".join(base))
            if a.az or a.prefix:
                print(f"expansion, unique ({len(uniq)}): " + " ; ".join(uniq))
    if errors:
        print(f"\nWARNING: {len(errors)} failed requests: " + " | ".join(errors[:10]), file=sys.stderr)
        if all(not rows for rows in res.values()):
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
