#!/usr/bin/env python3
"""Typeset brand graphics for the interior scenes (room sign, directional sign, floor number, café menu,
restroom plates) and the watermark export files. Rendered by headless Chrome from HTML using the
master logo files and the brand fonts: no AI lettering anywhere.

    python3 scripts/render_assets.py path/to/brand.json

Writes <out>/assets/render/*.png (use them as "logo" in placements.json) and <out>/watermark/:
watermark-a4.svg/.pdf/.png (300 dpi), watermark-corner-white.png, watermark-corner-primary.png, README.txt.
Sign texts can be changed in brand.json "signs".
"""
import html, os, pathlib, subprocess, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from brandlib import Brand, Logos, config_path, chrome, chrome_shot, magick, text_on, svg_inner, viewbox

B = Brand(config_path())
LG = Logos(B)
R = B.out / "assets" / "render"; R.mkdir(parents=True, exist_ok=True)
WM = B.out / "watermark"; WM.mkdir(parents=True, exist_ok=True)
PROF = B.out / ".chrome-profile"; PROF.mkdir(exist_ok=True)
BG, FG = B.primary, text_on(B.primary, B.on_dark, B.ink)
MARK_KEY = "mark_on_dark" if FG != B.ink else "mark"
FAM = B.sans["family"]
WEIGHTS = sorted(int(w) for w in (B.sans.get("files") or {"400": 1, "700": 1}))
LIGHT, MED = WEIGHTS[0], (500 if 500 in WEIGHTS else WEIGHTS[-1])
SIGNS = {"room": ["2.04", "Meeting", "room"], "directional": [[180, "Reception"], [0, "Meeting rooms 2.01 – 2.06"], [-90, "Café"]],
         "floor": ["2", "FLOOR"], "menu_title": "Café", "menu": ["Espresso", "Flat white", "Filter coffee", "Tea", "Fresh juice", "Sparkling water"],
         "women": "Women", "men": "Men", **(B.c.get("signs") or {})}


def fonts():
    return "".join(f"@font-face{{font-family:'{FAM}';font-weight:{w};src:url('{os.path.relpath(B.p(f), R)}')}}"
                   for w, f in (B.sans.get("files") or {}).items())


def mark(x, y, w, side="left"):
    h = w * (lambda v: v[3] / v[2])(viewbox(LG.text(MARK_KEY)))
    return f'<img src="{os.path.relpath(LG.svg(MARK_KEY), R)}" style="position:absolute;{side}:{x}px;top:{y}px;width:{w}px;height:{h:.0f}px">'


