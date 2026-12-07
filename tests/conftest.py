import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for sub in ("pin-factory", "pinterest-pin-check", "kdp-pdf-check", "kdp-sales-check", "youtube-shorts-stats",
            "tiktok-video-from-spec", "modeling-kit", "market-research"):
    sys.path.insert(0, os.path.join(ROOT, "skills", sub))
sys.path.insert(0, os.path.join(ROOT, "tools"))
