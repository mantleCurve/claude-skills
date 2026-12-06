#!/usr/bin/env python3
"""Generate raw photo scenes with Codex image generation (OPTIONAL; spends image quota).

    python3 scripts/gen_scenes.py brand.json [scene ...]      # no names = every scene missing on disk
    python3 scripts/gen_scenes.py brand.json --force signage  # regenerate even if it exists
    python3 scripts/gen_scenes.py brand.json --dry-run        # print the final prompts and commands, generate nothing

Prompts live in scenes.json (path in brand.json "scenes", default scenes.json):
    {"rule": "...appended to every prompt...", "scenes": {"signage": {"size": "1536x1024", "prompt": "..."}, ...}}
Placeholders {primary} {accent} {light} {neutral} are replaced by the brand HEX values.
Every surface that will carry the logo must be a flat, solid pure magenta (#FF00FF) shape: the real logo
is composited afterwards by place_logo.py. Never ask the model to draw the logo or any lettering.

Requires the Codex CLI, signed in (codex login). Runs up to 4 scenes in parallel; logs in <scenes_dir>/logs/.
"""
import json, pathlib, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from brandlib import Brand, config_path, tool

B = Brand(config_path())
CFG = json.loads(B.p(B.c.get("scenes", "scenes.json")).read_text())
OUT = B.p(B.c.get("scenes_dir", "scenes")); (OUT / "logs").mkdir(parents=True, exist_ok=True)
ARGS = [a for a in sys.argv[1:] if not a.endswith(".json")]
DRY = "--dry-run" in ARGS
CODEX = tool("codex", env="CODEX")
if not CODEX and not DRY:
    raise SystemExit("codex CLI not found (install it and run: codex login)")
SHAPE = {"1024x1024": "square (1:1)", "1536x1024": "landscape (3:2)", "1024x1536": "portrait (2:3)"}
DEFAULT_RULE = ("Photorealistic premium photograph. IMPORTANT: every surface that will later carry the logo is a perfectly flat, "
                "solid, evenly lit pure magenta (#FF00FF) shape with crisp edges, no texture, no shading. There is no text, no logo, "
                "no lettering, no letters, no numbers, no symbols and no writing anywhere in the image.")


def sub(s):
    for k, v in (("primary", B.primary), ("accent", B.accent or B.primary), ("light", B.light), ("neutral", B.neutral)):
        s = s.replace("{" + k + "}", v)
    return s


def gen(name):
    sc = CFG["scenes"][name]
    out = OUT / f"{name}.png"
    rule = sc.get("rule", CFG.get("rule", DEFAULT_RULE))
    instr = (f"Use your built-in image generation tool (not a script, not SVG/HTML) to generate exactly one image.\n"
             f"Image: {sub(sc['prompt'])} {sub(rule)}\nFormat: {SHAPE.get(sc.get('size', '1536x1024'), 'landscape (3:2)')} aspect ratio.\n"
             f"Then copy the generated PNG to exactly this path: {out}\nDo not create, edit or delete any other files. Reply with only the path.")
    cmd = [CODEX or "codex", "exec", "--skip-git-repo-check", "--enable", "image_generation", "-s", "workspace-write", "-C", str(OUT), "--", instr]
    left = [t for t in ("{primary}", "{accent}", "{light}", "{neutral}") if t in instr]
    if "#FF00FF" not in instr and "no magenta" not in instr.lower():
        print(f"WARN {name}: prompt has no #FF00FF placeholder and does not say 'no magenta'")
    if DRY:
        print(f"--- {name} -> {out} ({sc.get('size', '1536x1024')})" + (f"  UNREPLACED {left}" if left else ""))
        print("    " + " ".join(cmd[:-2]) + " -- <instructions below> < /dev/null")
        print("    " + instr.replace("\n", "\n    "))
        return not left
    start = time.time()
    log = OUT / "logs" / f"{name}.log"
    with open(log, "w") as lf:
        subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=lf, stderr=subprocess.STDOUT, timeout=900)
    ok = out.exists() and out.stat().st_mtime >= start and out.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
    print(("DONE " if ok else "FAIL ") + name + ("" if ok else f" (see {log})"))
    return ok


force = "--force" in ARGS
names = [a for a in ARGS if a not in ("--force", "--dry-run")] or [n for n in CFG["scenes"] if force or not (OUT / f"{n}.png").exists()]
unknown = [n for n in names if n not in CFG["scenes"]]
if unknown:
    raise SystemExit("unknown scenes: " + " ".join(unknown))
with ThreadPoolExecutor(1 if DRY else 4) as ex:
    res = list(ex.map(gen, names))
if DRY:
    raise SystemExit(f"dry run: {sum(res)}/{len(res)} prompts complete, nothing generated" if all(res) or not res else f"dry run: {len(res) - sum(res)} prompt(s) with unreplaced placeholders")
print(f"{sum(res)}/{len(res)} scenes generated. Next: place_logo.py, then check zero magenta and no AI lettering.")
