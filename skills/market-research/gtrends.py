#!/usr/bin/env python3
"""Google Trends via pytrends, with bridge-keyword groups to compare more than 5 keywords.

Usage: python3 gtrends.py "kw1" "kw2" ... [--geo US] [--timeframe "today 3-m"] [--bridge "kw"] [--hl en-US]
                          [--single] [--format md|tsv|json] [--csv FILE] [--retries 4]
  - up to 5 keywords: one request, values are directly comparable.
  - more than 5: groups of 4 plus a bridge keyword (default: the first). Each group is rescaled to the first
    group using the ratio of the bridge means, so values become comparable.
  - --single: additionally reads every keyword on its own 0-100 scale (shows the curve shape of small keywords
    that end up at 0 in the comparison; NOT comparable with each other).
On HTTP 429 / errors it retries with growing pauses; if everything fails it says so (exit 2).
Trends values are relative, not search volumes: say so when reporting them.
"""
import argparse
import datetime
import json
import random
import sys
import time
import urllib.parse

import pandas as pd
from pytrends.request import TrendReq


def trends_link(kws, geo, tf, hl="en"):
    return "https://trends.google.com/trends/explore?" + urllib.parse.urlencode(
        dict(date=tf, geo=geo, q=",".join(kws), hl=hl))


def make_groups(kws, bridge=None):
    """Return (groups, bridge). With <=5 keywords there is a single group and no bridge."""
    if len(kws) <= 5:
        return [kws], None
    bridge = bridge or kws[0]
    rest = [k for k in kws if k != bridge]
    return [[bridge] + rest[i:i + 4] for i in range(0, len(rest), 4)], bridge


def fetch_group(py, kws, geo, tf, retries, log):
    wait, err = 20, None
    for i in range(retries + 1):
        try:
            py.build_payload(kws, geo=geo, timeframe=tf)
            df = py.interest_over_time()
            if df is None or df.empty:
                return pd.DataFrame(columns=kws), None  # volume too low: Google returns nothing
            return df, None
        except Exception as e:  # noqa: BLE001 - pytrends raises many types
            err = repr(e)[:160]
            log.append(f"attempt {i + 1} {kws}: {err}")
            if i < retries:
                time.sleep(wait + random.uniform(0, 5))
                wait *= 2
    return None, err


def stats(s, partial):
    if s is None or len(s) == 0:
        return dict(mean=None, max=None, max_date=None, last=None, last_date=None, last_partial=None)
    mx = s.max()
    md = s.idxmax() if mx > 0 else None
    return dict(mean=round(float(s.mean()), 1), max=round(float(mx), 1),
                max_date=md.strftime("%Y-%m-%d") if md is not None else None,
                last=round(float(s.iloc[-1]), 1), last_date=s.index[-1].strftime("%Y-%m-%d"),
                last_partial=bool(partial.iloc[-1]) if partial is not None and len(partial) else None)


