import os
import shutil
import subprocess
import sys

import pytest

pytest.importorskip("pymupdf")
if not (shutil.which("pdffonts") and shutil.which("pdfimages") and shutil.which("pdfinfo")):
    pytest.skip("poppler-utils required", allow_module_level=True)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_quickstart_samples_run_offline(tmp_path):
    """The quickstart commands (make_samples.py, run_checks.sh) really work from a different working directory."""
    r = subprocess.run([sys.executable, os.path.join(ROOT, "samples", "make_samples.py")], cwd=tmp_path,
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    r = subprocess.run(["bash", os.path.join(ROOT, "samples", "run_checks.sh")], cwd=tmp_path, capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    for needle in ("RESULT: ALL OK", "RESULT: PASS", "OK: source-of-truth", "ALL SAMPLE CHECKS PASSED"):
        assert needle in r.stdout
