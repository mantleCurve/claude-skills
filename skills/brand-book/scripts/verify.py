# The verification gate. Run after build.py; the book is not done until this prints ALL CHECKS PASSED.
#   uv run --with opencv-python-headless --with numpy scripts/verify.py brand.json
# Checks: single-colour versions are pure colour swaps of the masters; inlined logos (clear space, pattern)
# use every master path verbatim; logos on rendered pages match the master PNG (shape IoU + colour);
# wordmark accent colour; watermark exports (size, opacity, single colour); identity/colour pages use only
# brand colours; no magenta left in any composite; no TODO / MISSING markers; every page rendered.
import json, pathlib, re, sys
import cv2, numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from brandlib import Brand, Logos, config_path, swap_all, HEX_RE

B = Brand(config_path())
LG = Logos(B)
OUT, SRC, PG = B.out, B.out / "src", B.out / "pages"
pages = json.loads((SRC / "pages.json").read_text())
fails = 0


def report(ok, msg):
    global fails
    fails += 0 if ok else 1
    print(("PASS " if ok else "FAIL ") + msg)


def hexbgr(h):
    h = h.lstrip("#"); return np.array([int(h[i:i + 2], 16) for i in (4, 2, 0)], np.float32)


def page_src(slug):
    q = next((q for q in pages if q["slug"] == slug), None)
    return (SRC / f"{q['file']}.html").read_text() if q else None


# 1. single-colour derivatives: geometry identical to the master (only colour values differ)
geom = lambda t: HEX_RE.sub("#C", re.sub(r'id="[^"]*"|url\(#[^)]*\)', "", t))
for d, m in (("mark_mono", "mark"), ("mark_mono_white", "mark"), ("primary_mono", "primary"), ("primary_mono_white", "primary"),
             ("mark_on_dark", "mark"), ("primary_on_dark", "primary")):
    if d in LG.derived:
        report(geom(LG.text(d)) == geom(LG.text(m)), f"{d}: geometry identical to the {m} master (colour swap only)")

# 2. inline copies: path data verbatim
paths = lambda key: re.findall(r'\sd="([^"]+)"', LG.text(key))
cs = page_src("clear-space")
if cs:
    for k in ("primary", "mark"):
        report(all(p in cs for p in paths(k)), f"clear-space inlines every path of the {k} master unchanged ({len(paths(k))} paths)")
pat_part = SRC / "pattern.html.part"
if page_src("brand-pattern") and pat_part.exists():
    pat = pat_part.read_text()
    sym = re.search(r'<symbol id="mk".*?</symbol>', pat, re.S).group(0)
    dk = paths("mark_on_dark")
    report(all(p in sym for p in dk) and len(re.findall(r'\sd="', sym)) == len(dk), f"pattern motif = the complete mark, every path verbatim ({len(dk)} paths), nothing added")
    uses = re.findall(r'<use href="#mk" x="([\d.-]+)" y="([\d.-]+)" width="([\d.]+)" height="([\d.]+)"', pat)
    W_, H_ = (float(v) for v in re.search(r'<svg width="([\d.]+)" height="([\d.]+)"', pat).groups())
    inside = all(float(x) >= 0 and float(y) >= 0 and float(x) + float(w) <= W_ + .5 and float(y) + float(h) <= H_ + .5 for x, y, w, h in uses)
    report(len({u[2] for u in uses}) == 1 and inside, f"pattern: {len(uses)} motifs, one size, none cut by the panel edge")

# 3. logos on rendered pages vs the master PNG, resized uniformly onto the same background
for m in json.loads((OUT / "verify-manifest.json").read_text()):
    shot = cv2.imread(str(PG / f"{m['file']}.png"))
    if shot is None:
        report(False, f"{m['file']}.png not rendered"); continue
    x, y, w, h = m["x"], m["y"], m["w"], m["h"]
    crop = shot[y:y + h, x:x + w].astype(np.float32)
    ref = cv2.imread(m["png"], cv2.IMREAD_UNCHANGED)
    ref = cv2.resize(ref, (w, h), interpolation=cv2.INTER_AREA).astype(np.float32)
    a = ref[..., 3:4] / 255
    bg = hexbgr(m["bg"])
    comp = ref[..., :3] * a + bg * (1 - a)
    if crop.shape != comp.shape:
        report(False, f"{m['file']} {m['logo']}: placement outside the page"); continue
    ink_s = np.abs(crop - bg).max(2) > 60; ink_r = np.abs(comp - bg).max(2) > 60
    iou = (ink_s & ink_r).sum() / max((ink_s | ink_r).sum(), 1)
    diff = np.abs(crop - comp).max(2).mean()
    report(iou > 0.97 and diff < 4, f"{m['file']} {m['logo']} @ {w}x{h}px: shape IoU {iou:.4f}, mean colour diff {diff:.2f}")

