---
name: kdp-pdf-check
description: >-
  Use before uploading the interior or the cover of a paperback to Amazon KDP, or after changing them, for the baseline
  checks on page size, margins, dpi, embedded fonts, spine and full-cover dimensions.
---
# KDP PDF check

`kdp_check.py` runs the baseline checks KDP requires for a paperback. Dependencies: PyMuPDF, numpy, poppler-utils
(`pdffonts`, `pdfimages`). See `requirements.txt` at the repo root.

## Steps
1. Prepare the interior PDF and the full-cover PDF (back + spine + front).
2. Run:
   ```
   python3 kdp_check.py --interior interior.pdf --cover cover.pdf --trim 8.5x11|6x9|A5 --paper white|cream --bleed no|yes
   ```
3. Read the result. Exit code 0 = all fine, 1 = at least one ERROR, 2 = missing arguments or files.
4. On an ERROR, fix the **script that generates the PDF**, not the PDF by hand. Regenerate and re-run until `ALL OK`.
5. The script is not enough on its own: also look at the cover and a few pages, enlarged, before uploading.

## What it checks
- Size of every interior page; even page count between 24 and 828.
- Embedded fonts; images at 300 effective dpi or more (interior and cover).
- Margins: the inside margin depends on the page count; with bleed turned on, ink outside the safe area is only a warning.
- Expected spine: pages x 0.002252 in (white paper) or x 0.0025 in (cream paper).
- Cover width and height: bleed 0.125 in, tolerance 0.01 in; the cover must be a single page.
- Spine text only above 79 pages, at least 0.0625 in from the folds, measured on the real glyph ink (rendered at 600 dpi).

The numbers come from the public KDP help pages. It does not replace KDP's own previewer or cover calculator: it is a
filter before uploading. Book-specific checks (content, forbidden words, solutions) belong in each book's own QA script.

## Done list
- [ ] result is `ALL OK` (warnings read)
- [ ] cover and sample pages were looked at, enlarged
- [ ] any fix was made in the generating script, then regenerated
