#!/usr/bin/env python3
"""check_pin.py - pre-publication gate for Pinterest pins. Read-only: it never publishes and never contacts anyone
unless --online is given.

A prepared pin (image + .txt with Title, Description, Link, Board, Image) is checked BEFORE it is published,
against the log of published pins, the CSV of active listings and the calendar rules.

Usage
  python3 check_pin.py <number_or_path> [--date YYYY-MM-DD] [--online]
        checks one pin and prints PASS / WARN / FAIL per check. Exit 0 only if there is no FAIL.
  python3 check_pin.py --next [--date YYYY-MM-DD] [--all]
        lists pins not yet in the log, checks each one and shows which can go out on that date.
  python3 check_pin.py --today-count [--date YYYY-MM-DD]
        how many pins the log already has on that date (daily cap from the rules file).
  --assume NUMBER@DATE (repeatable) plans the next day as if that pin were already out.

Paths: --pins-dir, --log, --listings, --rules, --config (pin_rules config). Date defaults to today.

The log is a markdown table with (at least) the columns Date and Pin URL. A row counts as published only when the
Pin URL contains "pinterest.com/pin"; without it the pin is not counted. After publishing, add the row with the
real URL: re-running the check on that pin must then FAIL with "already in the log".
"""
import argparse
import csv
import datetime as dt
import json
import os
import re
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "pin-factory"))
import pin_rules as PR  # noqa: E402

DEFAULTS = {"daily_cap": 2, "daily_cap_overrides": {}, "min_days_between_same_product": 2, "date_rules": [],
            "extra_allowed_links": {}}


def load_rules(path):
    rules = dict(DEFAULTS)
    if path and os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            rules.update(json.load(f))
    return rules


def daily_cap(rules, day):
    return rules["daily_cap_overrides"].get(day.isoformat(), rules["daily_cap"])


def parse_log(path):
    """Return a list of published rows: {date, title, link, image, url}."""
    rows, cols = [], None
    if not path or not os.path.exists(path):
        return rows
    with open(path, encoding="utf-8") as f:
        for line in f:
            if not line.lstrip().startswith("|"):
                continue
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if cells and re.fullmatch(r"-+:?|:?-+:?", cells[0].replace(" ", "")):
                continue
            low = [c.lower() for c in cells]
            if "date" in low and "pin url" in low:
                cols = {name: i for i, name in enumerate(low)}
                continue
            if not cols or len(cells) < len(cols):
                continue
            url = cells[cols["pin url"]]
            if "pinterest.com/pin" not in url:
                continue
            rows.append({"date": cells[cols["date"]], "title": cells[cols.get("title", 0)] if "title" in cols else "",
                         "link": cells[cols["link"]] if "link" in cols else "",
                         "image": cells[cols["image"]] if "image" in cols else "", "url": url})
    seen, out = set(), []
    for r in rows:  # deduplicate by URL
        if r["url"] not in seen:
            seen.add(r["url"])
            out.append(r)
    return out


def load_listing_links(path):
    links = set()
    if path and os.path.exists(path):
        with open(path, encoding="utf-8", newline="") as f:
            for row in csv.DictReader(f):
                if row.get("link"):
                    links.add(row["link"].strip())
    return links


def pin_number(name):
    m = re.match(r"(\d+)", os.path.basename(name))
    return int(m.group(1)) if m else None


def find_pin(pins_dir, ref):
    if os.path.exists(ref):
        return ref if ref.endswith(".txt") else os.path.splitext(ref)[0] + ".txt"
    for f in PR.pin_txts([pins_dir]):
        base = os.path.basename(f)
        if base == ref or base.startswith(ref + "_") or pin_number(base) == (int(ref) if ref.isdigit() else -1):
            return f
    return None


def date_rule_results(rules, number, day):
    res = []
    for r in rules["date_rules"]:
        if number not in r["pins"]:
            continue
        d = day.isoformat()
        if "not_before" in r and d < r["not_before"]:
            res.append(("FAIL", f"date rule '{r['name']}': not before {r['not_before']}"))
        elif "not_after" in r and d > r["not_after"]:
            res.append(("FAIL", f"date rule '{r['name']}': not after {r['not_after']}"))
        elif "only_on" in r and d not in r["only_on"]:
            res.append(("FAIL", f"date rule '{r['name']}': only on {', '.join(r['only_on'])}"))
        elif d in r.get("avoid", []):
            res.append(("FAIL", f"date rule '{r['name']}': {d} is a no-go date"))
        elif "planned" in r and d not in r["planned"]:
            res.append(("WARN", f"date rule '{r['name']}': planned for {', '.join(r['planned'])}"))
        else:
            res.append(("PASS", f"date rule '{r['name']}'"))
    return res