# 3b. wordmark accent
if B.wm["accent"] and B.accent and page_src("wordmark"):
    f = next(q["file"] for q in pages if q["slug"] == "wordmark")
    im = cv2.imread(str(PG / f"{f}.png")).astype(np.float32)[64:484, 640:1856]
    d = np.abs(im - hexbgr(B.accent)).max(2)
    report((d < 12).sum() > 80, f"wordmark: accent \"{B.wm['accent']}\" present in {B.accent} ({int((d < 12).sum())} px)")

# 3c. watermark exports
WM = OUT / "watermark"
wa = cv2.imread(str(WM / "watermark-a4.png"))
if wa is not None:
    op = (B.c.get("watermark") or {}).get("opacity", 0.05)
    exp = 255 - (255 - hexbgr(B.primary)) * op
    report(wa.shape[:2] == (3508, 2480) and np.abs(wa.min((0, 1)) - exp).max() < 3, f"watermark-a4.png: 2480x3508 (A4 300 dpi), darkest pixel = primary at {op:.0%}")
    for c in ("white", "primary"):
        wc = cv2.imread(str(WM / f"watermark-corner-{c}.png"), cv2.IMREAD_UNCHANGED)
        amax = wc[..., 3].max() / 255 if wc is not None and wc.ndim == 3 and wc.shape[2] == 4 else -1
        cols = np.unique(wc[wc[..., 3] > 0][:, :3], axis=0) if amax > 0 else []
        report(abs(amax - (B.c.get("watermark") or {}).get("corner_opacity", 0.30)) < 0.01 and len(cols) <= 2,
               f"watermark-corner-{c}.png: transparent, single colour, max opacity {amax:.3f}")
else:
    report(False, "watermark exports missing: run render_assets.py")

# 3d. design-system import: values on the Digital pages equal the token files (parsed here independently)
DS = B.c.get("design_system") or {}
if DS.get("tokens_css") or DS.get("tokens_json"):
    def css_vars(css, sel):
        css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
        i = css.find(sel + "{") if sel + "{" in css else css.find(sel + " {")
        while i > 0 and css[i - 1] not in "}\n\t ":   # the selector must start a rule
            i = css.find(sel, i + 1)
        if i < 0:
            return None
        body = css[css.index("{", i) + 1: css.index("}", i)]
        return {k.strip(): v.strip() for k, v in (d.split(":", 1) for d in body.split(";") if d.strip().startswith("--"))}
    def jflat(o, path=""):
        if isinstance(o, dict) and "$value" in o:
            return {path: str(o["$value"])}
        return {k2: v2 for k, v in (o.items() if isinstance(o, dict) else []) if not k.startswith("$") for k2, v2 in jflat(v, f"{path}.{k}" if path else k).items()}
    css = B.p(DS["tokens_css"]).read_text() if DS.get("tokens_css") else ""
    js = jflat(json.loads(B.p(DS["tokens_json"]).read_text())) if DS.get("tokens_json") else {}
    pre = DS.get("prefix", "")
    themes = {k: (v if isinstance(v, dict) else {"css": v}) for k, v in (DS.get("themes") or {"Light": {"css": ":root"}}).items()}
    root = {k[2:]: v for k, v in (css_vars(css, ":root") or {}).items()} if css else {}
    def expected(theme, name):
        sel = themes[theme]
        v = None
        if sel.get("json"):
            v = js.get(f"color.{sel['json']}.{name[len(pre):]}") if name.startswith(pre) else None
        if name in js:
            v = js[name]
        if css:
            if name in root:
                v = root[name]
            blk = css_vars(css, sel["css"]) if sel.get("css") else None
            if blk and "--" + name in blk:
                v = blk["--" + name]
        return v
    src = page_src("ui-colour") or ""
    rows = re.findall(r'data-theme="([^"]+)" data-role="([\w-]+)" data-token="([^"]+)" data-hex="(#\w+)"[^>]*>(.*?)</div>', src, re.S)
    want = {(t, r) for t in themes for r in (DS.get("map") or {})}
    got = {(t, r) for t, r, _, _, _ in rows}
    bad = [(t, r, tok, hx, expected(t, tok)) for t, r, tok, hx, inner in rows
           if (expected(t, tok) or "").lower() != hx.lower() or hx not in inner]
    report(rows and not bad and want <= got,
           f"ui-colour: {len(rows)} token values on the page equal the token files ({len(want - got)} mapped roles missing)" + (f"; mismatches {bad[:4]}" if bad else ""))
    for t, r, tok, hx, _ in rows:
        if (t, r) in (("Black", "bg"), ("Black", "fg"), ("Light", "alert-fill")):
            print(f"     {t} {r} = {hx} (token {tok} = {expected(t, tok)})")
    ts = page_src("ui-type-scale") or ""
    first = next(iter(themes))
    num = lambda v: re.sub(r"^0\.", ".", ("%g" % float(re.sub(r"rem|px|em", "", v)))) if re.fullmatch(r"-?[\d.]+(rem|px|em)?", str(v).strip()) else str(v).strip()
    checked, wrong = 0, []
    for attrs in re.findall(r'class="ts-row"([^>]*)', ts):
        a = dict(re.findall(r'data-([\w-]+)="([^"]*)"', attrs))
        for k in ("size", "lh", "weight", "ls"):
            if k + "-token" in a:
                exp = expected(first, a[k + "-token"])
                if exp is None:
                    wrong.append((k, a[k + "-token"], "missing")); continue
                if k == "size":
                    exp_px = float(exp[:-3]) * 16 if exp.endswith("rem") else float(exp.rstrip("px"))
                    ok = abs(float(a[k]) - exp_px) < 0.01
                else:
                    ok = num(a[k]) == num(exp)
                checked += 1
                if not ok:
                    wrong.append((k, a[k + "-token"], a[k], exp))
    report(checked > 0 and not wrong, f"ui-type-scale: {checked} token values on the page equal the token files" + (f"; mismatches {wrong[:4]}" if wrong else ""))
    body = re.search(r'class="ts-row"[^>]*data-size-token="[^"]*body"[^>]*', ts)
    if body:
        print("     body row:", " ".join(f"{k}={v}" for k, v in re.findall(r'data-(size|lh|weight|ls)="([^"]*)"', body.group(0))))

