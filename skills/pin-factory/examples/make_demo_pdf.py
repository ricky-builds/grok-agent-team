#!/usr/bin/env python3
"""Generate a small two-page demo PDF (a fake weekly planner) so the examples run end to end.

Usage: python3 make_demo_pdf.py [out.pdf]     (default: demo_planner.pdf next to this script)
"""
import os
import sys

try:
    import pymupdf as fitz
except ImportError:
    import fitz


def build(path):
    doc = fitz.open()
    for title in ("Weekly planner", "Habit tracker"):
        page = doc.new_page(width=612, height=792)  # US Letter, points
        page.insert_text((60, 80), f"DEMO · {title}", fontsize=28, color=(0.2, 0.3, 0.25))
        for i in range(7):
            y = 130 + i * 90
            page.draw_rect(fitz.Rect(60, y, 552, y + 70), color=(0.3, 0.4, 0.35), width=1.2)
            page.insert_text((72, y + 40), ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"][i], fontsize=16)
    doc.save(path)
    doc.close()


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "demo_planner.pdf")
    build(out)
    print(out)
