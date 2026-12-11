#!/usr/bin/env python3
"""Render a diff-coloured PUSHBACK box (red = user's idea, green = suggestion).

Open on the right on purpose: the AskUserQuestion preview pane clips long
lines and some fonts draw ✗/✓ double-width, so a right-hand border can never
stay aligned there. Only a left bar and short rules, which can't break.

Usage:
  box.py --idea "delete chunks after merge" \
         --con "saves ~nothing" --con "can't be undone" \
         --suggestion "keep chunks and merged copy" \
         --pro "nothing deleted" --pro "simpler" [--width 48]

Prints the box; paste it inside a ```diff fenced block so it is coloured.
"""
import argparse
import sys
import textwrap

ap = argparse.ArgumentParser()
ap.add_argument("--title", default="PUSHBACK · I'd do this differently")
ap.add_argument("--idea", required=True)
ap.add_argument("--con", action="append", default=[])
ap.add_argument("--suggestion", required=True)
ap.add_argument("--pro", action="append", default=[])
ap.add_argument("--width", type=int, default=48, help="max text width per line")
a = ap.parse_args()
W = a.width
MAX_POINTS = 3  # keeps the box short enough for the preview pane's height

for name, pts in (("--con", a.con), ("--pro", a.pro)):
    if len(pts) > MAX_POINTS:
        sys.exit(f"box.py: at most {MAX_POINTS} {name} lines (got {len(pts)}); keep only the strongest")

RULE = "─" * 30


def rows(prefix, label, text):
    """Labelled, wrapped rows behind a left bar; continuations indent under the text."""
    pad = " " * len(label)
    lines = textwrap.wrap(text, W - len(label)) or [""]
    return [f"{prefix} │ {(label if i == 0 else pad) + ln}" for i, ln in enumerate(lines)]


out = [f"  ┌─ {a.title}"]
out += rows("-", "YOUR IDEA   ", a.idea)
for c in a.con:
    out += rows("-", "  ✗ ", c)
out.append(f"  ├{RULE}")
out += rows("+", "SUGGESTION  ", a.suggestion)
for p in a.pro:
    out += rows("+", "  ✓ ", p)
out.append(f"  └{RULE}")
print("\n".join(out))
