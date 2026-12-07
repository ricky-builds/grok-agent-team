#!/usr/bin/env python3
"""make_demo_gif.py - render docs/demo.gif: a terminal-style replay of REAL command output.

It runs the commands below from the repository root, captures their actual output, and draws it as terminal frames
with Pillow (typed commands, the screen cleared between commands, output revealed in chunks).
Nothing is faked: if a command fails, the GIF is not written.

Usage: python3 tools/make_demo_gif.py [--out docs/demo.gif]
Needs: Pillow, the repo requirements, poppler-utils, and a monospace TTF (DejaVu Sans Mono is used when present).
"""
import argparse
import os
import re
import subprocess
import sys

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COMMANDS = [
    ("pytest -q", [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"], "tests"),
    ("python3 samples/make_samples.py", [sys.executable, "samples/make_samples.py"], "samples"),
    ("bash samples/run_checks.sh", ["bash", "samples/run_checks.sh"], "checks"),
]
W, H, FONT_SIZE, LINE_H, PAD = 1100, 620, 14, 18, 18
COLS = 128
BG, FG, DIM = (18, 20, 26), (222, 226, 232), (130, 138, 150)
GREEN, YELLOW, RED, PROMPT = (96, 214, 130), (232, 196, 90), (240, 108, 108), (110, 170, 255)
FONTS = ["/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf", "/usr/share/fonts/dejavu/DejaVuSansMono.ttf",
         "/usr/share/fonts/truetype/liberation/LiberationMono-Regular.ttf"]


def font():
    path = next((p for p in FONTS if os.path.exists(p)), None)
    return ImageFont.truetype(path, FONT_SIZE) if path else ImageFont.load_default(FONT_SIZE)


def colour(line):
    s = line.lstrip()
    if re.match(r"(OK|PASS|RESULT: (ALL OK|PASS)|ALL SAMPLE|\d+ passed)", s) or " passed" in s:
        return GREEN
    if s.startswith(("WARN", "WARNING")):
        return YELLOW
    if s.startswith(("FAIL", "ERROR", "RESULT: ERRORS")):
        return RED
    if s.startswith("=="):
        return PROMPT
    return FG


def run(cmd):
    p = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True)
    if p.returncode != 0:
        sys.exit(f"command failed ({' '.join(cmd)}):\n{p.stdout}\n{p.stderr}")
    lines = [ln.rstrip() for ln in (p.stdout + p.stderr).splitlines()]
    lines = [ln if len(ln) <= COLS else ln[:COLS - 1] + "…" for ln in lines]
    return [ln for ln in lines if ln.strip()]


def draw(lines, f, cursor=True):
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, W, 28), fill=(34, 37, 46))
    for i, c in enumerate(((240, 100, 96), (240, 190, 70), (90, 200, 110))):
        d.ellipse((14 + i * 22, 9, 26 + i * 22, 21), fill=c)
    d.text((W // 2 - 70, 7), "grok-agent-team", font=f, fill=DIM)
    rows = (H - 28 - 2 * PAD) // LINE_H
    shown = lines[-rows:]
    y = 28 + PAD
    for text, col in shown:
        if text.startswith("$ "):
            d.text((PAD, y), "$", font=f, fill=PROMPT)
            d.text((PAD + 18, y), text[2:], font=f, fill=FG)
        else:
            d.text((PAD, y), text, font=f, fill=col)
        y += LINE_H
    if cursor and shown:
        last = shown[-1][0]
        x = PAD + (18 if last.startswith("$ ") else 0) + int(f.getlength(last[2:] if last.startswith("$ ") else last))
        d.rectangle((x + 2, y - LINE_H + 2, x + 9, y - 3), fill=FG)
    return im


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=os.path.join(ROOT, "docs", "demo.gif"))
    a = ap.parse_args()
    f = font()
    outputs = [(label, shown, run(cmd)) for shown, cmd, label in COMMANDS]
    frames, durations, screen = [], [], []

    def add(ms, cursor=True):
        frames.append(draw(screen, f, cursor))
        durations.append(ms)

    add(500)
    for shown, label, out in [(s, lb, o) for lb, s, o in outputs]:
        screen.clear()                                      # like `clear` between commands
        screen.append(("$ ", FG))
        step = max(2, len(shown) // 6)                      # typed command: about six frames
        for i in range(step, len(shown) + step, step):
            screen[-1] = ("$ " + shown[:i], FG)
            add(70)
        add(350)
        chunk = {"tests": 99, "samples": 99, "checks": 7}[label]   # output revealed in chunks
        for i in range(0, len(out), chunk):
            for ln in out[i:i + chunk]:
                screen.append((ln, colour(ln)))
            add(450 if label != "tests" else 900)
        add(300)
    add(2600, cursor=False)                                   # hold the final screen
    quant = [fr.convert("P", palette=Image.ADAPTIVE, colors=24) for fr in frames]
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    quant[0].save(a.out, save_all=True, append_images=quant[1:], duration=durations, loop=0, optimize=True, disposal=1)
    print(f"{a.out}: {len(frames)} frames, {sum(durations) / 1000:.1f} s, {os.path.getsize(a.out) / 1024:.0f} KB")


if __name__ == "__main__":
    main()
