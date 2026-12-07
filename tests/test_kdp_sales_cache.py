import datetime as dt

import kdp_sales_cache as k


def run(tmp, *args):
    return k.main(["--cache-dir", str(tmp), *args])


def test_status_missing_then_fresh_then_stale(tmp_path, capsys):
    assert run(tmp_path, "status") == 1
    assert "MISSING" in capsys.readouterr().out
    assert run(tmp_path, "record", "--source", "dashboard", "--month", "2026-12", "--month-units", "3",
               "--month-royalty", "5.1", "--title", "B0DEMO0001:3:5.1:Demo") == 0
    assert run(tmp_path, "status") == 0
    assert "FRESH" in capsys.readouterr().out
    old = (k.now() - dt.timedelta(hours=30)).isoformat(timespec="seconds")
    run(tmp_path, "record", "--source", "export", "--when", old, "--month", "2026-12", "--month-units", "3",
        "--month-royalty", "5.1")
    assert run(tmp_path, "status") == 1
    assert "STALE" in capsys.readouterr().out


def test_new_sales_detected(tmp_path, capsys):
    base = ["record", "--source", "dashboard", "--month", "2026-12"]
    run(tmp_path, *base, "--month-units", "3", "--month-royalty", "5", "--title", "B1:3:5:A")
    capsys.readouterr()
    run(tmp_path, *base, "--month-units", "4", "--month-royalty", "6.5", "--title", "B1:4:6.5:A")
    out = capsys.readouterr().out
    assert "NEW SALES" in out and "+1 units" in out
    run(tmp_path, *base, "--month-units", "4", "--month-royalty", "6.5", "--title", "B1:4:6.5:A")
    assert "no new sales" in capsys.readouterr().out


def test_from_export_uses_file_date(tmp_path):
    f = tmp_path / "r.csv"
    f.write_text("asin,title,units,royalty\nB1,A,2,3.5\nB2,B,1,1.25\n")
    assert run(tmp_path, "from-export", "--file", str(f), "--month", "2026-12") == 0
    r = k.load(str(tmp_path))
    assert (r["month_units"], r["month_royalty"], r["source"]) == (3, 4.75, "export")