def rescale_factor(bridge_mean, ref_mean):
    """Factor that brings a group onto the scale of the first group. None if the bridge is zero somewhere."""
    if not bridge_mean or not ref_mean:
        return None
    return ref_mean / bridge_mean


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("kws", nargs="+")
    ap.add_argument("--geo", default="US")
    ap.add_argument("--hl", default="en-US")
    ap.add_argument("--timeframe", default="today 3-m")
    ap.add_argument("--bridge", help="bridge keyword shared by the groups (default: the first)")
    ap.add_argument("--single", action="store_true")
    ap.add_argument("--format", choices=["md", "tsv", "json"], default="md")
    ap.add_argument("--csv", help="save the normalised series as CSV")
    ap.add_argument("--retries", type=int, default=4)
    ap.add_argument("--sleep", type=float, default=8, help="pause between requests (s)")
    a = ap.parse_args(argv)
    kws = list(dict.fromkeys(a.kws))
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
    py = TrendReq(hl=a.hl, tz=0, timeout=(10, 30))
    log, failed = [], []
    out = dict(date=now, geo=a.geo, timeframe=a.timeframe, groups=[], combined={}, single={}, log=log)

    groups, bridge = make_groups(kws, a.bridge)
    series, partial, ref = {}, None, None
    for gi, g in enumerate(groups):
        if gi:
            time.sleep(a.sleep)
        df, err = fetch_group(py, g, a.geo, a.timeframe, a.retries, log)
        info = dict(keywords=g, link=trends_link(g, a.geo, a.timeframe, a.hl))
        if df is None:
            info["error"] = err
            failed.append(g)
            out["groups"].append(info)
            continue
        if partial is None and "isPartial" in df:
            partial = df["isPartial"]
        df = df.drop(columns=[c for c in ["isPartial"] if c in df])
        factor = 1.0
        if bridge:
            bm = float(df[bridge].mean()) if bridge in df and len(df) else 0
            if ref is None:
                ref = bm
            factor = rescale_factor(bm, ref)
            if factor is None:
                info["error"] = f"bridge '{bridge}' is zero: group cannot be normalised"
                failed.append(g)
                out["groups"].append(info)
                continue
        info["factor"] = round(factor, 3)
        for k in g:
            if k in df and k not in series:
                series[k] = df[k] * factor
        out["groups"].append(info)
    for k in kws:
        out["combined"][k] = stats(series.get(k), partial) if k in series else None
    out["combined_link"] = trends_link(kws[:5], a.geo, a.timeframe, a.hl)

    if a.single:
        for k in kws:
            time.sleep(a.sleep)
            df, err = fetch_group(py, [k], a.geo, a.timeframe, a.retries, log)
            if df is None:
                out["single"][k] = dict(error=err)
                failed.append([k])
                continue
            p = df["isPartial"] if "isPartial" in df else None
            out["single"][k] = stats(df[k] if k in df else None, p)
            out["single"][k]["link"] = trends_link([k], a.geo, a.timeframe, a.hl)

    if a.csv and series:
        pd.DataFrame(series).round(2).to_csv(a.csv)

    if a.format == "json":
        print(json.dumps(out, ensure_ascii=False, indent=1, default=str))
    else:
        sep = "\t" if a.format == "tsv" else " | "

        def row(k, s):
            if not s:
                return f"{k}{sep}NOT AVAILABLE"
            if s.get("error"):
                return f"{k}{sep}ERROR: {s['error']}"
            if s["mean"] is None:
                return f"{k}{sep}no data (volume too low)"
            if not s["max"]:
                return f"{k}{sep}always 0 in the period (volume too low compared with the others)"
            pz = " (partial)" if s.get("last_partial") else ""
            return sep.join([k, f"mean {s['mean']}", f"max {s['max']} on {s['max_date']}",
                             f"last {s['last']} on {s['last_date']}{pz}"])
        print(f"Google Trends geo={a.geo} timeframe='{a.timeframe}', read {now}")
        print("\nNormalised comparison" + (f" (bridge: '{bridge}', scale of group 1)" if bridge else " (single request)"))
        for k in kws:
            print("- " + row(k, out["combined"][k]))
        for g in out["groups"]:
            err = ("ERROR " + g["error"]) if g.get("error") else ""
            print(f"  group {g['keywords']} factor {g.get('factor', '-')} {err}\n  {g['link']}")
        if a.single:
            print("\nSingle keywords (each on its own 0-100 scale, NOT comparable with each other)")
            for k in kws:
                s = out["single"][k]
                print("- " + row(k, s) + (f"\n  {s['link']}" if s and s.get("link") else ""))
        if log:
            print("\nAttempt log: " + " || ".join(log), file=sys.stderr)
    if failed:
        print(f"\nFAILED for {len(failed)} requests: {failed}", file=sys.stderr)
        if not series and not any(v and not v.get("error") for v in out["single"].values()):
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
