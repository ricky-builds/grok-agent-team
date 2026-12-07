import datetime as dt
import json
import os
import sys

import pytest

import pin_factory
import pin_rules
import check_pin

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXAMPLES = os.path.join(ROOT, "skills", "pin-factory", "examples")
sys.path.insert(0, EXAMPLES)
import make_demo_pdf  # noqa: E402
CFG = pin_rules.load_config(os.path.join(ROOT, "skills", "pin-factory", "config.example.json"))
GOOD = {"Title": "Weekly planner printable to organise your week on one page",
        "Description": "A simple weekly layout. Print it and use it. Works everywhere. #planner #printable",
        "Link": "https://example-shop.com/p/demo-planner", "Board": "Weekly planners and printables",
        "Image": "x.jpg", "Alt text": "A planner page"}


def levels(d, **kw):
    return [(lv, m) for lv, m in pin_rules.check_pin(d, "01_a.txt", CFG, check_image=False, **kw)]


def test_good_pin_has_no_issues():
    assert levels(GOOD) == []


@pytest.mark.parametrize("field,value,needle", [
    ("Title", "Too short", "title is"),
    ("Description", "One. Two. Three. #a #b #c #d", "hashtags"),
    ("Description", "Great deal, only $9.99 today. Buy now. Please.", "price"),
    ("Description", "Big discount this week. Print it. Enjoy it.", "price"),
    ("Board", "Some other board", "board not allowed"),
    ("Link", "https://evil.example.org/x", "domain not allowed"),
    ("Description", "Written by Jane Doe. Print it. Enjoy it.", "personal data"),
])
def test_rule_violations(field, value, needle):
    d = dict(GOOD, **{field: value})
    msgs = [m for lv, m in levels(d) if lv == "ERR"]
    assert any(needle in m for m in msgs), msgs


def test_restricted_words_on_restricted_domain():
    d = dict(GOOD, Link="https://example-books.com/dp/B000DEMO01",
             Description="A printable PDF to download. Use it daily. Enjoy it.")
    assert any("restricted words" in m for lv, m in levels(d))


def test_duplicates_detected():
    seen = {pin_rules.norm(GOOD["Title"]): "00_other.txt"}
    assert any("duplicates" in m for lv, m in levels(GOOD, seen=seen))


def test_factory_end_to_end(tmp_path):
    make_demo_pdf.build(str(tmp_path / "demo_planner.pdf"))
    spec = json.load(open(os.path.join(EXAMPLES, "example_spec.json")))
    spec_path = tmp_path / "spec.json"
    spec_path.write_text(json.dumps(spec))
    cfg_path = os.path.join(ROOT, "skills", "pin-factory", "config.example.json")
    assert pin_factory.main([str(spec_path), "--config", cfg_path, "--out", str(tmp_path / "pins")]) == 0
    assert sorted(os.listdir(tmp_path / "pins")) == sorted(
        f"{n}.{e}" for n in ("01_weekly-planner-band", "02_habit-tracker-closeup", "03_planner-collage") for e in ("jpg", "txt"))
    assert pin_rules.main([str(tmp_path / "pins"), "--config", cfg_path]) == 0
    # never overwrites
    assert pin_factory.main([str(spec_path), "--config", cfg_path, "--out", str(tmp_path / "pins")]) == 1
    assert pin_factory.main([str(spec_path), "--config", cfg_path, "--out", str(tmp_path / "pins"), "--force"]) == 0


def test_factory_rejects_upscaling(tmp_path):
    from PIL import Image
    Image.new("RGB", (200, 200), "white").save(tmp_path / "tiny.png")
    with pytest.raises(pin_factory.SourceTooSmall):
        pin_factory.layout_closeup({"headline": "x", "source": {"img": "tiny.png"}}, str(tmp_path))


# ----------------------------------------------------------------- publication gate
RULES = {**check_pin.DEFAULTS, "daily_cap": 1,
         "date_rules": [{"name": "fixed", "pins": [1], "only_on": ["2026-12-09"]}]}


def write_pin(tmp, n, d):
    base = tmp / f"{n:02d}_demo"
    from PIL import Image
    Image.new("RGB", (1500, 2250), "white").save(str(base) + ".jpg", "JPEG")
    body = "".join(f"{k}: {v}\n" for k, v in dict(d, Image=str(base) + ".jpg").items())
    (tmp / f"{n:02d}_demo.txt").write_text(body)
    return str(base) + ".txt"


def test_gate_date_rule_and_cap(tmp_path):
    path = write_pin(tmp_path, 1, GOOD)
    listings = {GOOD["Link"]}
    wrong = check_pin.check_one(path, dt.date(2026, 12, 10), RULES, CFG, [], listings)
    assert check_pin.verdict(wrong) == "FAIL" and any("only on" in m for _, m in wrong)
    right = check_pin.check_one(path, dt.date(2026, 12, 9), RULES, CFG, [], listings)
    assert check_pin.verdict(right) == "PASS", right
    published = [{"date": "2026-12-09", "title": "other", "link": "https://example-shop.com/p/other", "image": "o.jpg",
                  "url": "https://www.pinterest.com/pin/demo-1/"}]
    capped = check_pin.check_one(path, dt.date(2026, 12, 9), RULES, CFG, published, listings)
    assert any("daily cap" in m and lv == "FAIL" for lv, m in capped)


def test_gate_already_in_log_and_unknown_link(tmp_path):
    path = write_pin(tmp_path, 2, GOOD)
    log = tmp_path / "log.md"
    log.write_text("| Date | Image | Title | Link | Board | Pin URL |\n|---|---|---|---|---|---|\n"
                   f"| 2026-12-01 | 02_demo.jpg | {GOOD['Title']} | {GOOD['Link']} | b | https://www.pinterest.com/pin/demo-9/ |\n"
                   "| 2026-12-02 | x.jpg | no url yet | l | b | pending |\n")
    published = check_pin.parse_log(str(log))
    assert len(published) == 1                       # a row without a real Pin URL is not counted
    res = check_pin.check_one(path, dt.date(2026, 12, 20), RULES, CFG, published, {GOOD["Link"]})
    assert any("already in the log" in m for _, m in res)
    res = check_pin.check_one(path, dt.date(2026, 12, 20), RULES, CFG, [], {"https://example-shop.com/p/other"})
    assert any("not in the active-listings" in m for _, m in res)
