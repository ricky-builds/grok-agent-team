#!/usr/bin/env bash
# Run three of the repo's checks on the sample data written by samples/make_samples.py. Offline. Exits non-zero on any failure.
set -euo pipefail
cd "$(dirname "$0")/.."
echo "== kdp-pdf-check"
python3 skills/kdp-pdf-check/kdp_check.py --interior samples/generated/interior.pdf --cover samples/generated/cover.pdf \
  --trim 6x9 --paper white
echo "== pinterest-pin-check"
python3 skills/pinterest-pin-check/check_pin.py 1 --date 2026-12-08 --pins-dir samples/generated/pins \
  --log samples/generated/pins_log.md --listings samples/generated/listings.csv \
  --rules skills/pinterest-pin-check/rules.example.json --config skills/pin-factory/config.example.json
echo "== sot_lint"
python3 tools/sot_lint.py templates/source-of-truth.md --today 2026-12-08
echo
echo "ALL SAMPLE CHECKS PASSED"
