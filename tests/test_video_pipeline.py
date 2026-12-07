import json
import os
import shutil
import sys

import pytest

pytest.importorskip("pymupdf")
if not (shutil.which("ffmpeg") and shutil.which("ffprobe")):
    pytest.skip("ffmpeg required", allow_module_level=True)

import check_video  # noqa: E402
import make_video  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL = os.path.join(ROOT, "skills", "tiktok-video-from-spec")
sys.path.insert(0, os.path.join(ROOT, "skills", "pin-factory", "examples"))
import make_demo_pdf  # noqa: E402


def test_spec_validation(monkeypatch, tmp_path):
    spec = json.load(open(os.path.join(SKILL, "example_spec.json")))
    make_demo_pdf.build(str(tmp_path / "demo_planner.pdf"))
    monkeypatch.chdir(tmp_path)
    errors, total = make_video.validate(spec)
    assert errors == [] and 13 <= total <= 25
    bad = dict(spec, scenes=spec["scenes"][1:])
    assert any("first scene must be 'falling'" in e for e in make_video.validate(bad)[0])
    short = dict(spec, scenes=[dict(s, dur=1) for s in spec["scenes"]])
    assert any("total duration" in e for e in make_video.validate(short)[0])
    assert any("banned" in e for e in make_video.validate(dict(spec, banned=["zero chaos"]))[0])


def test_render_and_check(tmp_path, monkeypatch):
    shutil.copy(os.path.join(SKILL, "example_spec.json"), tmp_path)
    make_demo_pdf.build(str(tmp_path / "demo_planner.pdf"))
    monkeypatch.chdir(tmp_path)
    assert make_video.main([str(tmp_path / "example_spec.json"), "--fps", "10", "--write-caption"]) == 0
    assert make_video.main([str(tmp_path / "example_spec.json"), "--fps", "10"]) == 1      # refuses to overwrite
    (tmp_path / "video" / "demo01_weekly_planner.txt").write_text("Product: https://www.example-marketplace.com/listing/demo\n")
    assert check_video.main(["demo01", "--loop"]) == 0
    (tmp_path / "caption" / "demo01.txt").write_text("No call to action here\nand two lines\n")
    assert check_video.main(["demo01"]) == 1