def page(name, w, h, body, css=""):
    f = R / f"{name}.html"
    f.write_text(f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>{fonts()}
*{{margin:0;padding:0;box-sizing:border-box}}html,body{{width:{w}px;height:{h}px;overflow:hidden;background:{BG};color:{FG};font-family:'{FAM}',sans-serif}}
{css}</style></head><body>{body}</body></html>""")
    chrome_shot(f, R / f"{name}.png", w, h, PROF)


ARROW = lambda rot: (f'<svg viewBox="0 0 100 100" style="width:96px;height:96px;transform:rotate({rot}deg)">'
                     f'<path d="M18 50H78M52 22L80 50L52 78" fill="none" stroke="{FG}" stroke-width="11" stroke-linecap="square"/></svg>')
E = html.escape
r = SIGNS["room"]
page("sign-room", 1200, 600, f"""<div style="position:absolute;left:80px;top:80px;font-size:44px;opacity:.85">{E(r[0])}</div>
<div style="position:absolute;left:80px;bottom:80px;font-size:92px;font-weight:{MED};line-height:1">{E(r[1])}<br>{E(r[2])}</div>{mark(56, 50, 220, "right")}""")
page("sign-directional", 1600, 800, "".join(
    f'<div style="display:flex;align-items:center;gap:40px;height:190px;border-bottom:4px solid {FG};padding:0 72px;font-size:66px;font-weight:{MED}">{ARROW(a)}<span>{E(t)}</span></div>'
    for a, t in SIGNS["directional"]) + mark(48, 590, 170, "right"), "body{padding-top:40px}")
fl = SIGNS["floor"]
page("sign-floor", 1000, 1000, f"""<div style="position:absolute;left:90px;top:40px;font-size:640px;font-weight:{LIGHT};line-height:1">{E(fl[0])}</div>
<div style="position:absolute;left:100px;bottom:110px;font-size:64px;font-weight:{MED};letter-spacing:.08em">{E(fl[1])}</div>{mark(60, 700, 240, "right")}""")
page("menu", 800, 1200, mark(60, 50, 170) + f"""<div style="position:absolute;left:70px;top:260px;font-size:92px;font-weight:{LIGHT}">{E(SIGNS['menu_title'])}</div>
<div style="position:absolute;left:70px;top:400px;right:70px">{''.join(f'<div style="font-size:46px;padding:22px 0;border-top:3px solid {FG}">{E(i)}</div>' for i in SIGNS['menu'])}</div>""")
HEAD = f'<circle cx="50" cy="16" r="11" fill="{FG}"/>'
WOMAN = HEAD + f'<path d="M50 30 L72 74 H28 Z" fill="{FG}"/><rect x="38" y="72" width="9" height="26" fill="{FG}"/><rect x="53" y="72" width="9" height="26" fill="{FG}"/>'
MAN = HEAD + f'<rect x="32" y="31" width="36" height="40" fill="{FG}"/><rect x="34" y="68" width="13" height="30" fill="{FG}"/><rect x="53" y="68" width="13" height="30" fill="{FG}"/>'
for name, fig, word in (("sign-wc-women", WOMAN, SIGNS["women"]), ("sign-wc-men", MAN, SIGNS["men"])):
    page(name, 800, 800, f"""<svg viewBox="0 0 100 100" style="position:absolute;left:250px;top:90px;width:300px;height:300px">{fig}</svg>
<div style="position:absolute;left:0;right:0;top:450px;text-align:center;font-size:84px;font-weight:{MED}">{E(word)}</div>{mark(40, 640, 130, "right")}""")
print("rendered signs, menu, restroom plates ->", R)

# ------------------------------------------------------------------ watermark exports
# A4 = 210 x 297 mm. Single-colour primary mark (colour swap of the master), 58% of the page width,
# centred on the mark's ink bounds, 5% opacity. Corners: 30% opacity, transparent background.
W = B.c.get("watermark") or {}
frac, op_a4, op_corner = W.get("width", 0.58), W.get("opacity", 0.05), W.get("corner_opacity", 0.30)
svg = LG.text("mark_mono")
vx, vy, vw, vh = viewbox(svg)
x0, y0, x1, y1 = LG.bbox("mark_mono")
s = 210 * frac / (x1 - x0)
tx, ty = 105 - s * (x0 + x1) / 2, 148.5 - s * (y0 + y1) / 2
(WM / "watermark-a4.svg").write_text(
    f'<svg xmlns="http://www.w3.org/2000/svg" width="210mm" height="297mm" viewBox="0 0 210 297">'
    f'<title>{E(B.name)} A4 watermark: single-colour mark, {round(frac * 100)}% page width, centred, {round(op_a4 * 100)}% opacity</title>'
    f'<rect width="210" height="297" fill="#ffffff"/><g opacity="{op_a4}" transform="translate({tx:.4f} {ty:.4f}) scale({s:.6f})">{svg_inner(svg)}</g></svg>')
h = WM / "watermark-a4-print.html"
h.write_text('<!DOCTYPE html><html><head><meta charset="utf-8"><style>@page{size:A4;margin:0}html,body{margin:0}img{display:block;width:210mm;height:297mm}</style></head>'
             '<body><img src="watermark-a4.svg"></body></html>')
subprocess.run([chrome(), "--headless=new", f"--user-data-dir={PROF}", "--disable-gpu", "--no-pdf-header-footer", "--allow-file-access-from-files",
                "--virtual-time-budget=3000", f"--print-to-pdf={WM / 'watermark-a4.pdf'}", h.as_uri()],
               check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=120)
M = magick()
mw = round(2480 * frac)
subprocess.run([M, str(LG.png("mark_mono")), "-trim", "+repage", "-resize", f"{mw}x", "-clamp", "-channel", "A", "-evaluate", "multiply", str(op_a4), "+channel",
                "(", "-size", "2480x3508", "xc:white", ")", "+swap", "-gravity", "center", "-composite",
                "-units", "PixelsPerInch", "-density", "300", str(WM / "watermark-a4.png")], check=True)
for col, key, hx in (("white", "mark_mono_white", "#FFFFFF"), ("primary", "mark_mono", B.primary)):
    # resize, then set every pixel's RGB to the one colour (alpha carries the master's shape)
    subprocess.run([M, str(LG.png(key)), "-trim", "+repage", "-resize", "1200x", "-clamp",
                    "-channel", "RGB", "-fill", hx, "-colorize", "100", "+channel", "-channel", "A", "-evaluate", "multiply", str(op_corner), "+channel",
                    str(WM / f"watermark-corner-{col}.png")], check=True)
(WM / "README.txt").write_text(f"""{B.name} watermark files

watermark-a4.svg / .pdf / .png   A4 (210 x 297 mm; PNG 2480 x 3508 px at 300 dpi). Single-colour mark in
                                 {B.primary}, {round(frac * 100)}% of the page width, centred, {round(op_a4 * 100)}% opacity.
watermark-corner-white.png       White single-colour mark, {round(op_corner * 100)}% opacity, transparent, for dark photos.
watermark-corner-primary.png     Primary-colour single-colour mark, {round(op_corner * 100)}% opacity, for light photos.

Geometry is the master logo; only colour and opacity differ. Never use the full-colour (accent) mark
as a watermark, and never watermark over the logo itself.
""")
print("watermark files ->", WM)
