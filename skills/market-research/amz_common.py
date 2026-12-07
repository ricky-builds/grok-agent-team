"""Shared helpers for the Amazon scripts: browser-like fetch, block detection, text helpers.

Locale: the page parsers in this folder ship with the amazon.it labels (see LOCALE in amazon_bsr.py).
Supporting another marketplace means adding its domain, Accept-Language and label regexes.
"""
import html as html_lib
import os
import random
import re
import subprocess
import tempfile
import time

import requests

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/130.0 Safari/537.36")
HEADERS = {
    "User-Agent": UA,
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "it-IT,it;q=0.9,en;q=0.5",
    "Accept-Encoding": "gzip, deflate",
    "Upgrade-Insecure-Requests": "1",
}
_session = None


def session():
    global _session
    if _session is None:
        _session = requests.Session()
        _session.headers.update(HEADERS)
    return _session


def detect_block(status, html):
    """Return the kind of block as a string, or None if the page looks valid."""
    low = html.lower()
    if status in (503, 429):
        return f"HTTP {status}"
    if "validatecaptcha" in low or "/errors/validatecaptcha" in low or ("captcha" in low and len(html) < 20000):
        return "CAPTCHA"
    if status == 404:
        return "HTTP 404 (not found)"
    if status != 200:
        return f"HTTP {status}"
    if len(html) < 5000:
        return f"page too short ({len(html)} bytes)"
    return None


def _curl_get(url):
    """Fetch with curl. Observed behaviour: the marketplace served a reduced page without the best-seller rank
    to `requests`, but the full page to curl. Returns (status, html)."""
    fd, tmp = tempfile.mkstemp(suffix=".html")
    os.close(fd)
    try:
        cmd = ["curl", "-s", "--compressed", "-m", "40", "-o", tmp, "-w", "%{http_code}",
               "-A", UA, "-H", f"Accept-Language: {HEADERS['Accept-Language']}",
               "-H", "Accept: text/html", url]
        r = subprocess.run(cmd, capture_output=True, text=True)
        status = int(r.stdout.strip() or 0)
        with open(tmp, encoding="utf-8", errors="ignore") as f:
            return status, f.read()
    finally:
        os.remove(tmp)


def fetch(url, retries=2, pause=6):
    """Fetch url; return (html, block|None). Retries with growing pauses when blocked.
    curl first (full page), requests as a fallback."""
    global _session
    last, h = None, ""
    for i in range(retries + 1):
        try:
            status, h = _curl_get(url)
            b = detect_block(status, h)
            if b and not b.startswith("HTTP 404"):
                r = session().get(url, timeout=30)
                h = r.text
                b = detect_block(r.status_code, h)
        except (requests.RequestException, OSError, ValueError) as e:
            h, b = "", f"network error: {e.__class__.__name__}"
        if not b or b.startswith("HTTP 404"):
            return h, b
        last = b
        if i < retries:
            _session = None  # fresh cookies and a growing pause
            time.sleep(pause * (i + 1) + random.uniform(0, 2))
    return h, last


def text_of(html):
    html = re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", html)
    text = html_lib.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)))
    return text.replace("\u200f", "").replace("\u200e", "")


def to_int(s):
    s = re.sub(r"[^\d]", "", s or "")
    return int(s) if s else None
