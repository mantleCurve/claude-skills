#!/usr/bin/env python3
"""Build a brand book (brand guidelines PDF) from any logo + brand.json.

    python3 scripts/build.py path/to/brand.json              # HTML, page PNGs, deck.pdf, index.html, contact sheet
    python3 scripts/build.py path/to/brand.json --html-only  # src/*.html only (fast check)
    python3 scripts/build.py path/to/brand.json 4 5 12       # re-render only these page numbers

Inputs: brand.json (identity facts), copy.json (titles + body copy per page, written for this brand),
optional design-system tokens, composites from place_logo.py, exports from render_assets.py.
Outputs in brand.json "out": src/ (one HTML per page + deck.css), pages/NN-slug.png, deck.pdf,
index.html (clickable contents), contact-sheet.png, verify-manifest.json (logo positions for verify.py).

Rules baked in: logo art is the master SVG (linked or inlined verbatim) at uniform scale; single-colour
versions are colour swaps; the pattern repeats the complete mark; the digital pages are generated from
the brand colours (computed contrast) unless an existing design system is configured.
"""
import html, json, os, pathlib, re, shutil, subprocess, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from brandlib import (Brand, Logos, config_path, rgb, cmyk, contrast, grade, mix, darken_to, is_dark, text_on,
                      magick, chrome_shot, tool, svg_inner, viewbox, read_tokens, token_value, to_px)

SKILL = pathlib.Path(__file__).resolve().parent.parent
B = Brand(config_path())
LG = Logos(B)
OUT = B.out
SRC, PAGES = OUT / "src", OUT / "pages"
for d in (SRC, PAGES):
    d.mkdir(parents=True, exist_ok=True)

P, ACC, WHITE, MIST, OFF, INK = B.primary, B.accent or B.primary, B.light, B.neutral, B.on_dark, B.ink
PRIMARY_TEXT = P if contrast(P, "#FFFFFF") >= 4.5 else INK
ON_P = text_on(P, OFF, INK)
PW, PH, GUT = 1216, 952, 16
SANS = f"'{B.sans['family']}', system-ui, sans-serif"
DISPLAY = f"'{B.display['family']}', {SANS}"
MONO = f"'{B.mono['family']}', ui-monospace, monospace"
YEAR = B.edition


def rel(p):
    return os.path.relpath(p, SRC)


def scene(name):
    d = B.p(B.c.get("scenes_dir", "scenes"))
    return d / f"{name}.png"


# ------------------------------------------------------------------------------------------- copy
COPY = json.loads(B.p(B.c.get("copy", "copy.json")).read_text()) if B.p(B.c.get("copy", "copy.json")).exists() else {}
MISSING_COPY = []


def WM(color=None, size=None, extra=""):
    color = color or PRIMARY_TEXT
    t, a = html.escape(B.wm["text"]), B.wm["accent"]
    if a and a in B.wm["text"]:
        i = B.wm["text"].index(a)
        t = html.escape(B.wm["text"][:i]) + f'<span class="dot">{html.escape(a)}</span>' + html.escape(B.wm["text"][i + len(a):])
    st = f"color:{color};" + (f"font-size:{size}px;" if size else "") + extra
    return f'<span class="wm" style="{st}">{t}</span>'


def fill(text):
    def ctr(m):
        a, b = B.hexof(m.group(1)), B.hexof(m.group(2))
        return f"{contrast(a, b):.1f}:1"
    text = re.sub(r"\{contrast:([^:}]+):([^}]+)\}", ctr, text)
    text = re.sub(r"\{hex:([^}]+)\}", lambda m: B.hexof(m.group(1)), text)
    for k, v in (("wordmark", WM(size=15)), ("name", html.escape(B.name)), ("domain", B.domain),
                 ("email", B.email), ("edition", YEAR)):
        text = text.replace("{" + k + "}", v)
    return text


def copy(slug):
    c = COPY.get(slug, {})
    body = c.get("body")
    if not body:
        MISSING_COPY.append(slug)
        body = f'<p class="todo">TODO: write the guideline for "{slug}" in copy.json.</p>'
    return fill(body)


# ------------------------------------------------------------------------------------------- fonts + css
def fontfaces():
    out = []
    for fam in {id(x): x for x in (B.sans, B.display, B.mono)}.values():
        for w, f in (fam.get("files") or {}).items():
            out.append(f"@font-face{{font-family:'{fam['family']}';font-weight:{w};src:url('{rel(B.p(f))}')}}")
    return "\n".join(out)


css = (SKILL / "templates" / "deck.css").read_text()
for k, v in dict(FONTFACES=fontfaces(), SANS=SANS, DISPLAY=DISPLAY, MONO=MONO, PRIMARY_TEXT=PRIMARY_TEXT, ACCENT=ACC,
                 WM_FAMILY=f"'{B.wm['family']}', {SANS}", WM_WEIGHT=str(B.wm["weight"]), WM_TRACKING=B.wm["tracking"]).items():
    css = css.replace("{{" + k + "}}", v)
css += (SKILL / "templates" / "components.css").read_text()
(SRC / "deck.css").write_text(css)

# ------------------------------------------------------------------------------------------- helpers
MANIFEST = []          # logo placements checked pixel-by-pixel by verify.py
CUR = {"slug": None}


def aspect(key):
    vx, vy, vw, vh = LG.vb(key)
    return vh / vw


def logo(key, x, y, w, check_bg=None, page_xy=None, extra=""):
    """The master file as an <img>, uniform scale (height follows the viewBox aspect)."""
    h = w * aspect(key)
    if check_bg and page_xy:
        MANIFEST.append(dict(slug=CUR["slug"], logo=key, png=str(LG.png(key)), x=round(page_xy[0] + x), y=round(page_xy[1] + y),
                             w=round(w), h=round(h), bg=check_bg))
    return f'<img src="{rel(LG.svg(key))}" style="position:absolute;left:{x:.1f}px;top:{y:.1f}px;width:{w:.1f}px;height:{h:.1f}px;{extra}">'


def img(src, x, y, w, h, extra=""):
    return f'<img src="{src}" style="position:absolute;left:{x:.1f}px;top:{y:.1f}px;width:{w:.1f}px;height:{h:.1f}px;{extra}">'


def tile(x, y, w, h, inner, bg="transparent", cls="", extra=""):
    return f'<div class="tile {cls}" style="left:{x:.1f}px;top:{y:.1f}px;width:{w:.1f}px;height:{h:.1f}px;background:{bg};{extra}">{inner}</div>'


CROSS = ('<svg class="x" viewBox="0 0 30 30"><circle cx="15" cy="15" r="14" fill="#C8102E"/>'
         '<path d="M9 9L21 21M21 9L9 21" stroke="#fff" stroke-width="3.2"/></svg>')
TICK = ('<svg class="x" viewBox="0 0 30 30"><circle cx="15" cy="15" r="14" fill="#1B6E3A"/>'
        '<path d="M8 15.5L13 20.5L22 10" stroke="#fff" stroke-width="3.2" fill="none"/></svg>')


def photo_src(f):
    if f.startswith("scene:"):
        return rel(scene(f[6:])), scene(f[6:])
    if "/" in f:
        return rel(B.p(f)), B.p(f)
    p = SRC / "composites" / f"{f}.png"
    return f"composites/{f}.png", p


def busy_photo():
    """A finished photo for the 'busy photo' misuse tile. Never a raw scene: those may still hold the
    magenta placeholder. Order: copy.json logo-misuse.photo, imagery photos, any composite, a pattern."""
    cands = [COPY.get("logo-misuse", {}).get("photo")] + [it[0] for it in COPY.get("imagery", {}).get("photos", [])]
    cands += sorted(f.stem for f in (SRC / "composites").glob("*.png") if not f.stem.endswith("-panel"))
    for c in cands:
        if c:
            s, real = photo_src(c)
            if real.exists():
                return f'<img class="fit" src="{s}">'
    return '<div style="position:absolute;inset:0;background:repeating-linear-gradient(35deg,#8a7a6a 0 9px,#c9b8a0 9px 15px,#556 15px 22px)"></div>'


