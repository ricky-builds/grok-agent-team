import datetime as dt
import json
import os

import promise_scan
import sot_lint

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_promise_resolution():
    ref = dt.date(2026, 12, 1)   # a Tuesday
    assert promise_scan.resolve("I'll send it by 18/12", ref) == dt.date(2026, 12, 18)
    assert promise_scan.resolve("due by December 20", ref) == dt.date(2026, 12, 20)
    assert promise_scan.resolve("by 5 January", ref) == dt.date(2027, 1, 5)
    assert promise_scan.resolve("we will publish on Wednesday", ref) == dt.date(2026, 12, 2)
    assert promise_scan.resolve("by tomorrow", ref) == dt.date(2026, 12, 2)
    assert promise_scan.resolve("nothing to see", ref) is None


def test_promise_scan_status_and_tracking():
    msgs = [{"agent": "A", "ts": "2026-12-01T10:00:00", "text": "I'll upload the new batch by 5/12. Thanks for the help!"},
            {"agent": "B", "ts": "2026-12-03T10:00:00", "text": "Report due by December 20."}]
    rows = promise_scan.scan(msgs, dt.date(2026, 12, 7), tracked_text="routine: upload the new batch every week")
    by_agent = {r["agent"]: r for r in rows}
    assert by_agent["A"]["status"] == "overdue" and by_agent["A"]["tracked"]
    assert by_agent["B"]["status"] == "upcoming" and not by_agent["B"]["tracked"]
    done = promise_scan.scan(msgs, dt.date(2026, 12, 7), done_text="upload the new batch by 5/12")
    assert [r for r in done if r["agent"] == "A"][0]["status"] == "done"


def test_promise_scan_cli(tmp_path, capsys):
    f = tmp_path / "m.jsonl"
    f.write_text(json.dumps({"agent": "A", "ts": "2026-12-01T10:00:00", "text": "I will send the file by 5/12."}) + "\n")
    assert promise_scan.main([str(f), "--today", "2026-12-07"]) == 1
    assert "overdue" in capsys.readouterr().out


def test_sot_template_is_clean_and_drift_is_found():
    tpl = os.path.join(ROOT, "templates", "source-of-truth.md")
    text = open(tpl, encoding="utf-8").read()
    assert sot_lint.lint(text, dt.date(2026, 12, 8)) == []
    problems = sot_lint.lint(text, dt.date(2026, 12, 25))
    assert any("STALE" in p for p in problems) and any("not updated" in p for p in problems)
    broken = text.replace("## Promotions", "## Something else")
    assert any("missing section: Promotions" in p for p in sot_lint.lint(broken, dt.date(2026, 12, 8)))
    assert any("malformed date" in p for p in sot_lint.lint(text.replace("2026-12-15", "soon"), dt.date(2026, 12, 8)))
