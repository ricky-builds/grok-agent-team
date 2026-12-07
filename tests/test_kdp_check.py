import shutil

import pytest

fitz = pytest.importorskip("pymupdf")
pytest.importorskip("numpy")

import kdp_check  # noqa: E402

FONT = next((p for p in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
                         "/usr/share/fonts/dejavu/DejaVuSans.ttf") if __import__("os").path.exists(p)), None)
needs_tools = pytest.mark.skipif(not (shutil.which("pdffonts") and shutil.which("pdfimages") and FONT),
                                 reason="poppler-utils and DejaVu font required")


def make_interior(path, pages=24, w=6.0, h=9.0, text_x=72):
    doc = fitz.open()
    for _ in range(pages):
        p = doc.new_page(width=w * 72, height=h * 72)
        p.insert_text((text_x, 200), "Hello margins", fontsize=14, fontfile=FONT, fontname="dj")
    doc.save(path)


def make_cover(path, pages=24, trim_w=6.0, trim_h=9.0, paper="white"):
    spine = pages * kdp_check.SPINE_PER_PAGE[paper]
    doc = fitz.open()
    p = doc.new_page(width=(0.25 + 2 * trim_w + spine) * 72, height=(trim_h + 0.25) * 72)
    p.insert_text((100, 100), "Cover", fontsize=20, fontfile=FONT, fontname="dj")
    doc.save(path)


def test_gutter_min_table():
    assert kdp_check.gutter_min(24) == 0.375
    assert kdp_check.gutter_min(151) == 0.5
    assert kdp_check.gutter_min(828) == 0.875


@needs_tools
def test_good_book_passes(tmp_path, capsys):
    i, c = tmp_path / "i.pdf", tmp_path / "c.pdf"
    make_interior(str(i))
    make_cover(str(c))
    rc = kdp_check.main(["--interior", str(i), "--cover", str(c), "--trim", "6x9", "--paper", "white"])
    out = capsys.readouterr().out
    assert rc == 0, out
    assert "ALL OK" in out


@needs_tools
def test_text_in_gutter_fails(tmp_path, capsys):
    i, c = tmp_path / "i.pdf", tmp_path / "c.pdf"
    make_interior(str(i), text_x=5)          # 0.07 in from the edge: inside every KDP margin
    make_cover(str(c))
    rc = kdp_check.main(["--interior", str(i), "--cover", str(c), "--trim", "6x9", "--paper", "white"])
    assert rc == 1
    assert "Margins (text)" in capsys.readouterr().out


@needs_tools
def test_wrong_cover_width_fails(tmp_path, capsys):
    i, c = tmp_path / "i.pdf", tmp_path / "c.pdf"
    make_interior(str(i))
    make_cover(str(c), paper="cream")        # cream spine is wider than the white spine the check expects
    big = fitz.open()
    p = big.new_page(width=14 * 72, height=9.25 * 72)
    p.insert_text((100, 100), "Cover", fontsize=20, fontfile=FONT, fontname="dj")
    big.save(str(c))
    rc = kdp_check.main(["--interior", str(i), "--cover", str(c), "--trim", "6x9", "--paper", "white"])
    assert rc == 1
    assert "Cover width" in capsys.readouterr().out


def test_missing_file_returns_2(tmp_path):
    assert kdp_check.main(["--interior", "nope.pdf", "--cover", "nope2.pdf", "--trim", "6x9", "--paper", "white"]) == 2