def photo_grid(items, cols, rows=None):
    rows = rows or -(-len(items) // cols)
    w = (PW - (cols - 1) * GUT) / cols
    h = (PH - (rows - 1) * GUT) / rows
    out = ""
    for i, it in enumerate(items):
        f, cap = it[0], it[1] if len(it) > 1 else ""
        pos = it[2] if len(it) > 2 else "50% 50%"
        s, real = photo_src(f)
        inner = (f'<img class="fit" src="{s}" style="object-position:{pos}">' if real.exists()
                 else f'<div class="todo" style="position:absolute;inset:0;display:grid;place-items:center;color:#c00;font-weight:700">MISSING PHOTO {html.escape(f)}</div>')
        out += tile((i % cols) * (w + GUT), (i // cols) * (h + GUT), w, h, inner + (f'<div class="lbl">{html.escape(cap)}</div>' if cap else ""), MIST)
    return out


# ------------------------------------------------------------------------------------------- UI tokens
def derive_themes():
    """Light / Dark / Black UI themes from the brand colours, every text pair checked for 4.5:1+."""
    ok = darken_to("#2E8540", "#FFFFFF", 4.5)
    focus, focus_ink = "#FFD23F", "#111111"
    def theme(bg, fg, panel, action, dark):
        fg2 = mix(fg, bg, .28)
        while contrast(fg2, bg) < 4.5:
            fg2 = mix(fg2, fg, .2)
        if contrast(action, bg) < 4.5:
            action = darken_to(action, bg, 4.5) if not dark else mix(action, "#FFFFFF", .6)
        on_action = text_on(action, "#FFFFFF", "#111111")
        alert_fill = B.accent_text or "#B3261E"
        alert_text = alert_fill if not dark else mix(ACC, "#FFFFFF", .35)
        while contrast(alert_text, bg) < 4.5 and alert_text != "#FFFFFF":
            alert_text = mix(alert_text, "#FFFFFF" if dark else "#000000", .15)
        return {"bg": bg, "fg": fg, "fg2": fg2, "panel": panel, "line": mix(fg, bg, .78), "action": action,
                "action-h": mix(action, "#000000" if not dark else "#FFFFFF", .15), "on-action": on_action,
                "accent": ACC, "alert-fill": alert_fill, "on-alert": text_on(alert_fill), "alert-text": alert_text,
                "ok": ok if not dark else mix(ok, "#FFFFFF", .45), "focus": focus, "focus-ink": focus_ink}
    dark_bg = P if is_dark(P) else mix(P, "#000000", .75)
    t = {"Light": theme(WHITE, INK if contrast(INK, WHITE) >= 7 else "#111111", MIST, P, False),
         "Dark": theme(dark_bg, OFF, mix(dark_bg, "#FFFFFF", .07), mix(P, "#FFFFFF", .7), True),
         "Black": theme("#000000", OFF, "#111111", mix(P, "#FFFFFF", .7), True)}
    return t


TOKENS = read_tokens(B)          # {} unless design_system.tokens_css / tokens_json is set
IMPORTED = {}                    # theme -> role -> token name, for the verify data attributes


def import_themes(derived):
    """Themes of an existing design system: derived values as the base, mapped roles from the tokens."""
    if not TOKENS:
        return derived
    rmap = (B.c.get("design_system") or {}).get("map") or {}
    out = {}
    for tname, vals in TOKENS.items():
        low = tname.lower()
        base = dict(derived["Black"] if "black" in low else derived["Dark"] if ("dark" in low or "night" in low) else derived["Light"])
        IMPORTED[tname] = {}
        for role, var in rmap.items():
            v = vals.get(var.lstrip("-"))
            if v and re.fullmatch(r"#[0-9a-fA-F]{3,8}", v.strip()):
                base[role] = v.strip().upper(); IMPORTED[tname][role] = var.lstrip("-")
        out[tname] = base
    return out


THEMES = import_themes(derive_themes())
RADIUS = (B.c.get("ui") or {}).get("radius", 4)
TYPE_SCALE = (B.c.get("design_system") or {}).get("type_scale") or B.c.get("type_scale") or [
    ["Display", 56, 1.05, 700, "-0.015em", "Big words, short lines"], ["h1 page title", 40, 1.15, 700, "-0.01em", "Page title"],
    ["h2 section", 32, 1.2, 700, "-0.005em", "Section heading"], ["h3 sub-section", 25, 1.25, 700, "0", "Sub-section heading"],
    ["h4 / action", 20, 1.3, 700, "0", "Card heading"], ["Lead", 19, 1.55, 400, "0.01em", "A lead paragraph introduces the page."],
    ["Body", 17, 1.55, 400, "0.01em", "Body text. Check look-alikes: Il1 O0 rn m"], ["Small, hints", 15, 1.55, 400, "0.01em", "Hints and meta. The floor for running text."],
    ["Button", 16, 1.25, 700, "0.02em", "Save changes"], ["Label", 15, 1.4, 700, "0.02em", "Email address"],
    ["Eyebrow, uppercase", 14, 1.4, 700, "0.08em", "SECTION LABEL"], ["Mono (code)", 16, 1.55, 400, "0", "--action: " + P + ";"]]


TS_REFS = []   # per row: the token names used (size, line height, weight, tracking) or None


def _resolve_scale():
    base = TOKENS.get(next(iter(TOKENS))) if TOKENS else {}
    rows = []
    for name, size, lh, wgt, ls, sample in TYPE_SCALE:
        ref = lambda r: (r[2:] if isinstance(r, str) and r.startswith("--") else r) if isinstance(r, str) and (r.startswith("--") or r in base) else None
        TS_REFS.append([ref(size), ref(lh), ref(wgt), ref(ls)])
        rows.append([name, to_px(token_value(base, size)), token_value(base, lh), token_value(base, wgt), token_value(base, ls), sample])
    return rows


TYPE_SCALE = _resolve_scale()


def cs_vars(t):
    return ";".join(f"--{k}:{v}" for k, v in t.items()) + f";--radius:{RADIUS}px;--font:{SANS};--mono:{MONO}"


# ------------------------------------------------------------------------------------------- catalogue
PAGES_LIST = []


def add(slug, title, body, panel, section):
    PAGES_LIST.append(dict(slug=slug, title=tuple(COPY.get(slug, {}).get("title") or title), body=body, panel=panel, section=section))


CORE = ["primary-logo", "logomark", "clear-space", "colour-system", "brand-pattern", "typography", "signage", "stationery", "brand-mockups"]
STANDARD = ["cover", "contents", "primary-logo", "logomark", "wordmark", "logo-variations", "clear-space", "logo-misuse",
            "colour-system", "colour-combinations", "typography", "brand-pattern", "watermark", "components",
            "social-templates", "accessibility", "print-collateral", "stationery", "brand-mockups", "signage"]
FULL_EXCLUDE = {"brand-mockups"}
scope = B.scope


def want(slug):
    if isinstance(scope, list):
        return slug in scope
    if scope == "core":
        return slug in CORE
    if scope == "standard":
        return slug in STANDARD
    return slug not in FULL_EXCLUDE


def page(slug, section, title):
    """Decorator: build the page only if it is in scope."""
    def deco(fn):
        if want(slug):
            CUR["slug"] = slug
            add(slug, title, copy(slug), fn(), section)
        return fn
    return deco


def photo_page(slug, section, title, default_cols=3):
    if not want(slug):
        return
    c = COPY.get(slug, {})
    items = c.get("photos") or []
    if not items:
        panel = tile(0, 0, PW, PH, '<div class="todo" style="position:absolute;inset:0;display:grid;place-items:center;color:#c00;font-weight:700">TODO: list photos for this page in copy.json</div>', MIST)
    elif len(items) == 1:
        s, real = photo_src(items[0][0])
        pos = items[0][2] if len(items[0]) > 2 else "50% 50%"
        panel = tile(0, 0, PW, PH, f'<img class="fit" src="{s}" style="object-position:{pos}">' if real.exists()
                     else f'<div class="todo" style="color:#c00">MISSING PHOTO {items[0][0]}</div>', MIST)
    else:
        panel = photo_grid(items, c.get("cols", default_cols))
    add(slug, title, copy(slug), panel, section)


def divider_marker(name):
    if not (isinstance(scope, str) and scope == "core"):
        PAGES_LIST.append(dict(slug="part-" + re.sub(r"[^a-z]+", "-", name.lower()).strip("-"), title=None, body=None,
                               panel="__DIVIDER__" + name, section=name))


# =====================================================================================================
# COVER + CONTENTS
# =====================================================================================================
@page("cover", "Cover", (WM(), "Brand guidelines"))
def _():
    return tile(0, 0, PW, PH, logo("primary_on_dark", PW / 2 - 300, PH / 2 - 300 * aspect("primary_on_dark"), 600) +
                f'<div class="cap" style="color:{OFF}">{html.escape(B.name)} brand guidelines {YEAR}</div>', P)


@page("contents", "Cover", ("Brand book", "Contents"))
def _():
    return "__CONTENTS__"


# =====================================================================================================
# PART 1 IDENTITY
# =====================================================================================================
divider_marker("Identity")


@page("primary-logo", "Identity", ("Primary", "Logo"))
def _():
    h = (PH - GUT) // 2
    w = min(560, (h - 80) / aspect("primary"))
    return (tile(0, 0, PW, h, logo("primary_on_dark", PW / 2 - w / 2, h / 2 - w * aspect("primary") / 2, w, P, (640, 64)) +
                 f'<div class="cap" style="color:{OFF}">Primary logo on {html.escape(B.colours[0]["name"])}</div>', P) +
            tile(0, h + GUT, PW, h, logo("primary", PW / 2 - w / 2, h / 2 - w * aspect("primary") / 2, w, MIST, (640, 64 + h + GUT)) +
                 '<div class="cap">Primary logo on the light neutral</div>', MIST))


@page("logomark", "Identity", ("Logo", "mark"))
def _():
    tw, th = (PW - GUT) / 2, (PH - GUT) / 2
    w = min(340, (th - 110) / aspect("mark"))
    cells = [(P, "mark_on_dark", OFF, "Full colour on the primary colour", ""), (WHITE, "mark", PRIMARY_TEXT, "Full colour on white", "hair"),
             (MIST, "mark", PRIMARY_TEXT, "Full colour on the neutral", ""), (P, "mark_mono_white", OFF, "Single colour, white (one-colour processes)", "")]
    out = ""
    for i, (bg, k, fg, cap, cls) in enumerate(cells):
        x, y = (i % 2) * (tw + GUT), (i // 2) * (th + GUT)
        out += tile(x, y, tw, th, logo(k, tw / 2 - w / 2, th / 2 - w * aspect(k) / 2 - 18, w, bg, (640 + x, 64 + y)) +
                    f'<div class="cap" style="color:{fg}">{cap}</div>', bg, cls)
    return out


@page("wordmark", "Identity", ("Wordmark", WM()))
def _():
    acc = B.wm["accent"]
    rows = (f'<tr><td>Typeface</td><td>{html.escape(B.wm["family"])} {B.wm["weight"]}</td></tr><tr><td>Tracking</td><td class="mono">{B.wm["tracking"]}</td></tr>'
            + (f'<tr><td>Accent</td><td>"{html.escape(acc)}" in <span class="mono">{ACC}</span></td></tr>' if acc else "")
            + f'<tr><td>In text</td><td>{html.escape(B.name)}{" · " + B.domain if B.domain else ""}</td></tr>')
    return (tile(0, 0, PW, 420, f'<div style="position:absolute;left:0;right:0;top:130px;text-align:center">{WM(OFF, 130)}</div><div class="cap" style="color:{OFF}">On the primary colour</div>', P) +
            tile(0, 436, (PW - GUT) / 2, 516, f'<div style="position:absolute;left:0;right:0;top:190px;text-align:center">{WM(PRIMARY_TEXT, 84)}</div><div class="cap">On white</div>', WHITE, "hair") +
            tile((PW + GUT) / 2, 436, (PW - GUT) / 2, 516, f'<div style="position:absolute;left:40px;top:36px;right:40px"><div style="font-size:20px;font-weight:500;margin-bottom:18px">Construction</div>'
                 f'<div style="font-size:64px;line-height:1.1">{WM()}</div><table class="t" style="margin-top:26px">{rows}</table></div>', MIST))


@page("logo-variations", "Identity", ("Logo", "Variations"))
def _():
    vw, vh = (PW - 3 * GUT) / 4, (PH - GUT) / 2
    var = [(WHITE, "primary", "Primary, full colour", "Default on light grounds", "hair"), (P, "primary_on_dark", "Primary, on dark", "Default on dark grounds and photos", ""),
           (WHITE, "primary_mono", "Primary, single colour", "One-colour print, foil, emboss", "hair"), (P, "primary_mono_white", "Primary, single colour white", "One-colour reverse, etched glass", ""),
           (MIST, "mark", "Logomark, full colour", "Square and small spaces", ""), (P, "mark_mono_white", "Logomark, single colour white", "Embroidery, watermarks on dark", ""),
           (MIST, "mark_mono", "Logomark, single colour", "Watermarks, engraving, stamps", "")]
    out = ""
    for i, (bg, k, t1, t2, cls) in enumerate(var):
        x, y = (i % 4) * (vw + GUT), (i // 4) * (vh + GUT)
        fg = OFF if bg == P else PRIMARY_TEXT
        w = min(220, 260 / aspect(k))
        out += tile(x, y, vw, vh, logo(k, vw / 2 - w / 2, 60, w) + f'<div style="position:absolute;left:20px;bottom:18px;right:16px;color:{fg};font-size:14px;line-height:1.35"><b style="font-weight:500">{t1}</b><br><span style="opacity:.8">{t2}</span></div>', bg, cls)
    fav = "".join(f'<div style="position:absolute;left:{x}px;bottom:110px;text-align:center;width:{max(s, 60)}px"><img src="{rel(LG.svg("mark"))}" style="width:{s}px;height:{s * aspect("mark"):.0f}px;display:block;margin:0 auto"><div class="mono" style="font-size:12px;margin-top:6px">{s}px</div></div>'
                  for x, s in ((24, 16), (90, 32), (160, 48)))
    fav += f'<div style="position:absolute;left:{vw - 132}px;top:40px;width:108px;height:108px;border-radius:24px;background:#fff;box-shadow:inset 0 0 0 1px #D5D8E2">{logo("mark", 19, 54 - 35 * aspect("mark"), 70)}</div>'
    out += tile(3 * (vw + GUT), vh + GUT, vw, vh, fav + '<div style="position:absolute;left:20px;bottom:18px;right:16px;font-size:14px;line-height:1.35"><b style="font-weight:500">Favicon and app icon</b><br><span style="opacity:.8">Mark, full colour; white rounded tile</span></div>', MIST)
    return out


CS = B.c.get("clear_space") or {}


@page("clear-space", "Identity", ("Clear", "Space"))
def _():
    def clear_svg(key, label):
        bx0, by0, bx1, by1 = LG.bbox(key)
        X = CS.get("x") or round((bx1 - bx0) / 10, 2)
        mult = CS.get("multiple", 2)
        pad, m = mult * X, X * 1.2
        vx0, vy0 = bx0 - pad - m, by0 - pad - m
        vw_, vh_ = (bx1 - bx0) + 2 * pad + 2 * m + X * 3, (by1 - by0) + 2 * (pad + m) + X
        fs = X * 0.36
        gl, sw = "#9aa0b4", X * 0.03
        g = []
        for gd in CS.get("guides", []):
            g.append(f'<line x1="{bx0 - pad}" x2="{bx1 + pad}" y1="{gd["y"]}" y2="{gd["y"]}" stroke="{gl}" stroke-width="{sw}"/>')
            g.append(f'<text x="{bx1 + pad + X * .2}" y="{gd["y"] + fs / 3}" font-family="{B.mono["family"]}" font-size="{fs}" fill="#6b7186">{html.escape(gd["label"])}</text>')
        for xx in (bx0, bx1):
            g.append(f'<line x1="{xx}" x2="{xx}" y1="{by0 - pad}" y2="{by1 + pad}" stroke="{gl}" stroke-width="{sw}"/>')
        for yy in (by0, by1):
            g.append(f'<line x1="{bx0 - pad}" x2="{bx1 + pad}" y1="{yy}" y2="{yy}" stroke="{gl}" stroke-width="{sw}"/>')
        g.append(f'<rect x="{bx0 - pad}" y="{by0 - pad}" width="{bx1 - bx0 + 2 * pad}" height="{by1 - by0 + 2 * pad}" fill="none" stroke="{PRIMARY_TEXT}" stroke-width="{X * .045}" stroke-dasharray="{X * .2} {X * .13}"/>')
        for cx, cy in ((bx0 - pad, by0 - pad), (bx1, by0 - pad), (bx0 - pad, by1), (bx1, by1)):
            for i in range(int(mult)):
                for j in range(int(mult)):
                    g.append(f'<rect x="{cx + i * X}" y="{cy + j * X}" width="{X}" height="{X}" fill="{PRIMARY_TEXT}" fill-opacity="0.06" stroke="{PRIMARY_TEXT}" stroke-width="{X * .022}"/>')
                    g.append(f'<text x="{cx + i * X + X / 2}" y="{cy + j * X + X * .62}" text-anchor="middle" font-family="{B.mono["family"]}" font-size="{X * .3}" fill="{PRIMARY_TEXT}">x</text>')
        g.append(f'<text x="{bx0 - pad}" y="{by1 + pad + X * .9}" font-family="{B.sans["family"]}" font-weight="500" font-size="{X * .45}" fill="{PRIMARY_TEXT}">{label} · x = {html.escape(CS.get("x_label", "one tenth of the mark width"))}</text>')
        return f'<svg viewBox="{vx0} {vy0} {vw_} {vh_}" style="position:absolute;inset:24px;width:calc(100% - 48px);height:calc(100% - 48px)"><g>{LG.inline(key)}</g>{"".join(g)}</svg>'
    hw = (PW - GUT) / 2
    return (tile(0, 0, hw, PH, clear_svg("primary", "Primary logo"), MIST) +
            tile(hw + GUT, 0, hw, PH, clear_svg("mark", "Logomark"), MIST))


@page("logo-misuse", "Identity", ("Logo", "Misuse"))
def _():
    vb = " ".join(f"{v}" for v in LG.vb("mark"))
    def mis(inner, style="", defs=""):
        return f'<svg viewBox="{vb}" style="position:absolute;left:35px;top:30px;width:160px;height:{160 * aspect("mark"):.0f}px;overflow:visible;{style}"><defs>{defs}</defs>{inner}</svg>'
    accent_el = re.compile(r'<(path|rect|circle|ellipse|polygon|polyline|line)\b[^>]*' + re.escape(ACC) + r'[^>]*/>', re.I)
    M = lambda **k: LG.inline("mark", **k)
    off1, off2 = "#2A9D8F", "#F4A261"
    tiles = [("Don't stretch or squash", mis(f'<g style="transform:scale(1.35,.7);transform-origin:50% 50%;transform-box:fill-box">{M()}</g>')),
             ("Don't rotate", mis(f'<g style="transform:rotate(-18deg);transform-origin:50% 50%;transform-box:fill-box">{M()}</g>')),
             ("Don't use other colours", mis(M(swaps=[(P, off1), (ACC, off2)])))]
    if LG.accent_in_mark:
        tiles += [("Don't recolour in the accent", mis(M(swaps=[(P, ACC)]))),
                  ("Don't remove the accent part", mis(accent_el.sub("", M()))),
                  ("Don't split the mark apart", mis(accent_el.sub(lambda m: m.group(0)[:-2] + ' transform="translate(-30 30)"/>', M())))]
    else:
        tiles += [("Don't recolour in the accent", mis(M(swaps=[(P, ACC)]))),
                  ("Don't use a tint of the colour", mis(f'<g opacity=".35">{M()}</g>'))]
    tiles += [("Don't outline", mis(f'<g style="filter:none" class="ol">{M()}</g>', defs='<style>.ol *{fill:none!important;stroke:' + P + ';stroke-width:3px}</style>')),
              ("Don't add shadows or effects", mis(f'<g style="filter:drop-shadow(6px 8px 4px rgba(0,0,0,.45)) blur(.4px)">{M()}</g>')),
              ("Don't retype the name as the logo", f'<div style="position:absolute;left:0;right:0;top:80px;text-align:center;font:italic 700 40px Georgia,serif;color:{P}">{html.escape(B.name.split()[0])}</div>'),
              ("Don't place on busy photos", busy_photo() + logo("mark_on_dark", 50, 40, 130)),
              ("Don't go below minimum size", logo("primary", 104, 100, 22)),
              ("Don't crowd it in a shape", f'<div style="position:absolute;left:45px;top:22px;width:150px;height:150px;border:8px solid {P};border-radius:50%"></div>' + logo("mark", 58, 97 - 62 * aspect("mark"), 124)),
              ("Don't use a low-contrast ground", f'<div style="position:absolute;inset:0 0 38px 0;background:{mix(P, "#FFFFFF", .25)}"></div>' + logo("mark", 50, 30, 130))]
    if B.wm["accent"]:
        tiles.append(("Don't drop the wordmark accent", f'<div style="position:absolute;left:0;right:0;top:92px;text-align:center"><span class="wm" style="font-size:34px;color:{P}">{html.escape(B.wm["text"])}</span></div>'))
    if B.domain:
        tiles.append(("Don't style the domain", f'<div style="position:absolute;left:0;right:0;top:96px;text-align:center;font-size:26px;font-weight:700;color:{ACC};font-style:italic">{html.escape(B.domain)}</div>'))
    tiles = tiles[:15]
    mw_, mh_ = (PW - 4 * GUT) / 5, (PH - 2 * GUT) / 3
    return "".join(tile((i % 5) * (mw_ + GUT), (i // 5) * (mh_ + GUT), mw_, mh_, inner + CROSS + f'<div class="dont">{lab}</div>', MIST)
                   for i, (lab, inner) in enumerate(tiles))


@page("logo-placement", "Identity", ("Logo", "Placement"))
def _():
    def frame(x, y, w, h, bg, key, lx, ly, lw, label, spec, margin):
        inner = logo(key, lx, ly, lw) + f'<div style="position:absolute;left:{margin}px;top:{margin}px;right:{margin}px;bottom:{margin}px;border:1px dashed #9aa0b4"></div>'
        return (tile(x, y, w, h, inner, bg, "hair" if bg != P else "") +
                f'<div style="position:absolute;left:{x}px;top:{y + h + 8}px;width:{w + 60}px;font-size:13px;line-height:1.35"><b style="font-weight:500">{label}</b><br><span class="mono" style="font-size:12px;color:#6b7186">{spec}</span></div>')
    a4w, k = 400 * 210 / 297, 400 / 297
    s_m, s_s, s_d, s_b, s_x = 400 / 1080, 400 / 1920, 560 / 1920, 560 / 1584, 560 / 1500
    out = frame(0, 0, a4w, 400, WHITE, "primary", 20 * k, 20 * k, 34 * k, "A4 document", "primary logo 34 mm wide · margin 20 mm", 20 * k)
    out += frame(a4w + 40, 0, 400, 400, P, "mark_on_dark", 400 - 64 * s_m - 165 * s_m, 400 - 64 * s_m - 165 * s_m * aspect("mark"), 165 * s_m, "Social square 1080 × 1080", "mark 165 px · 64 px margin, bottom right", 64 * s_m)
    out += frame(a4w + 480, 0, 1080 * s_s, 400, P, "primary_on_dark", 1080 * s_s / 2 - 110 * s_s, 260 * s_s, 220 * s_s, "Story 1080 × 1920", "primary 220 px · top centre, below the 250 px UI zone", 120 * s_s)
    out += frame(0, 500, 560, 315, WHITE, "mark", 560 - 64 * s_d - 130 * s_d, 315 - 64 * s_d - 130 * s_d * aspect("mark"), 130 * s_d, "Slide 16:9 (1920 × 1080)", "mark 130 px · 64 px margin, bottom right", 64 * s_d)
    out += frame(600, 500, 560, 396 * s_b, P, "primary_on_dark", 560 - 64 * s_b - 300 * s_b, (396 * s_b - 300 * s_b * aspect("primary")) / 2, 300 * s_b, "LinkedIn banner 1584 × 396", "primary 300 px · right; the profile photo covers bottom left", 64 * s_b)
    out += frame(600, 720, 560, 500 * s_x, MIST, "mark", 560 - 60 * s_x - 170 * s_x, (500 * s_x - 170 * s_x * aspect("mark")) / 2, 170 * s_x, "X header 1500 × 500", "mark 170 px · right, vertically centred", 60 * s_x)
    return out


# =====================================================================================================
# PART 2 COLOUR & TYPE
# =====================================================================================================
divider_marker("Colour & Type")


@page("colour-system", "Colour & Type", ("Colour", "System"))
def _():
    n = len(B.colours)
    shares = [max(float(c.get("share", 100 / n)), 8) for c in B.colours]
    avail = PW - (n - 1) * GUT
    out, x = "", 0
    for c, s in zip(B.colours, shares):
        w = avail * s / sum(shares)
        hx = c["hex"].upper(); r_, g_, b_ = rgb(hx); c_, m_, y_, k_ = cmyk(hx)
        fg = text_on(hx, "#FFFFFF", "#111111")
        out += tile(x, 0, w, PH, f'<div style="position:absolute;left:24px;right:16px;bottom:28px;color:{fg}"><div style="font-size:{30 if w > 300 else 22}px;font-weight:500">{html.escape(c["name"])}</div>'
                    f'<div style="font-size:14px;line-height:1.4;margin:8px 0 18px;opacity:.85">{html.escape(c.get("role", ""))}</div>'
                    f'<div class="mono" style="font-size:{15 if w > 200 else 13}px;line-height:1.65">HEX {hx}<br>RGB {r_} {g_} {b_}<br>CMYK ≈ {c_} {m_} {y_} {k_}</div></div>', hx, "hair" if contrast(hx, "#FFFFFF") < 1.2 else "")
        x += w + GUT
    return out


def pairs():
    cols = [(c["name"], c["hex"].upper()) for c in B.colours] + [("Ink", INK)]
    ps = [(a, b, contrast(ah, bh), ah, bh) for a, ah in cols for b, bh in cols if a != b]
    good = sorted([p for p in ps if p[2] >= 4.5], key=lambda p: -p[2])
    bad = sorted([p for p in ps if p[2] < 4.5], key=lambda p: (ACC not in (p[3], p[4]), -p[2]))
    return good[:6], bad[:6]


@page("colour-combinations", "Colour & Type", ("Proportions &", "Combinations"))
def _():
    x, bar = 0, ""
    tot = sum(float(c.get("share", 1)) for c in B.colours)
    for c in B.colours:
        w = PW * float(c.get("share", 1)) / tot
        bar += tile(x, 0, w, 120, f'<div class="cap" style="color:{text_on(c["hex"])}">{html.escape(c["name"])} ≈ {round(100 * float(c.get("share", 1)) / tot)}%</div>' if w > 150 else "", c["hex"], "hair")
        x += w
    good, bad = pairs()
    pw_ = (PW - 5 * GUT) / 6
    out = bar
    for row, (lst, ok) in enumerate(((good, True), (bad, False))):
        for i, (fa, ba, r_, fg, bg) in enumerate(lst):
            out += tile(i * (pw_ + GUT), 140 + row * 410, pw_, 394, f'<div style="position:absolute;left:18px;top:24px;font-size:54px;font-weight:500;color:{fg}">Aa</div>'
                        f'<div style="position:absolute;left:18px;top:110px;font-size:15px;color:{fg};line-height:1.4">Body text<br>reads {"clearly" if ok else "poorly"}</div>'
                        f'<div class="mono" style="position:absolute;left:18px;bottom:16px;right:12px;font-size:13px;color:{fg}">{html.escape(fa)} on {html.escape(ba)}<br>{r_:.1f}:1 {grade(r_)}</div>' + (TICK if ok else CROSS), bg, "hair")
    return out


def weights(fam):
    return sorted(int(w) for w in (fam.get("files") or {"400": 1, "700": 1}))


@page("typography", "Colour & Type", ("Brand", "Typography"))
def _():
    th1, bw = 600, (PW - GUT) / 2
    names = {300: "Light", 400: "Regular", 500: "Medium", 600: "Semibold", 700: "Bold", 800: "Extrabold"}
    ws = "".join(f'<span style="font-weight:{w}">{names.get(w, w)} {w}</span>' for w in weights(B.sans))
    return (tile(0, 0, PW, th1, f"""<div style="position:absolute;left:48px;top:40px;font-size:22px;font-weight:500">{html.escape(B.sans['family'])}</div>
  <div style="position:absolute;left:48px;top:68px;font:400 14px {MONO};opacity:.7">{html.escape(B.sans.get('licence', ''))}</div>
  <div style="position:absolute;left:30px;top:90px;font-size:330px;font-weight:{weights(B.sans)[0]};line-height:1;letter-spacing:-.02em">Aa</div>
  <div style="position:absolute;left:560px;top:120px;right:48px;font-size:33px;line-height:1.35">ABCDEFGHIJKLMNOPQRSTUVWXYZ<br>abcdefghijklmnopqrstuvwxyz<br>0123456789 &amp; @ . , : ; ! ? ( ) / – —</div>
  <div style="position:absolute;left:48px;right:48px;bottom:40px;display:flex;gap:56px;font-size:30px;border-top:1px solid rgba(255,255,255,.25);padding-top:24px">{ws}</div>""", P, extra=f"color:{ON_P}") +
            tile(0, th1 + GUT, bw, PH - th1 - GUT, f"""<div style="position:absolute;left:40px;top:32px;font-size:20px;font-weight:500">{html.escape(B.mono['family'])}</div>
  <div class="mono" style="position:absolute;left:40px;top:72px;font-size:56px;line-height:1">Aa 0123</div>
  <div class="mono" style="position:absolute;left:40px;top:150px;font-size:18px;line-height:1.7">{'  '.join(c['hex'].upper() for c in B.colours[:4])}<br>{html.escape(B.domain)}</div>""", MIST) +
            tile(bw + GUT, th1 + GUT, bw, PH - th1 - GUT, f"""<div style="position:absolute;left:40px;top:40px;font-size:20px;font-weight:500">Name and domain</div>
  <div style="position:absolute;left:40px;top:96px;font-size:56px">{WM()}</div>
  <div style="position:absolute;left:40px;top:190px;font-size:17px;line-height:1.6;color:#333">In a sentence: {html.escape(B.name)} …{' · Domain: ' + B.domain if B.domain else ''}</div>""", WHITE, "hair"))


@page("type-hierarchy", "Colour & Type", ("Type", "Hierarchy"))
def _():
    a4 = f"""<div style="position:absolute;left:40px;top:40px;width:420px;height:594px;background:#fff;box-shadow:0 0 0 1px #D5D8E2;padding:34px;color:{PRIMARY_TEXT}">
 {logo('primary', 30, 26, 60)}
 <div style="margin-top:{40 + 60 * aspect('primary'):.0f}px;font-size:27px;font-weight:500;line-height:1.1">Document title</div>
 <div style="font-size:13px;font-weight:{weights(B.sans)[0]};line-height:1.35;margin-top:6px;color:#333">Subtitle</div>
 <div style="font-size:9.5px;font-weight:500;letter-spacing:.08em;margin-top:22px;color:#555">SECTION LABEL</div>
 <div style="font-size:14px;font-weight:500;margin-top:4px">Heading two</div>
 {''.join(f'<div style="height:5px;margin-top:6px;background:#C9CDD9;width:{w}%"></div>' for w in (100, 96, 100, 92, 98, 60))}
 <div style="position:absolute;left:34px;bottom:22px;font-size:7.5px;color:#555">{WM(PRIMARY_TEXT, 7.5)}{' · ' + B.domain if B.domain else ''}</div></div>"""
    prt = B.c.get("print_type") or [["Title", "28 / 31 pt", "Medium 500 · −0.01em"], ["Subtitle, display", "14 / 19 pt", "Light or Regular · 0"],
                                    ["Heading 2", "14 / 18 pt", "Medium 500 · 0"], ["Body", "10 / 15 pt", "Regular 400 · +0.01em"],
                                    ["Label, uppercase", "8 / 11 pt", "Medium 500 · +0.08em"], ["Footer, captions", "8 / 11 pt", "Regular 400"],
                                    ["Codes", "9 / 13 pt", B.mono["family"] + " 400"]]
    ptab = '<table class="t" style="font-size:13px"><tr><th>Print (A4)</th><th>Size / leading</th><th>Weight · tracking</th></tr>' + "".join(f"<tr><td>{a}</td><td>{b}</td><td>{c}</td></tr>" for a, b, c in prt) + "</table>"
    dtab = '<table class="t" style="font-size:13px"><tr><th>Digital</th><th>Size / line</th><th>Weight · tracking</th></tr>' + "".join(f"<tr><td>{r[0]}</td><td>{r[1]} px / {r[2]}</td><td>{r[3]} · {r[4]}</td></tr>" for r in TYPE_SCALE[1:9]) + "</table>"
    return (tile(0, 0, 500, PH, a4 + '<div class="lbl">A4 at 50%</div>', MIST) +
            tile(516, 0, PW - 516, PH, f'<div style="position:absolute;left:36px;right:36px;top:36px">{ptab}<div style="height:36px"></div>{dtab}</div>', WHITE, "hair"))


PAT = B.c.get("pattern") or {}


@page("brand-pattern", "Colour & Type", ("Brand", "Pattern"))
def _():
    vx, vy, vw, vh = LG.vb("mark_on_dark")
    sym = f'<symbol id="mk" viewBox="{vx} {vy} {vw} {vh}" overflow="visible">{LG.inline("mark_on_dark")}</symbol>'
    m = PAT.get("motif_px", 60); gap = PAT.get("gap", 1.9)
    mh = m * vh / vw
    cw, ch = m * gap, mh * gap
    lw = 704
    nc = int((lw - m) // cw) + 1; x0 = (lw - ((nc - 1) * cw + m)) / 2
    nr = int((PH - mh - ch / 2) // ch) + 1; y0 = (PH - ((nr - 1) * ch + mh + ch / 2)) / 2
    uses = "".join(f'<use href="#mk" x="{x0 + c * cw:.1f}" y="{y0 + (ch / 2 if c % 2 else 0) + r * ch:.1f}" width="{m:.1f}" height="{mh:.1f}"/>' for c in range(nc) for r in range(nr))
    psvg = f'<svg width="{lw}" height="{PH}" style="position:absolute;inset:0"><defs>{sym}</defs><rect width="{lw}" height="{PH}" fill="{P}"/>{uses}</svg>'
    # repeat tile for production: two columns, half-drop, whole marks
    tw_, th_ = 2 * cw, ch
    tsvg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{tw_:.1f}" height="{th_:.1f}" viewBox="0 0 {tw_:.1f} {th_:.1f}"><defs>{sym}</defs>'
            f'<rect width="{tw_:.1f}" height="{th_:.1f}" fill="{P}"/>'
            f'<use href="#mk" x="{(cw - m) / 2:.1f}" y="{(ch - mh) / 2:.1f}" width="{m}" height="{mh:.1f}"/>'
            + "".join(f'<use href="#mk" x="{cw + (cw - m) / 2:.1f}" y="{(ch - mh) / 2 + d:.1f}" width="{m}" height="{mh:.1f}"/>' for d in (ch / 2, -ch / 2)) + "</svg>")
    (OUT / "assets").mkdir(exist_ok=True)
    (OUT / "assets" / "pattern-tile.svg").write_text(tsvg)
    (SRC / "pattern.html.part").write_text(psvg)     # verify.py reads the motif symbol from here
    rw = PW - lw - GUT
    bx0, by0, bx1, by1 = LG.bbox("mark_on_dark")
    crop = PAT.get("crop") or [bx0 + (bx1 - bx0) * .55, by0 + (by1 - by0) * .5, 2.6]   # centre x, y (viewBox units), zoom
    S = crop[2] * PH / (by1 - by0)
    big_w = vw * S
    left = rw / 2 - (crop[0] - vx) * S; top = PH / 2 - (crop[1] - vy) * S
    return (tile(0, 0, lw, PH, psvg + '<div class="lbl">Pattern: complete marks, half-drop</div>') +
            tile(lw + GUT, 0, rw, PH, logo("mark_on_dark", left, top, big_w) + f'<div class="cap" style="color:{OFF}">Cropped mark, master artwork</div>', P))


@page("watermark", "Colour & Type", ("Brand", "Watermark"))
def _():
    WMD = OUT / "watermark"
    a4h_ = 880; a4w_ = a4h_ * 210 / 297
    lines = "".join(f'<div style="height:9px;margin:11px 0;background:#cfd3de;width:{w}%"></div>' for w in (100, 97, 100, 94, 99, 72, 0, 100, 96, 100, 98, 88, 100, 93, 64, 0, 100, 99, 95))
    a4page = f"""<div style="position:absolute;left:24px;top:36px;width:{a4w_:.0f}px;height:{a4h_}px;background:#fff;box-shadow:0 0 0 1px #D5D8E2">
 <img src="{rel(WMD / 'watermark-a4.svg')}" style="position:absolute;inset:0;width:100%;height:100%">
 {logo('primary', 40, 36, 90)}
 <div style="position:absolute;left:56px;right:56px;top:{60 + 90 * aspect('primary'):.0f}px;color:#111">
  <div style="font-size:22px;font-weight:500;color:{PRIMARY_TEXT}">Document with watermark</div>{lines}</div>
 <div style="position:absolute;left:56px;bottom:30px;font-size:10px;color:#555">{WM(PRIMARY_TEXT, 10)}{' · ' + B.domain if B.domain else ''}</div></div>"""
    ph_w, ph_h = PW - a4w_ - 48 - GUT, (PH - GUT) / 2
    wp = (B.c.get("watermark") or {}).get("photo")
    bgimg = f'<img class="fit" src="{photo_src(wp)[0]}">' if wp and photo_src(wp)[1].exists() else f'<div style="position:absolute;inset:0;background:linear-gradient(135deg,{mix(P, "#000000", .3)},{mix(P, "#FFFFFF", .2)})"></div>'
    cm_w = 130
    photo_ex = bgimg + f'<img src="{rel(WMD / "watermark-corner-white.png")}" style="position:absolute;right:28px;bottom:28px;width:{cm_w}px">'
    vx, vy, vw, vh = LG.vb("mark_mono")
    proof = (f'<svg width="{ph_w:.0f}" height="{ph_h:.0f}" style="position:absolute;inset:0"><defs><symbol id="mkn" viewBox="{vx} {vy} {vw} {vh}">{LG.inline("mark_mono")}</symbol>'
             f'<pattern id="pp" patternUnits="userSpaceOnUse" width="150" height="{40 + 80 * vh / vw:.0f}"><use href="#mkn" x="35" y="20" width="80" height="{80 * vh / vw:.0f}" opacity="0.08"/></pattern></defs>'
             f'<rect width="100%" height="100%" fill="#fff"/><rect width="100%" height="100%" fill="url(#pp)"/></svg>'
             f'<div style="position:absolute;left:34px;top:34px;right:34px;color:#111;font-size:14px;line-height:1.6"><b style="font-weight:500;font-size:18px;color:{PRIMARY_TEXT}">PROOF · not for release</b><br>Tiled complete single-colour marks at 8%.</div>')
    return (tile(0, 0, a4w_ + 48, PH, a4page + '<div class="lbl">A4, single-colour mark 5%, centred</div>', MIST) +
            tile(a4w_ + 48 + GUT, 0, ph_w, ph_h, photo_ex + '<div class="lbl">Photo: white mark 30%, corner</div>') +
            tile(a4w_ + 48 + GUT, ph_h + GUT, ph_w, ph_h, proof + '<div class="lbl">Proof: tiled marks 8%</div>', WHITE, "hair"))


# =====================================================================================================
# PART 3 DIGITAL (generated from the brand; an existing design system is optional)
# =====================================================================================================
divider_marker("Digital")
DS = B.c.get("design_system") or {}
SHOTS = B.p(DS["screenshots_dir"]) if DS.get("screenshots_dir") else None


@page("ui-type-scale", "Digital", ("Type", "Scale"))
def _():
    lad = ""
    for (name, size, lh, wgt, ls, sample), refs in zip(TYPE_SCALE, TS_REFS):
        fam = MONO if "Mono" in name else SANS
        data = "".join(f' data-{k}-token="{r}" data-{k}="{html.escape(str(v))}"' for k, r, v in zip(("size", "lh", "weight", "ls"), refs, (size, lh, wgt, ls)) if r)
        lad += (f'<div class="ts-row"{data} style="display:grid;grid-template-columns:300px 1fr;align-items:baseline;border-bottom:1px solid #D5D8E2;padding:9px 0">'
                f'<div style="font-size:13px;line-height:1.35"><b style="font-weight:500">{name}</b><br><span class="mono" style="color:#555">{size:g} px · {lh} · {wgt} · {ls}</span></div>'
                f'<div style="font-family:{fam};font-size:{size}px;line-height:{lh};font-weight:{wgt};letter-spacing:{ls};color:#111;white-space:nowrap;overflow:hidden">{html.escape(sample)}</div></div>')
    return tile(0, 0, PW, PH, f'<div style="position:absolute;left:36px;right:36px;top:24px;border-top:2px solid #111">{lad}</div>', WHITE, "hair")


ROLE_LABELS = [("bg", "Page", None), ("fg", "Text", "bg"), ("fg2", "Secondary text", "bg"), ("panel", "Panel", None), ("line", "Dividers", None),
               ("action", "Action (buttons, links)", "bg"), ("action-h", "Action hover", None), ("on-action", "Text on action", "action"),
               ("accent", "Brand accent (no text)", None), ("alert-fill", "Alert fill", None), ("on-alert", "Text on alert fill", "alert-fill"),
               ("alert-text", "Alert words", "bg"), ("ok", "Success", "bg"), ("focus", "Focus", None), ("focus-ink", "Focus ring ink", "focus")]


@page("ui-colour", "Digital", ("Digital", "Colour"))
def _():
    tn = list(THEMES); cw3 = (PW - (len(tn) - 1) * GUT) / len(tn); out = ""
    for i, name in enumerate(tn):
        t = THEMES[name]; rows = ""
        for k, lab, against in ROLE_LABELS:
            r = f"{contrast(t[k], t[against]):.2f} {grade(contrast(t[k], t[against]))}" if against else ""
            tokn = IMPORTED.get(name, {}).get(k)
            data = f' data-theme="{name}" data-role="{k}" data-token="{tokn}" data-hex="{t[k]}"' if tokn else ""
            rows += (f'<div class="tok-row"{data} style="display:grid;grid-template-columns:26px 1fr auto;gap:8px;align-items:center;padding:4px 0;border-bottom:1px solid rgba(128,128,128,.25)">'
                     f'<span style="width:26px;height:26px;background:{t[k]};box-shadow:0 0 0 1px rgba(128,128,128,.5)"></span>'
                     f'<span style="font-size:12.5px;line-height:1.2">{lab}<br><span class="mono" style="opacity:.8">{t[k]}</span></span><span class="mono" style="font-size:12px">{r}</span></div>')
        out += tile(i * (cw3 + GUT), 0, cw3, PH, f'<div style="position:absolute;left:18px;right:18px;top:18px;color:{t["fg"]}"><div style="font-size:20px;font-weight:700;margin-bottom:8px">{name}</div>{rows}</div>', t["bg"], "hair")
    return out


@page("space-layout-shape", "Digital", ("Space, Layout", "& Shape"))
def _():
    t = THEMES["Light"]
    sp = "".join(f'<div style="display:grid;grid-template-columns:70px 1fr;align-items:center;height:36px;border-bottom:1px solid #D5D8E2;font-size:13px"><span class="mono">{v} px</span><i style="display:block;height:12px;width:{v * 4}px;background:{t["action"]}"></i></div>' for v in (4, 8, 12, 16, 24, 32, 48, 64, 96))
    layout = "".join(f"<tr><td>{a}</td><td>{b}</td></tr>" for a, b in (B.c.get("ui") or {}).get("layout", [
        ["Content width", "1200 px max, 12 columns"], ["Gutter", "32 px (16 px on phones)"], ["Breakpoints", "640 · 960 · 1200"],
        ["Line length", "70 characters max"], ["Corner radius", f"{RADIUS} px on controls and cards"], ["Elevation", "borders, not shadows"],
        ["Focus", "3 px focus outline + ink ring"], ["Targets", "44 × 44 px minimum"]]))
    ctrl = "".join(f'<div style="display:inline-flex;align-items:center;justify-content:center;height:{h}px;padding:0 18px;margin:0 12px 12px 0;background:{t["action"]};color:{t["on-action"]};border-radius:{RADIUS}px;font-weight:700;font-size:15px;vertical-align:bottom">{h} px</div>' for h in (40, 44, 48, 64))
    return (tile(0, 0, 590, PH, f'<div style="position:absolute;left:24px;right:24px;top:20px"><div style="font-size:16px;font-weight:500;margin-bottom:8px">Spacing scale (4 px base)</div>{sp}'
                 f'<div style="font-size:16px;font-weight:500;margin:36px 0 12px">Control heights</div>{ctrl}</div>', WHITE, "hair") +
            tile(606, 0, 610, PH, f'<div style="position:absolute;left:24px;right:24px;top:20px"><div style="font-size:16px;font-weight:500;margin-bottom:8px">Layout and shape</div><table class="t">{layout}</table></div>', WHITE, "hair"))


def comp_sheet(t, part):
    v = cs_vars(t)
    parts = {
        "buttons": '<div class="row"><span class="btn">Save changes</span><span class="btn sec">Cancel</span><span class="btn ghost">Learn more</span></div>'
                   '<div class="row"><span class="btn danger">Delete</span><span class="btn focus">Focused</span><span class="btn" disabled>Disabled</span></div>',
        "inputs": '<label>Email address</label><div class="hint">We only use it to reply.</div><div class="in" style="line-height:40px">name@example.com</div>'
                  '<label style="margin-top:16px">Phone</label><div class="in err"></div><div class="err-msg">Enter a phone number</div>',
        "choices": '<div class="choice on"><i></i>Standard delivery</div><div class="choice"><i></i>Express delivery</div><div class="row" style="margin-top:12px"><span class="tag">Tag</span><span class="tag">Filter</span></div>',
        "cards": '<div class="card"><h4>Card heading</h4><div style="color:var(--fg2)">Supporting text in the secondary colour.</div></div>'
                 '<div class="alert" style="margin-top:14px">Alert: something needs attention</div><div class="ok" style="margin-top:10px">Success: changes saved</div>',
        "tabs": '<div class="tabs"><span class="on">Overview</span><span>Details</span><span>History</span></div>',
    }
    return f'<div class="cs" style="{v};position:absolute;inset:0;padding:28px">{parts[part]}</div>'


@page("components", "Digital", ("UI", "Components"))
def _():
    if SHOTS and (DS.get("components")):
        tiles = DS["components"]   # [[png name, label], ...] screenshots from capture_ui.py
        return photo_grid([[str(pathlib.Path(DS["screenshots_dir"]) / f"{n}.png"), lab, "0 0"] for n, lab in tiles], 2)
    L, D = THEMES["Light"], THEMES["Dark"]
    r1, r2 = 330, 300
    return (tile(0, 0, 600, r1, comp_sheet(L, "buttons") + '<div class="lbl">Buttons</div>', L["bg"], "hair") +
            tile(616, 0, 600, r1, comp_sheet(L, "cards") + '<div class="lbl">Cards and status</div>', L["bg"], "hair") +
            tile(0, r1 + GUT, 600, r2, comp_sheet(L, "inputs") + '<div class="lbl">Inputs</div>', L["bg"], "hair") +
            tile(616, r1 + GUT, 600, r2, comp_sheet(L, "choices") + '<div class="lbl">Choices</div>', L["bg"], "hair") +
            tile(0, r1 + r2 + 2 * GUT, 600, PH - r1 - r2 - 2 * GUT, comp_sheet(L, "tabs") + '<div class="lbl">Tabs</div>', L["bg"], "hair") +
            tile(616, r1 + r2 + 2 * GUT, 600, PH - r1 - r2 - 2 * GUT, comp_sheet(D, "buttons") + '<div class="lbl">Dark theme</div>', D["bg"]))


ICONS = {  # simple 24 px line icons, drawn here (stroke = currentColor)
    "arrow-right": "M4 12h15M13 6l6 6-6 6", "check": "M4 12.5l5 5L20 6.5", "close": "M6 6l12 12M18 6L6 18", "plus": "M12 4v16M4 12h16",
    "search": "M10.5 4a6.5 6.5 0 1 0 0 13a6.5 6.5 0 1 0 0-13M15.5 15.5L20 20", "menu": "M4 6h16M4 12h16M4 18h16",
    "mail": "M3 6h18v12H3zM3 6l9 7 9-7", "phone": "M6 3h4l2 5-3 2a11 11 0 0 0 5 5l2-3 5 2v4a2 2 0 0 1-2 2A17 17 0 0 1 4 5a2 2 0 0 1 2-2",
    "download": "M12 4v11M7 10l5 5 5-5M5 20h14", "info": "M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18M12 11v6M12 7.5v.5",
    "alert": "M12 3L2 20h20zM12 10v4M12 17v.5", "user": "M12 4a4 4 0 1 0 0 8a4 4 0 1 0 0-8M4 21a8 8 0 0 1 16 0",
    "calendar": "M4 6h16v14H4zM4 10h16M8 3v4M16 3v4", "home": "M3 11l9-7 9 7M5 9.5V20h14V9.5", "settings": "M12 9a3 3 0 1 0 0 6a3 3 0 1 0 0-6M12 2v3M12 19v3M2 12h3M19 12h3M5 5l2 2M17 17l2 2M5 19l2-2M17 7l2-2",
    "external": "M14 4h6v6M20 4l-9 9M18 14v6H4V6h6"}


def icon(name, size=24, color="currentColor", sw=2):
    return f'<svg viewBox="0 0 24 24" style="width:{size}px;height:{size}px;vertical-align:middle" fill="none" stroke="{color}" stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round"><path d="{ICONS[name]}"/></svg>'


@page("iconography", "Digital", ("Icono-", "graphy"))
def _():
    t = THEMES["Light"]
    ic = "".join(f'<div style="display:inline-flex;flex-direction:column;gap:8px;width:190px;height:104px;padding:16px;border-right:1px solid #D5D8E2;border-bottom:1px solid #D5D8E2;vertical-align:top">{icon(n, 28, "#111")}<span class="mono" style="font-size:12px;color:#555">{n}</span></div>' for n in ICONS)
    rules = (f'<div class="cs" style="{cs_vars(t)};display:flex;gap:18px;align-items:center"><span class="btn">{icon("check", 19)}Save changes</span>'
             f'<span class="btn sec">{icon("download", 19)}Download</span><span style="color:{t["alert-text"]};font-weight:700">{icon("alert", 18)} Enter an email address</span></div>')
    return (tile(0, 0, PW, 130, f'<div style="position:absolute;left:24px;top:20px;right:24px"><div style="font-size:16px;font-weight:500;margin-bottom:10px">Always with a word</div>{rules}</div>', WHITE, "hair") +
            tile(0, 146, PW, PH - 146, f'<div style="position:absolute;left:24px;top:24px;right:24px;border-top:1px solid #D5D8E2;border-left:1px solid #D5D8E2;font-size:0">{ic}</div><div class="lbl">Line icons, 24 px grid, 2 px stroke</div>', WHITE, "hair"))


def social(w, h, scale, inner, bg=None):
    return f'<div style="position:absolute;left:0;top:0;width:{w}px;height:{h}px;transform:scale({scale});transform-origin:0 0;background:{bg or P};overflow:hidden">{inner}</div>'


LIGHTW = weights(B.sans)[0]


@page("social-templates", "Digital", ("Social", "Templates"))
def _():
    sec = mix(OFF, P, .3)
    sq = social(1080, 1080, 380 / 1080, f"""<div style="position:absolute;left:90px;top:110px;font-size:104px;font-weight:{LIGHTW};line-height:1.05;color:{OFF}">Headline,<br>two to three<br>lines</div>
<div style="position:absolute;left:94px;top:560px;font-size:34px;color:{sec};width:700px;line-height:1.45">Supporting line. Keep it short.</div>
<div style="position:absolute;left:94px;bottom:76px;font-size:40px">{WM(OFF)}</div>{logo('mark_on_dark', 1080 - 64 - 180, 1080 - 64 - 180 * aspect('mark'), 180)}""")
    st = social(1080, 1920, 836 / 1920, f"""{logo('primary_on_dark', 430, 260, 220)}
<div style="position:absolute;left:90px;top:760px;font-size:120px;font-weight:{LIGHTW};line-height:1.05;color:{OFF}">One idea<br>per story</div>
<div style="position:absolute;left:94px;top:1060px;font-size:40px;color:{sec};width:860px;line-height:1.45">Keep text out of the top and bottom 250 px where the app draws its controls.</div>
<div style="position:absolute;left:0;right:0;bottom:300px;text-align:center;font-size:44px;color:{OFF}">{html.escape(B.domain)}</div>
<div style="position:absolute;left:0;right:0;top:0;height:250px;border-bottom:3px dashed rgba(255,255,255,.35)"></div><div style="position:absolute;left:0;right:0;bottom:0;height:250px;border-top:3px dashed rgba(255,255,255,.35)"></div>""")
    pt = social(1080, 1350, 380 / 1080, f"""<div style="position:absolute;left:0;top:0;width:1080px;height:760px;background:{MIST}"></div>{logo('mark', 440, 380 - 100 * aspect('mark'), 200)}
<div style="position:absolute;left:90px;top:840px;font-size:84px;font-weight:{LIGHTW};line-height:1.08;color:{OFF}">Image above,<br>message below</div>
<div style="position:absolute;left:94px;bottom:80px;font-size:38px">{WM(OFF)}</div>""")
    return (tile(0, 0, 380, 380, sq) + '<div class="mono" style="position:absolute;left:0;top:392px;font-size:13px">Square 1080 × 1080</div>' +
            tile(0, 430, 380, 475, pt) + '<div class="mono" style="position:absolute;left:0;top:913px;font-size:13px">Portrait 1080 × 1350</div>' +
            tile(420, 0, 1080 * 836 / 1920, 836, st) + f'<div class="mono" style="position:absolute;left:420px;top:848px;font-size:13px">Story 1080 × 1920 (dashed: app UI zones)</div>')


@page("banners-email", "Digital", ("Banners &", "Email"))
def _():
    sec = mix(OFF, P, .3)
    lin = social(1584, 396, PW / 1584, f"""<div style="position:absolute;left:520px;top:126px;font-size:52px;font-weight:{LIGHTW};color:{OFF}">One short line</div>
<div style="position:absolute;left:524px;top:206px;font-size:30px;color:{sec}">{html.escape(B.domain)}</div>{logo('primary_on_dark', 1584 - 64 - 280, (396 - 280 * aspect('primary')) / 2, 280)}
<div style="position:absolute;left:0;bottom:0;width:470px;height:200px;border:3px dashed rgba(255,255,255,.35)"></div>""")
    xh = social(1500, 500, 760 / 1500, f"""<div style="position:absolute;left:90px;top:170px;font-size:80px;font-weight:{LIGHTW};color:{PRIMARY_TEXT}">Short line here</div>
<div style="position:absolute;left:94px;top:290px;font-size:40px">{WM(PRIMARY_TEXT)}</div>{logo('mark', 1500 - 60 - 220, 250 - 110 * aspect('mark'), 220)}""", MIST)
    link = THEMES["Light"]["action"]
    sig = f"""<div style="position:absolute;left:28px;top:28px;color:#111;font-size:15px;line-height:1.5">
<div style="font-weight:700;font-size:16px">Name Surname</div><div style="color:#444">Role</div>
<div style="height:2px;width:240px;background:{P};margin:10px 0"></div>
<div style="display:flex;gap:14px;align-items:center">{logo('mark', 0, 0, 56, extra="position:static")}
<div><div style="font-size:16px">{WM()}</div><div>{f'<span style="color:{link};text-decoration:underline">{html.escape(B.domain)}</span>' if B.domain else ''}{f' · <span style="color:{link};text-decoration:underline">{html.escape(B.email)}</span>' if B.email else ''}</div></div></div></div>"""
    return (tile(0, 0, PW, 396 * PW / 1584, lin) + f'<div class="mono" style="position:absolute;left:0;top:{396 * PW / 1584 + 8:.0f}px;font-size:13px">LinkedIn banner 1584 × 396 (dashed: profile photo)</div>' +
            tile(0, 360, 760, 760 / 3, xh, MIST) + f'<div class="mono" style="position:absolute;left:0;top:{360 + 760 / 3 + 8:.0f}px;font-size:13px">X header 1500 × 500</div>' +
            tile(0, 660, 600, 230, sig, WHITE, "hair") + '<div class="mono" style="position:absolute;left:0;top:898px;font-size:13px">Email signature (live HTML text)</div>')


@page("presentation-website", "Digital", ("Slides &", "Website"))
def _():
    def deck(kind):
        if kind == "title":
            inner = (f'<div style="position:absolute;inset:0;background:{P}"></div><div style="position:absolute;left:120px;top:330px;font-size:110px;font-weight:{LIGHTW};color:{OFF}">Presentation title</div>'
                     f'<div style="position:absolute;left:124px;top:480px;font-size:40px;color:{mix(OFF, P, .3)}">Subtitle · date</div>{logo("primary_on_dark", 1920 - 120 - 260, 120, 260)}'
                     f'<div style="position:absolute;left:124px;bottom:110px;font-size:36px">{WM(OFF)}</div>')
        else:
            inner = (f'<div style="position:absolute;left:120px;top:110px;font-size:72px;font-weight:500;color:{PRIMARY_TEXT}">Slide heading</div>'
                     + "".join(f'<div style="position:absolute;left:124px;top:{300 + i * 90}px;width:{w}px;height:22px;background:#C9CDD9"></div>' for i, w in enumerate((1100, 980, 1060, 700)))
                     + f'<div style="position:absolute;left:1300px;top:300px;width:500px;height:560px;background:{MIST}"></div>'
                     f'<div style="position:absolute;left:124px;bottom:64px;font-size:26px;color:#555">{WM()}</div>{logo("mark", 1920 - 64 - 120, 1080 - 64 - 120 * aspect("mark"), 120)}')
        return social(1920, 1080, 590 / 1920, inner, WHITE)
    site = DS.get("website_png")
    t = THEMES["Light"]
    if site and B.p(site).exists():
        web = f'<img class="fit" src="{rel(B.p(site))}" style="object-fit:contain">'
    else:   # a first screen built from the component sheet
        web = (f'<div class="cs" style="{cs_vars(t)};position:absolute;inset:0"><div style="height:64px;background:{P};display:flex;align-items:center;padding:0 28px;gap:24px">'
               f'{logo("mark_on_dark", 0, 0, 36, extra="position:static")}<span style="color:{OFF};font-weight:700">Work</span><span style="color:{OFF};font-weight:700">About</span><span style="color:{OFF};font-weight:700">Contact</span></div>'
               f'<div style="padding:56px 40px"><div style="font-size:14px;font-weight:700;letter-spacing:.08em;color:var(--fg2)">{html.escape(B.name.upper())}</div>'
               f'<div style="font-size:48px;font-weight:700;line-height:1.1;margin:10px 0 18px">A clear headline<br>in two lines</div><div style="font-size:19px;color:var(--fg2);max-width:460px">One lead sentence that says what this is and who it is for.</div>'
               f'<div class="row" style="margin-top:28px"><span class="btn">Get started</span><span class="btn sec">Learn more</span></div></div></div>')
    return (tile(0, 0, 590, 332, deck("title")) + tile(626, 0, 590, 332, deck("content"), WHITE, "hair") +
            tile(0, 348, PW, 604, web + '<div class="lbl">Website first screen</div>', t["bg"], "hair"))


@page("accessibility", "Digital", ("Access-", "ibility"))
def _():
    t = THEMES["Light"]
    acc = [("Text on page", t["fg"], t["bg"]), ("Secondary text", t["fg2"], t["bg"]), ("Action / link", t["action"], t["bg"]), ("Text on action", t["on-action"], t["action"]),
           ("Text on alert fill", t["on-alert"], t["alert-fill"]), ("Alert words", t["alert-text"], t["bg"]), ("Success words", t["ok"], t["bg"]),
           ("Ink on focus", t["focus-ink"], t["focus"]), ("On-dark text on primary", OFF, P)]
    if B.accent:
        acc.append(("White on bright accent", "#FFFFFF", ACC))
    rows = "".join(f'<tr><td>{n}</td><td class="mono">{a} / {b}</td><td class="mono">{contrast(a, b):.2f}:1</td><td>{grade(contrast(a, b))}</td></tr>' for n, a, b in acc)
    return (tile(0, 0, PW, 560, f'<div style="position:absolute;left:28px;right:28px;top:24px"><div style="font-size:16px;font-weight:500;margin-bottom:10px">Contrast, computed (WCAG 2.x)</div><table class="t"><tr><th>Pair</th><th>Colours</th><th>Ratio</th><th>Grade</th></tr>{rows}</table></div>', WHITE, "hair") +
            tile(0, 576, 600, 376, comp_sheet(t, "buttons") + '<div class="lbl">Focus is always visible</div>', t["bg"], "hair") +
            tile(616, 576, 600, 376, comp_sheet(t, "cards") + '<div class="lbl">Status = word + colour</div>', t["bg"], "hair"))


# =====================================================================================================
# IMAGERY, APPLICATIONS, ENVIRONMENT (photo pages; composites from place_logo.py)
# =====================================================================================================
photo_page("imagery", "Imagery", ("Photography", "& Imagery"))
divider_marker("Applications")


@page("print-collateral", "Applications", ("Print", "Collateral"))
def _():
    def card(x, y, w_mm, h_mm, k, inner, label, spec, bg=WHITE, bleed=3):
        W_, H_, b = w_mm * k, h_mm * k, bleed * k
        return (f'<div style="position:absolute;left:{x - b:.1f}px;top:{y - b:.1f}px;width:{W_ + 2 * b:.1f}px;height:{H_ + 2 * b:.1f}px;border:1px dashed #D0021B;opacity:.6"></div>'
                f'<div style="position:absolute;left:{x:.1f}px;top:{y:.1f}px;width:{W_:.1f}px;height:{H_:.1f}px;background:{bg};box-shadow:0 0 0 1px #C9CDD9;overflow:hidden">{inner}</div>'
                f'<div style="position:absolute;left:{x:.1f}px;top:{y + H_ + b + 8:.1f}px;font-size:13px;line-height:1.35;width:{max(W_, 260):.0f}px"><b style="font-weight:500">{label}</b><br><span class="mono" style="font-size:12px;color:#555">{spec}</span></div>')
    contact = " · ".join(x for x in (B.email, B.domain) if x)
    k = 3.2
    cf = f'<div style="position:absolute;inset:0;background:{P}"></div>' + logo("primary_on_dark", 85 * k / 2 - 32 * k / 2, 55 * k / 2 - 16 * k * aspect("primary"), 32 * k)
    cb = (logo("mark", 6 * k, 6 * k, 12 * k) + f'<div style="position:absolute;left:{6 * k}px;bottom:{6 * k}px;font-size:{3.2 * k}px;line-height:1.45;color:#111"><b style="font-weight:500">Name Surname</b><br><span style="color:#444">Role</span><br>{contact}</div>'
          f'<div style="position:absolute;right:{6 * k}px;top:{7 * k}px;font-size:{3.4 * k}px">{WM()}</div>')
    k2 = 1.5
    lh = (f'<img src="{rel(OUT / "watermark" / "watermark-a4.svg")}" style="position:absolute;inset:0;width:100%;height:100%">' + logo("primary", 20 * k2, 20 * k2, 34 * k2)
          + "".join(f'<div style="position:absolute;left:{25 * k2}px;top:{(95 + i * 7) * k2}px;width:{w * k2}px;height:{2.2 * k2}px;background:#C9CDD9"></div>' for i, w in enumerate((160, 150, 158, 140, 160, 120, 0, 160, 152, 110)))
          + f'<div style="position:absolute;left:{25 * k2}px;bottom:{12 * k2}px;font-size:{3 * k2}px;color:#555">{WM(None, 3 * k2)} · {contact}</div>'
          f'<div style="position:absolute;left:{20 * k2}px;top:{20 * k2}px;width:{170 * k2}px;height:{257 * k2}px;border:1px dotted #9aa0b4"></div>')
    k3 = 1.6
    dl = logo("primary", 12 * k3, 10 * k3, 24 * k3) + f'<div style="position:absolute;left:{12 * k3}px;bottom:{10 * k3}px;font-size:{2.8 * k3}px;color:#555">{WM(None, 2.8 * k3)} · {html.escape(B.domain)}</div>'
    cs = (logo("mark", 15 * k3, 12 * k3, 20 * k3) + f'<div style="position:absolute;left:{15 * k3}px;top:{50 * k3}px;font-size:{5 * k3}px;font-weight:{LIGHTW};color:{PRIMARY_TEXT}">With compliments</div>'
          f'<div style="position:absolute;left:{15 * k3}px;bottom:{10 * k3}px;font-size:{2.8 * k3}px;color:#555">{WM(None, 2.8 * k3)} · {contact}</div>')
    pr = (card(40, 40, 85, 55, k, cf, "Business card, front", "85 × 55 mm · 3 mm bleed · primary logo 32 mm, centred") +
          card(40 + 85 * k + 40, 40, 85, 55, k, cb, "Business card, back", "mark 12 mm · 6 mm margins · name 9 pt, text 8 pt") +
          card(40, 330, 210, 297, k2, lh, "Letterhead A4", "primary logo 34 mm at 20 / 20 mm · text area 170 × 257 mm · 5% watermark") +
          card(420, 330, 220, 110, k3, dl, "Envelope DL", "220 × 110 mm · primary logo 24 mm at 12 / 10 mm") +
          card(420, 330 + 110 * k3 + 80, 210, 99, k3, cs, "Compliment slip", "210 × 99 mm · mark 20 mm at 15 / 12 mm"))
    return tile(0, 0, PW, PH, pr, MIST)


@page("stationery", "Applications", ("Stationery", "Designs"))
def _():
    for n in ("stationery-panel", "stationery"):
        if (SRC / "composites" / f"{n}.png").exists():
            return tile(0, 0, PW, PH, f'<img class="fit" src="composites/{n}.png">')
    return tile(0, 0, PW, PH, '<div class="todo" style="position:absolute;inset:0;display:grid;place-items:center;color:#c00;font-weight:700">MISSING PHOTO stationery</div>', MIST)


for slug, title in (("apparel-tshirts", ("Apparel I", "T-shirts")), ("apparel-outerwear", ("Apparel II", "Outerwear")),
                    ("accessories", ("Brand", "Accessories")), ("packaging", ("Packaging", "& Labels")), ("brand-mockups", ("Brand", "Mockups"))):
    photo_page(slug, "Applications", title)

divider_marker("Environment")
for slug, title in (("signage", ("Signage", "Design")), ("reception-entrance", ("Reception &", "Entrance")), ("workspace-meeting", ("Workspace &", "Meeting")),
                    ("wayfinding-cafe", ("Wayfinding", "& Café")), ("lounge-furniture", ("Lounge &", "Furniture")), ("restrooms", ("Restrooms &", "Facilities"))):
    photo_page(slug, "Environment", title)

divider_marker("Assets")


@page("asset-index", "Assets", ("Asset &", "File Index"))
def _():
    rows = [(LG.svg(k), lab) for k, lab in (("primary", "Primary logo, full colour"), ("primary_on_dark", "Primary logo on dark"), ("mark", "Logomark, full colour"),
                                             ("mark_on_dark", "Logomark on dark"), ("mark_mono", "Logomark, single colour"), ("mark_mono_white", "Logomark, single colour white"),
                                             ("primary_mono", "Primary, single colour"), ("primary_mono_white", "Primary, single colour white"))]
    rows += [(OUT / "watermark" / "watermark-a4.pdf", "A4 watermark (PDF, PNG 300 dpi, SVG)"), (OUT / "watermark" / "watermark-corner-white.png", "Corner watermarks, white / primary"),
             (OUT / "assets" / "pattern-tile.svg", "Brand pattern repeat tile"), (OUT / "assets" / "render", "Typeset signs and plates"),
             (OUT / "src" / "composites", "Mock-up photos with the real logo"), (OUT / "deck.pdf", "This brand book (also index.html)")]
    def show(p):
        try:
            return str(pathlib.Path(p).relative_to(B.dir))
        except ValueError:
            return pathlib.Path(p).name
    ft = "".join(f'<tr><td class="mono" style="font-size:14px;padding:11px 10px 11px 0">{html.escape(show(p))}</td><td style="font-size:16px">{lab}</td></tr>' for p, lab in rows)
    return tile(0, 0, PW, PH, f'<div style="position:absolute;left:28px;right:28px;top:24px"><table class="t"><tr><th>File (relative to the brand folder)</th><th>What it is</th></tr>{ft}</table></div>', WHITE, "hair")


# =====================================================================================================
# numbering, contents, dividers, write HTML
# =====================================================================================================
# drop dividers whose section has no pages
PAGES_LIST = [p for i, p in enumerate(PAGES_LIST) if p["panel"] != "__DIVIDER__" + p["section"]
              or any(q["section"] == p["section"] and q is not p for q in PAGES_LIST)]
N = len(PAGES_LIST)
for i, p in enumerate(PAGES_LIST, 1):
    p["n"] = i; p["file"] = f"{i:02d}-{p['slug']}"
sections = []
for p in PAGES_LIST:
    if p["section"] != "Cover":
        if not sections or sections[-1][0] != p["section"]:
            sections.append((p["section"], []))
        if not str(p["panel"]).startswith("__DIVIDER__"):
            sections[-1][1].append(p)
nums = {n: i + 1 for i, (n, _) in enumerate(s for s in sections if any(q["panel"] == "__DIVIDER__" + s[0] for q in PAGES_LIST))}
for p in PAGES_LIST:
    if str(p["panel"]).startswith("__DIVIDER__"):
        name = p["section"]
        p["title"] = (f"Part {nums.get(name, '')}", name)
        p["body"] = fill(COPY.get("dividers", {}).get(name, "")) and f'<p>{fill(COPY["dividers"][name])}</p>' or ""


def plain(t):
    return re.sub(r"<[^>]+>", "", t)


def ptitle(p):
    return re.sub(r"(\w)- (\w)", r"\1\2", plain(p["title"][0] + " " + p["title"][1]).replace("Logo mark", "Logomark"))


cont, colx, yy, ci = "", [0, PW / 2 + 8], [24, 24], 0
for name, plist in sections:
    blockh = 40 + 26 * len(plist)
    if yy[ci] + blockh > PH - 20 and ci == 0:
        ci = 1
    cont += (f'<div style="position:absolute;left:{colx[ci] + 32}px;top:{yy[ci]}px;width:{PW / 2 - 64}px"><div style="font-size:18px;font-weight:500;border-bottom:2px solid {PRIMARY_TEXT};padding-bottom:4px;margin-bottom:6px">{name}</div>'
             + "".join(f'<div style="display:flex;justify-content:space-between;font-size:14px;line-height:26px"><span>{html.escape(ptitle(q))}</span><span class="mono">{q["n"]:02d}</span></div>' for q in plist) + "</div>")
    yy[ci] += blockh + 18
for p in PAGES_LIST:
    if p["panel"] == "__CONTENTS__":
        p["panel"] = tile(0, 0, PW, PH, cont, WHITE, "hair")
    elif str(p["panel"]).startswith("__DIVIDER__"):
        lst = next(pl for n_, pl in sections if n_ == p["section"])
        items = "".join(f'<div style="display:flex;justify-content:space-between;font-size:18px;line-height:36px;border-bottom:1px solid rgba(255,255,255,.25)"><span>{html.escape(ptitle(q))}</span><span class="mono">{q["n"]:02d}</span></div>' for q in lst)
        p["panel"] = tile(0, 0, PW, PH, f'<div style="position:absolute;left:64px;top:56px;font-size:130px;font-weight:{LIGHTW};color:{OFF};line-height:1">{p["section"]}</div><div style="position:absolute;left:68px;right:64px;bottom:64px;color:{OFF}">{items}</div>', P)

FOOT_L = f'{WM()} brand guidelines {YEAR}'


def slide_html(p, standalone=True):
    t1, t2 = p["title"]
    inner = (f'<div class="slide" id="p{p["n"]:02d}"><div class="title">{t1}<br>{t2}</div><div class="idx">{p["n"]:02d} / {N}</div>'
             f'<div class="body">{p["body"]}</div><div class="foot"><span>{FOOT_L}</span><span>{html.escape(B.domain)}</span></div>'
             f'<div class="panel">{p["panel"]}</div></div>')
    if not standalone:
        return inner
    return (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{html.escape(B.name)} brand guidelines {p["n"]:02d} / {N} · {html.escape(ptitle(p))}</title>'
            f'<link rel="stylesheet" href="deck.css"></head><body>{inner}</body></html>')


for p in PAGES_LIST:
    (SRC / f"{p['file']}.html").write_text(slide_html(p))
(SRC / "pages.json").write_text(json.dumps([dict(n=p["n"], file=p["file"], slug=p["slug"], title=ptitle(p), section=p["section"]) for p in PAGES_LIST], indent=1))
for m in MANIFEST:
    m["file"] = next(p["file"] for p in PAGES_LIST if p["slug"] == m["slug"])
(OUT / "verify-manifest.json").write_text(json.dumps(MANIFEST, indent=1))
(SRC / "print.html").write_text(f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{html.escape(B.name)} brand guidelines {YEAR}</title>'
                                f'<link rel="stylesheet" href="deck.css"><style>@page{{size:1920px 1080px;margin:0}}html,body{{height:auto!important;overflow:visible!important}}.slide{{break-after:page}}</style></head>'
                                f'<body>{"".join(slide_html(p, False) for p in PAGES_LIST)}</body></html>')
print(f"{N} pages written to {SRC}")
if MISSING_COPY:
    print("COPY MISSING for:", " ".join(MISSING_COPY), "(write it in copy.json; verify.py fails until then)")

if "--html-only" in sys.argv:
    sys.exit(0)

# ------------------------------------------------------------------------------------------- render
only = [a for a in sys.argv[1:] if a.isdigit()]
prof = OUT / ".chrome-profile"; prof.mkdir(exist_ok=True)
for p in PAGES_LIST:
    if only and str(p["n"]) not in only:
        continue
    chrome_shot(SRC / f"{p['file']}.html", PAGES / f"{p['file']}.png", 1920, 1080, prof)
print("rendered pages")
pngs = [str(PAGES / f"{p['file']}.png") for p in PAGES_LIST]
uv = tool("uv")
if uv:
    subprocess.run([uv, "run", "-q", "--with", "playwright", "--with", "pypdf", str(SKILL / "scripts" / "make_pdf.py"), str(B.path)], check=True, timeout=1800)
else:
    print("uv not found: run scripts/make_pdf.py with playwright + pypdf installed to make deck.pdf")
cols_ = 6 if N > 30 else (4 if N > 9 else 3)
# contact sheet built with append (montage needs a default font, which ImageMagick often lacks)
rows_ = [pngs[i:i + cols_] for i in range(0, len(pngs), cols_)]
cmd = [magick(), "-background", "#E3E5EC"]
for r in rows_:
    cmd += ["("] + sum([["(", f, "-resize", "480x270", "-bordercolor", "#E3E5EC", "-border", "10", ")"] for f in r], []) + ["+append", ")"]
cmd += ["-gravity", "west", "-append", str(OUT / "contact-sheet.png")]
subprocess.run(cmd, check=True)
toc = "".join(f'<li><a href="#p{p["n"]:02d}"><span>{p["n"]:02d}</span> {html.escape(ptitle(p))}</a></li>' for p in PAGES_LIST)
secs = "".join(f'<section id="p{p["n"]:02d}"><img src="pages/{p["file"]}.png" alt="Page {p["n"]}: {html.escape(ptitle(p))}" width="1920" height="1080" loading="lazy"></section>' for p in PAGES_LIST)
(OUT / "index.html").write_text(f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{html.escape(B.name)} brand guidelines {YEAR}</title><style>body{{margin:0;background:#E3E5EC;font-family:system-ui;color:#111}}
nav{{max-width:1600px;margin:32px auto;background:#fff;padding:24px 32px}}nav h1{{font-size:22px;margin:0 0 12px}}nav ol{{columns:3;list-style:none;padding:0;margin:0}}
nav a{{color:#111;text-decoration:none;line-height:1.9}}nav a:hover{{text-decoration:underline}}nav span{{font-family:ui-monospace,monospace;color:#6b7186;margin-right:8px}}
section{{max-width:1600px;margin:32px auto;box-shadow:0 2px 16px rgba(0,0,0,.12)}}img{{display:block;width:100%;height:auto}}</style></head>
<body><nav><h1>{html.escape(B.name)} brand guidelines {YEAR} · contents</h1><ol>{toc}</ol></nav>{secs}</body></html>""")
print(f"deck.pdf ({N} pages), contact-sheet.png, index.html written to {OUT}")