# 4. palette: on identity / colour pages every solid vivid pixel is a brand colour
pal = [hexbgr(c["hex"]) for c in B.colours] + [hexbgr(B.on_dark), hexbgr(B.ink)]
for q in pages:
    if q["slug"] not in ("cover", "primary-logo", "logomark", "wordmark", "logo-variations", "clear-space", "colour-system", "typography", "brand-pattern"):
        continue
    im = cv2.imread(str(PG / f"{q['file']}.png"))
    hsv = cv2.cvtColor(im, cv2.COLOR_BGR2HSV)
    viv = cv2.erode(((hsv[..., 1] > 120) & (hsv[..., 2] > 60)).astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
    if not viv.any():
        report(True, f"{q['file']}: no vivid pixels"); continue
    px = im[viv].astype(np.float32)
    dist = np.min([np.abs(px - c).max(1) for c in pal], axis=0)
    report(np.percentile(dist, 95) < 14, f"{q['file']}: vivid pixels are brand colours (95th pct distance {np.percentile(dist, 95):.1f}, n={len(px)})")

# 5. photo composites: no placeholder magenta left
for f in sorted((SRC / "composites").glob("*.png")):
    im = cv2.imread(str(f)).astype(int); b, g, r = im[..., 0], im[..., 1], im[..., 2]
    n = int(((r > 170) & (b > 170) & (g < 110)).sum())
    report(n == 0, f"{f.name}: magenta pixels left = {n}")

# 5b. rendered pages: no placeholder magenta anywhere (catches raw scenes used by mistake)
for q in pages:
    im = cv2.imread(str(PG / f"{q['file']}.png"))
    if im is None:
        continue
    im = im.astype(int); b, g, r = im[..., 0], im[..., 1], im[..., 2]
    n = int(((r > 200) & (b > 200) & (g < 80)).sum())
    report(n < 30, f"{q['file']}: no placeholder magenta on the page ({n} px)")

# 6. completeness: every page rendered, no TODO / MISSING markers in the HTML
for q in pages:
    s = (SRC / f"{q['file']}.html").read_text()
    report((PG / f"{q['file']}.png").exists() and "TODO:" not in s and "MISSING PHOTO" not in s, f"{q['file']}: rendered, copy and photos present")
report((OUT / "deck.pdf").exists(), "deck.pdf exists")

print("ALL CHECKS PASSED" if fails == 0 else f"{fails} CHECK(S) FAILED")
print("Also look at the contact sheet and every photo page yourself: no AI-made lettering, logos not warped or cropped.")
sys.exit(1 if fails else 0)