def check_one(path, day, rules, cfg, published, listings, online=False, assumed=()):
    """Return a list of (PASS|WARN|FAIL, message) for the pin at `path` published on `day`."""
    out = []
    d = PR.load_txt(path)
    name = os.path.basename(path)
    number = pin_number(name)
    img = d.get("Image") or path[:-4] + ".jpg"
    if not os.path.exists(img) and os.path.exists(path[:-4] + ".jpg"):
        img = path[:-4] + ".jpg"
    issues = PR.check_pin(d, name, cfg, img)
    if not issues:
        out.append(("PASS", "content rules (fields, image, title, hashtags, wording, board, link domain)"))
    out += [("FAIL" if lv == "ERR" else "WARN", m) for lv, m in issues]

    # already published?
    norm_title = PR.norm(d.get("Title"))
    for r in published:
        same_img = r["image"] and os.path.basename(r["image"]) == os.path.basename(img)
        if same_img or (norm_title and PR.norm(r["title"]) == norm_title):
            out.append(("FAIL", f"already in the log ({r['date']}, {r['url']})"))
            break
    else:
        out.append(("PASS", "not in the published log"))

    # link must be a known listing (or an explicitly allowed extra link)
    link = d.get("Link", "")
    if listings and link:
        if link in listings:
            out.append(("PASS", "link is an active listing"))
        elif link in rules["extra_allowed_links"]:
            out.append(("WARN", f"extra link: {rules['extra_allowed_links'][link]}"))
        else:
            out.append(("FAIL", "link is not in the active-listings CSV"))

    # calendar
    out += date_rule_results(rules, number, day)

    # daily cap
    count = sum(1 for r in published if r["date"] == day.isoformat()) + sum(1 for _, a in assumed if a == day)
    cap = daily_cap(rules, day)
    out.append(("PASS" if count < cap else "FAIL", f"daily cap: {count} already out on {day}, cap {cap}"))

    # product variety: not the same product as the last pins within N days
    gap = rules["min_days_between_same_product"]
    recent = [r for r in published if r["link"] == link and r["date"]
              and 0 <= (day - dt.date.fromisoformat(r["date"])).days < gap]
    out.append(("FAIL" if recent else "PASS",
                f"same product published within {gap} days ({recent[0]['date']})" if recent
                else f"product variety (no pin for this link in the last {gap} days)"))

    if online and link:
        try:
            req = urllib.request.Request(link, method="HEAD", headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=15) as resp:
                out.append(("PASS", f"link answers HTTP {resp.status}"))
        except Exception as e:  # noqa: BLE001
            out.append(("WARN", f"link not verified online ({e.__class__.__name__}): check by hand, not an error"))
    return out


def verdict(results):
    return "PASS" if not any(lv == "FAIL" for lv, _ in results) else "FAIL"


def print_results(name, results):
    for lv, m in results:
        print(f"{lv:5} {name}: {m}")
    print(f"RESULT: {verdict(results)}\n")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("pin", nargs="?")
    ap.add_argument("--next", action="store_true")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--today-count", action="store_true")
    ap.add_argument("--date")
    ap.add_argument("--online", action="store_true")
    ap.add_argument("--assume", action="append", default=[], metavar="NUMBER@DATE")
    ap.add_argument("--pins-dir", default="pins")
    ap.add_argument("--log", default="pins_log.md")
    ap.add_argument("--listings", default="listings.csv")
    ap.add_argument("--rules", default=os.path.join(HERE, "rules.json"))
    ap.add_argument("--config")
    a = ap.parse_args(argv)
    day = dt.date.fromisoformat(a.date) if a.date else dt.date.today()
    rules, cfg = load_rules(a.rules), PR.load_config(a.config)
    published = parse_log(a.log)
    listings = load_listing_links(a.listings)
    assumed = [(int(x.split("@")[0]), dt.date.fromisoformat(x.split("@")[1])) for x in a.assume]

    if a.today_count:
        n = sum(1 for r in published if r["date"] == day.isoformat())
        cap = daily_cap(rules, day)
        print(f"{n} pins already out on {day} (cap {cap})")
        return 0 if n < cap else 1
    if a.next:
        done_imgs = {os.path.basename(r["image"]) for r in published}
        done_titles = {PR.norm(r["title"]) for r in published}
        ok = []
        for f in PR.pin_txts([a.pins_dir]):
            d = PR.load_txt(f)
            if os.path.basename(f)[:-4] + ".jpg" in done_imgs or PR.norm(d.get("Title")) in done_titles:
                continue
            res = check_one(f, day, rules, cfg, published, listings, a.online, assumed)
            if verdict(res) == "PASS":
                ok.append(os.path.basename(f))
            if a.all or verdict(res) == "PASS":
                print_results(os.path.basename(f), res)
        print(f"Publishable on {day}: {', '.join(ok) if ok else 'none'}")
        return 0
    if not a.pin:
        ap.error("give a pin number/path, or --next, or --today-count")
    path = find_pin(a.pins_dir, a.pin)
    if not path:
        print(f"pin not found: {a.pin}")
        return 2
    res = check_one(path, day, rules, cfg, published, listings, a.online, assumed)
    print_results(os.path.basename(path), res)
    return 0 if verdict(res) == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
