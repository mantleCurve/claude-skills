"""Shared helpers for the brand-book scripts: config loading, colour maths, logo masters and
their colour-swap derivatives, tool discovery. Standard library only.

Every script takes the path to brand.json as its first argument (or $BRAND_JSON).
Paths inside brand.json are relative to the folder that holds brand.json.
"""
import json, os, pathlib, re, shutil, subprocess, sys

# ----------------------------------------------------------------------------------------- config
def config_path(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    p = next((a for a in argv if a.endswith(".json")), None) or os.environ.get("BRAND_JSON")
    if not p:
        raise SystemExit("usage: <script> path/to/brand.json [options]   (or set BRAND_JSON)")
    return pathlib.Path(p).expanduser().resolve()


class Brand:
    """brand.json, resolved. See SKILL.md for the schema."""

    def __init__(self, path):
        self.path = pathlib.Path(path)
        self.dir = self.path.parent
        self.c = json.loads(self.path.read_text())
        c = self.c
        for k in ("name", "colours", "logo"):
            if k not in c:
                raise SystemExit(f"brand.json: '{k}' is required")
        self.name = c["name"]
        self.domain = c.get("domain", "")
        self.email = c.get("email", "")
        self.edition = str(c.get("edition", ""))
        self.out = self.p(c.get("out", "brand-book"))
        self.colours = c["colours"]
        self.by_name = {x["name"]: x["hex"].upper() for x in self.colours}
        r = c.get("roles", {})
        names = [x["name"] for x in self.colours]
        def role(key, default):
            v = r.get(key, default)
            return self.by_name.get(v, v).upper() if v else None
        self.primary = role("primary", names[0])
        self.accent = role("accent", names[1] if len(names) > 1 else None)
        self.light = role("light", "#FFFFFF")
        self.neutral = role("neutral", names[3] if len(names) > 3 else "#F2F3F5")
        self.on_dark = role("on_dark", "#FFFFFF")
        self.ink = role("ink", "#111111")
        # text-bearing accent fills: a darker accent when white text on the bright accent fails 4.5:1
        self.accent_text = role("accent_text", None) or (
            darken_to(self.accent, "#FFFFFF", 4.5) if self.accent else None)
        f = c.get("fonts", {})
        self.sans = f.get("sans", {"family": "Helvetica Neue"})
        self.mono = f.get("mono", {"family": "Menlo"})
        self.display = f.get("display", self.sans)
        ws = c.get("wordmark") or {}
        self.wm = {"text": ws.get("text", self.name), "accent": ws.get("accent", ""),
                   "weight": ws.get("weight", 500), "tracking": ws.get("tracking", "0.02em"),
                   "family": ws.get("family", self.display["family"])}
        self.scope = c.get("scope", "full")

    def p(self, rel):
        return (self.dir / rel).resolve() if rel else None

    # names of the brand colours, for copy placeholders
    def hexof(self, name):
        return self.by_name.get(name, name).upper()


# ----------------------------------------------------------------------------------------- colour
def rgb(h):
    h = h.lstrip("#")
    if len(h) == 3:
        h = "".join(ch * 2 for ch in h)
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def hexs(t):
    return "#%02X%02X%02X" % tuple(max(0, min(255, round(v))) for v in t)


def cmyk(h):
    r, g, b = [v / 255 for v in rgb(h)]
    k = 1 - max(r, g, b)
    if k >= 1:
        return (0, 0, 0, 100)
    return tuple(round(100 * v) for v in ((1 - r - k) / (1 - k), (1 - g - k) / (1 - k), (1 - b - k) / (1 - k), k))


def lum(h):
    def ch(c):
        c /= 255
        return c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4
    r, g, b = rgb(h)
    return 0.2126 * ch(r) + 0.7152 * ch(g) + 0.0722 * ch(b)


def contrast(a, b):
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def grade(r, text=True):
    if not text:
        return "non-text ok" if r >= 3 else "decorative"
    return "AAA" if r >= 7 else ("AA" if r >= 4.5 else ("AA large" if r >= 3 else "fail"))


def mix(a, b, t):
    A, B = rgb(a), rgb(b)
    return hexs([A[i] + (B[i] - A[i]) * t for i in range(3)])


def darken_to(h, against, target):
    """Darken h until `against` text on it reaches `target` contrast (keeps the hue)."""
    if contrast(h, against) >= target:
        return h.upper()
    for i in range(1, 101):
        c = mix(h, "#000000", i / 100)
        if contrast(c, against) >= target:
            return c
    return "#000000"


def is_dark(h):
    return lum(h) < 0.18


def text_on(bg, light="#FFFFFF", dark="#111111"):
    return light if contrast(light, bg) >= contrast(dark, bg) else dark


# ----------------------------------------------------------------------------------------- tools
def tool(name, *fallbacks, env=None):
    if env and os.environ.get(env):
        return os.environ[env]
    for n in (name, *fallbacks):
        p = shutil.which(n) if "/" not in n else (n if pathlib.Path(n).exists() else None)
        if p:
            return p
    return None


def chrome():
    c = tool("google-chrome", "chromium", "chromium-browser", "chrome",
             "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
             "/Applications/Chromium.app/Contents/MacOS/Chromium", env="CHROME")
    if not c:
        raise SystemExit("Google Chrome / Chromium not found; set $CHROME")
    return c


def magick():
    m = tool("magick", env="MAGICK")
    if not m:
        raise SystemExit("ImageMagick 7 (magick) not found; set $MAGICK")
    return m


def rsvg():
    r = tool("rsvg-convert", env="RSVG")
    if not r:
        raise SystemExit("rsvg-convert not found (brew install librsvg / apt install librsvg2-bin)")
    return r


def chrome_shot(html_path, png_path, w, h, profile, transparent=False, budget=5000):
    args = [chrome(), "--headless=new", f"--user-data-dir={profile}", "--disable-gpu", "--hide-scrollbars",
            "--allow-file-access-from-files", "--force-device-scale-factor=1", f"--window-size={w},{h}",
            f"--virtual-time-budget={budget}", "--no-first-run", f"--screenshot={png_path}",
            pathlib.Path(html_path).as_uri()]
    if transparent:
        args.insert(3, "--default-background-color=00000000")
    subprocess.run(args, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=180)


# ----------------------------------------------------------------------------------------- logo
HEX_RE = re.compile(r"#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b")


def viewbox(svg_text):
    m = re.search(r'viewBox="([^"]+)"', svg_text)
    if not m:
        w = re.search(r'width="([\d.]+)', svg_text); h = re.search(r'height="([\d.]+)', svg_text)
        return (0.0, 0.0, float(w.group(1)), float(h.group(1)))
    return tuple(float(v) for v in re.split(r"[\s,]+", m.group(1).strip()))


def svg_inner(svg_text):
    return svg_text[svg_text.index(">", svg_text.index("<svg")) + 1: svg_text.rindex("</svg>")]


def svg_colours(svg_text):
    return sorted({("#" + "".join(ch * 2 for ch in c[1:]) if len(c) == 4 else c).upper()
                   for c in HEX_RE.findall(svg_inner(svg_text))})


def swap_all(svg_text, target):
    """Single-colour version: every colour value becomes `target`. Geometry untouched."""
    return HEX_RE.sub(target, svg_text)


def swap(svg_text, pairs):
    for a, b in pairs:
        svg_text = re.sub(re.escape(a), b, svg_text, flags=re.I)
    return svg_text


class Logos:
    """The master SVGs and everything derived from them by colour swap only.

    keys: mark, mark_on_dark, primary, primary_on_dark (masters, or derived when missing),
          mark_mono, mark_mono_white, primary_mono, primary_mono_white (single colour).
    Files land in <out>/assets/logo/; PNGs (3000 px, transparent) are rendered with rsvg-convert.
    """

    def __init__(self, b: Brand):
        self.b = b
        self.dir = b.out / "assets" / "logo"
        self.dir.mkdir(parents=True, exist_ok=True)
        L = b.c["logo"]
        if "mark" not in L:
            raise SystemExit("brand.json: logo.mark (the master SVG) is required")
        self.src = {}
        self.derived = {}
        stem = pathlib.Path(L["mark"]).stem
        for k in ("mark", "mark_on_dark", "primary", "primary_on_dark"):
            if L.get(k):
                self.src[k] = b.p(L[k])
        if "primary" not in self.src:
            self.src["primary"] = self.src["mark"]
        light_txt = {k: self.src[k].read_text() for k in ("mark", "primary")}
        dark_swap = [(b.primary, b.on_dark), (b.ink, b.on_dark)]
        for k in ("mark", "primary"):
            dk = k + "_on_dark"
            if dk not in self.src:   # derived: primary colour -> white, accent kept
                self.derived[dk] = swap(light_txt[k], dark_swap)
        for k in ("mark", "primary"):
            self.derived[k + "_mono"] = swap_all(light_txt[k], b.primary)
            self.derived[k + "_mono_white"] = swap_all(light_txt[k], "#FFFFFF")
        self.files = {}
        for k, p in self.src.items():
            self.files[k] = p
        for k, txt in self.derived.items():
            f = self.dir / f"{stem}-{k}.svg"
            f.write_text(txt)
            self.files[k] = f
        self.accent_in_mark = b.accent and b.accent in svg_colours(light_txt["mark"])

    def svg(self, key):
        return self.files[key]

    def text(self, key):
        return self.files[key].read_text()

    def vb(self, key="mark"):
        return viewbox(self.text(key))

    def png(self, key, size=3000):
        """PNG of a logo key (or an existing PNG next to a master SVG, if the user supplied one)."""
        f = self.files[key]
        out = self.dir / f"{f.stem}.png"
        if not out.exists() or out.stat().st_mtime < f.stat().st_mtime:
            subprocess.run([rsvg(), "-w", str(size), "-o", str(out), str(f)], check=True)
        return out

    def bbox(self, key="mark"):
        """Ink bounds in viewBox units, measured from an rsvg render of the viewBox."""
        f = self.files[key]
        vx, vy, vw, vh = viewbox(f.read_text())
        meas = self.dir / f"{f.stem}-measure.png"
        subprocess.run([rsvg(), "-w", "2000", "-o", str(meas), str(f)], check=True)
        out = subprocess.run([magick(), str(meas), "-alpha", "extract", "-threshold", "3%", "-format", "%@ %w %h", "info:"],
                             check=True, capture_output=True, text=True).stdout.split()
        geo, W, H = out[0], float(out[1]), float(out[2])
        m = re.match(r"(\d+)x(\d+)\+(\d+)\+(\d+)", geo)
        w, h, x, y = (float(v) for v in m.groups())
        sx, sy = vw / W, vh / H
        return (vx + x * sx, vy + y * sy, vx + (x + w) * sx, vy + (y + h) * sy)

    def inline(self, key, swaps=(), uid=[0]):
        """Inner markup of a logo SVG, paths verbatim, ids made unique."""
        inner = svg_inner(self.text(key))
        uid[0] += 1
        for i in re.findall(r'id="([^"]+)"', inner):
            inner = inner.replace(f'id="{i}"', f'id="{i}-{uid[0]}"').replace(f"url(#{i})", f"url(#{i}-{uid[0]})")
        return swap(inner, swaps)


def resolve_logo(b: Brand, logos: Logos, name):
    """A placement 'logo' value: a logo key, a file in assets/render, or a path relative to brand.json."""
    if name in logos.files:
        return logos.png(name)
    for d in (b.out / "assets" / "render", b.out / "assets" / "logo"):
        if (d / name).exists():
            return d / name
    p = b.p(name)
    if p and p.exists():
        return p
    raise SystemExit(f"logo not found: {name}")


# ----------------------------------------------------------------------------------------- design-system tokens
def _strip_css_comments(s):
    return re.sub(r"/\*.*?\*/", "", s, flags=re.S)


def _css_block(css, selector):
    """Declarations of the rule whose selector is exactly `selector` (comments stripped)."""
    m = re.search(r"(?:^|[}\s])" + re.escape(selector) + r"\s*\{([^}]*)\}", css)
    return dict((k, v.strip()) for k, v in re.findall(r"--([\w-]+)\s*:\s*([^;]+);", m.group(1))) if m else None


def _flatten_json(o, path=""):
    out = {}
    if isinstance(o, dict):
        if "$value" in o:
            v = o["$value"]
            out[path] = ", ".join(map(str, v)) if isinstance(v, list) else str(v)
            return out
        for k, v in o.items():
            if not k.startswith("$"):
                out.update(_flatten_json(v, f"{path}.{k}" if path else k))
    return out


def read_tokens(b):
    """Tokens of an existing design system, per theme: {theme: {name: value}}.

    brand.json design_system:
      tokens_css   path to a CSS file with custom properties; ":root{...}" is the base of every theme
      tokens_json  path to W3C-style tokens (color.<theme>.<role>.$value, font.size.body.$value, ...)
      prefix       CSS variable prefix shared by both files, e.g. "ds-" (JSON colour roles get it added)
      themes       {"Light": {"css": ":root", "json": "light"}, "Black": {"css": ":root[data-theme=\"black\"]", "json": "black"}}
    Names: CSS variables without "--" ("ds-fs-body"), JSON paths with dots ("font.size.body").
    The CSS file wins where both define the same name. Returns {} when no token file is configured.
    """
    ds = b.c.get("design_system") or {}
    jp, cp = b.p(ds.get("tokens_json")) if ds.get("tokens_json") else None, b.p(ds.get("tokens_css")) if ds.get("tokens_css") else None
    if not ((jp and jp.exists()) or (cp and cp.exists())):
        return {}
    prefix = ds.get("prefix", "")
    themes = {k: (v if isinstance(v, dict) else {"css": v}) for k, v in (ds.get("themes") or {"Light": {"css": ":root"}}).items()}
    base, per = {}, {t: {} for t in themes}
    if jp and jp.exists():
        flat = _flatten_json(json.loads(jp.read_text()))
        base.update({k: v for k, v in flat.items() if not k.startswith("color.")})
        for t, sel in themes.items():
            if sel.get("json"):
                pre = f"color.{sel['json']}."
                per[t].update({prefix + k[len(pre):]: v for k, v in flat.items() if k.startswith(pre)})
    if cp and cp.exists():
        css = _strip_css_comments(cp.read_text())
        base.update(_css_block(css, ":root") or {})
        for t, sel in themes.items():
            if sel.get("css"):
                blk = _css_block(css, sel["css"])
                if blk is None:
                    raise SystemExit(f"design_system.themes.{t}: selector {sel['css']!r} not found in {cp.name}")
                per[t].update(blk)
    return {t: {**base, **per[t]} for t in themes}


def token_value(vals, ref):
    """Resolve a reference: '--ds-fs-body' / 'ds-fs-body' / 'font.size.body', or a literal (returned as is)."""
    if isinstance(ref, (int, float)):
        return ref
    key = ref[2:] if ref.startswith("--") else ref
    if ref.startswith("--") or key in vals:
        if key not in vals:
            raise SystemExit(f"token {ref} not found in the design-system files")
        v = vals[key]
        m = re.fullmatch(r"var\(--([\w-]+)\)", v.strip())
        return token_value(vals, "--" + m.group(1)) if m else v
    return ref


def to_px(v):
    v = str(v).strip()
    if v.endswith("rem"):
        return round(float(v[:-3]) * 16, 2)
    if v.endswith("px"):
        return float(v[:-2])
    return float(v)
