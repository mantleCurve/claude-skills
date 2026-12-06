#!/usr/bin/env bash
# One-command rebuild of a brand book from brand.json and the existing scenes.
#   scripts/rebuild.sh path/to/brand.json
# (Generate photo scenes first with scripts/gen_scenes.py - optional, spends Codex image quota.)
set -euo pipefail
S="$(cd "$(dirname "$0")" && pwd)"
CFG="$(cd "$(dirname "$1")" && pwd)/$(basename "$1")"
UV="${UV:-$(command -v uv)}"
CV=(run -q --with opencv-python-headless --with numpy)
python3 "$S/render_assets.py" "$CFG"                       # signs, menu, restroom plates, watermark files
if python3 -c "import json,sys; d=json.load(open(sys.argv[1])).get('design_system') or {}; sys.exit(0 if d.get('url') and d.get('shots') else 1)" "$CFG"; then
  "$UV" run -q --with playwright "$S/capture_ui.py" "$CFG" || echo "design-system site not reachable: keeping existing screenshots"
fi
if python3 -c "import json,sys,pathlib; p=pathlib.Path(sys.argv[1]); d=json.load(open(p)); sys.exit(0 if (p.parent/d.get('placements','placements.json')).exists() else 1)" "$CFG"; then
  "$UV" "${CV[@]}" "$S/place_logo.py" "$CFG"                # real logo into the magenta regions
  "$UV" "${CV[@]}" "$S/stationery_panel.py" "$CFG" || true  # extend the flat-lay backdrop to the panel
fi
python3 "$S/build.py" "$CFG"                                # HTML, page PNGs, deck.pdf, index.html, contact sheet
"$UV" run -q --with playwright "$S/check_layout.py" "$CFG"  # text clipping / overflow
"$UV" "${CV[@]}" "$S/verify.py" "$CFG"                     # the gate
