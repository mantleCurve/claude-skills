# Composite the real logo (or typeset brand graphics) into the flat magenta placeholder regions of
# generated photo scenes.
#   uv run --with opencv-python-headless --with numpy scripts/place_logo.py brand.json [scene ...]
# Reads <scenes_dir>/<scene>.png + placements.json (path in brand.json "placements"), writes
# <out>/src/composites/<name>.png and prints one check line per scene (regions found, magenta left,
# logo overlap per region (1 px tolerant, 1.0 = exact shape)).
#
# The logo is never redrawn: a master PNG (rendered from the master SVG, or a single-colour copy whose
# alpha is the master's) is scaled uniformly (aspect kept) and perspective-warped into the region.
# Finishes (embroidery, woven, frosted, etched, engraved, dimensional, halo) only change colour/light
# inside or around the exact shape; they never change its outline.
import json, sys, pathlib
import cv2, numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from brandlib import Brand, Logos, config_path, resolve_logo

B = Brand(config_path())
LG = Logos(B)
CFG = json.loads(B.p(B.c.get("placements", "placements.json")).read_text())
SCENES = B.p(B.c.get("scenes_dir", "scenes"))
RENDER = B.out / "assets" / "render"
OUT = B.out / "src" / "composites"; OUT.mkdir(parents=True, exist_ok=True)


def hexbgr(h):
    return np.array([int(h[i:i + 2], 16) for i in (5, 3, 1)], np.float32)


def magenta_mask(img, loose=False):
    hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    lo = (138, 70, 90) if loose else (140, 120, 120)
    return cv2.inRange(hsv, lo, (172, 255, 255))


def load_logo(name):
    """name: a logo key (mark, mark_on_dark, primary, primary_mono_white, ...) or a file in assets/render."""
    im = cv2.imread(str(resolve_logo(B, LG, name)), cv2.IMREAD_UNCHANGED)
    if im.ndim == 2:
        im = cv2.cvtColor(im, cv2.COLOR_GRAY2BGRA)
    if im.shape[2] == 3:
        im = np.dstack([im, np.full(im.shape[:2], 255, np.uint8)])
    return im


def order_quad(q):
    """tl,tr,br,bl. Corners sorted clockwise; the start is chosen so the 'top' edge is the most
    horizontal edge lying above the centre (robust for squares seen near 45 degrees)."""
    q = np.float32(q).reshape(4, 2); c = q.mean(0)
    q = q[np.argsort(np.arctan2(q[:, 1] - c[1], q[:, 0] - c[0]))]      # clockwise on screen (y down)
    best, bk = None, 0
    for k in range(4):
        a, b = q[k], q[(k + 1) % 4]
        v = b - a; mid_y = (a[1] + b[1]) / 2
        if v[0] <= 0 or mid_y > c[1]:
            continue
        score = abs(np.arctan2(v[1], v[0]))
        if best is None or score < best:
            best, bk = score, k
    return np.float32([q[(bk + i) % 4] for i in range(4)])


def make_pattern(spec, out_w, out_h):
    """Half-drop repeat of the COMPLETE mark (master PNG, uniform scale) on a background.
    spec: {"logo": file, "bg": hex or null (transparent), "mark": mark width px, "gap": cell/mark ratio}"""
    logo = load_logo(spec["logo"])
    ys, xs = np.where(logo[..., 3] > 8)
    crop = logo[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    if spec.get("mark_h"):   # mark height as a fraction of the band height (manifestation bands, tape)
        mw = max(8, int(out_h * spec["mark_h"] * crop.shape[1] / crop.shape[0]))
    else:
        mw = int(spec.get("mark", 60))
    s = mw / crop.shape[1]
    mk = cv2.resize(crop, None, fx=s, fy=s, interpolation=cv2.INTER_AREA)
    mh = mk.shape[0]; cw = int(mw * spec.get("gap", 1.8)); ch = int(mh * spec.get("gap", 1.8) * 1.05)
    if spec.get("mark_h"):
        ch = 2 * out_h   # one centred row, no half-drop inside a narrow band
    if spec.get("columns"):   # whole columns only: every mark across the width is complete
        n = int(spec["columns"]); cw = out_w // n
        canvas = np.zeros((out_h + 2 * ch, out_w, 4), np.float32)
        if spec.get("bg"):
            canvas[..., :3] = hexbgr(spec["bg"]); canvas[..., 3] = 255
        a = mk[..., 3:4].astype(np.float32) / 255; rgb = mk[..., :3].astype(np.float32)
        for col in range(n):
            x = col * cw + (cw - mw) // 2
            for y in range((ch // 2) if col % 2 else 0, canvas.shape[0] - mh, ch):
                reg = canvas[y:y + mh, x:x + mw]
                reg[..., :3] = rgb * a + reg[..., :3] * (1 - a); reg[..., 3:4] = 255 * a + reg[..., 3:4] * (1 - a)
        return canvas[ch // 2: ch // 2 + out_h]
    # Whole marks only: the grid is centred in the region and every mark lies fully inside it.
    canvas = np.zeros((out_h, out_w, 4), np.float32)
    if spec.get("bg"):
        canvas[..., :3] = hexbgr(spec["bg"]); canvas[..., 3] = 255
    a = mk[..., 3:4].astype(np.float32) / 255; rgb = mk[..., :3].astype(np.float32)
    ncol = max(1, (out_w - mw) // cw + 1)
    x0 = (out_w - ((ncol - 1) * cw + mw)) // 2
    for col in range(ncol):
        x = x0 + col * cw
        if spec.get("mark_h"):
            ys_ = [(out_h - mh) // 2]
        else:
            off = (ch // 2) if col % 2 else 0
            nrow = max(1, (out_h - mh - (ch // 2)) // ch + 1)
            y0 = (out_h - ((nrow - 1) * ch + mh + ch // 2)) // 2
            ys_ = [y0 + off + r * ch for r in range(nrow)]
        for y in ys_:
            if x < 0 or y < 0 or x + mw > out_w or y + mh > out_h:
                continue
            reg = canvas[y:y + mh, x:x + mw]
            reg[..., :3] = rgb * a + reg[..., :3] * (1 - a)
            reg[..., 3:4] = 255 * a + reg[..., 3:4] * (1 - a)
    return canvas


def surface_texture(scene, mask_all, rx, ry, rw, rh, band=40):
    """High-pass texture of the surface beside the region, mirrored-tiled to cover the bbox + 6 px."""
    H, W = scene.shape[:2]
    need_h, need_w = rh + 12, rw + 12
    cands = [(ry - 10 - band, rx - 6, band, need_w), (ry + rh + 10, rx - 6, band, need_w),
             (ry - 6, rx - 10 - band, need_h, band), (ry - 6, rx + rw + 10, need_h, band)]
    best = None
    for y, x, h, w in cands:
        if y < 0 or x < 0 or y + h > H or x + w > W or mask_all[y:y + h, x:x + w].any():
            continue
        patch = scene[y:y + h, x:x + w].astype(np.float32)
        low = cv2.GaussianBlur(patch, (0, 0), 6)
        score = float(low.std(axis=(0, 1)).mean())
        if best is None or score < best[0]:
            best = (score, patch - low, h == band)
    if best is None or best[0] > 12:
        return None
    hp, horizontal = best[1], best[2]
    if horizontal:
        reps = int(np.ceil(need_h / hp.shape[0])) + 1
        return np.concatenate([hp if i % 2 == 0 else hp[::-1] for i in range(reps)], 0)[:need_h, :need_w]
    reps = int(np.ceil(need_w / hp.shape[1])) + 1
    return np.concatenate([hp if i % 2 == 0 else hp[:, ::-1] for i in range(reps)], 1)[:need_h, :need_w]


def fit_surface(scene, region, mask_all, contour):
    """Quadratic surface fit (light falloff) from the ring of real surface around the region."""
    H, W = scene.shape[:2]
    ring = cv2.dilate(region, np.ones((41, 41), np.uint8)) & ~cv2.dilate(region, np.ones((13, 13), np.uint8)) \
        & ~cv2.dilate(mask_all, np.ones((13, 13), np.uint8))
    ys, xs = np.nonzero(ring)
    rx, ry, rw, rh = cv2.boundingRect(contour)
    nx = lambda v: (v - (rx + rw / 2)) / max(rw, 1); ny = lambda v: (v - (ry + rh / 2)) / max(rh, 1)
    terms = lambda X, Y: np.stack([np.ones_like(X), nx(X), ny(Y), nx(X) ** 2, ny(Y) ** 2, nx(X) * ny(Y)], 1)
    A = terms(xs.astype(np.float64), ys.astype(np.float64)); vals = scene[ys, xs].astype(np.float64)
    coef, *_ = np.linalg.lstsq(A, vals, rcond=None)
    resid = vals - A @ coef
    keep = np.abs(resid).max(1) < 3 * np.abs(resid).std(0).max() + 1
    coef, *_ = np.linalg.lstsq(A[keep], vals[keep], rcond=None)
    noise = float(np.clip((vals[keep] - A[keep] @ coef).std(), 0.5, 6.0))
    gy, gx = np.nonzero(cv2.dilate(region, np.ones((5, 5), np.uint8)))
    surf = terms(gx.astype(np.float64), gy.astype(np.float64)) @ coef
    return gy, gx, surf, noise, (rx, ry, rw, rh)


def stitch_texture(alpha, angle_deg=40, period=3.2):
    """Satin-stitch light pattern (brightness only) for embroidery/woven finishes."""
    H, W = alpha.shape
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    t = np.deg2rad(angle_deg)
    stripes = 0.5 + 0.5 * np.sin(2 * np.pi * (xx * np.cos(t) + yy * np.sin(t)) / period)
    rng = np.random.default_rng(11)
    jitter = cv2.GaussianBlur(rng.normal(0, 1, (H, W)).astype(np.float32), (0, 0), 1.2)
    light = 0.86 + 0.22 * stripes + 0.05 * jitter
    # raised thread: lit on the upper-left edge, shaded on the lower-right edge
    gx = cv2.Sobel(alpha, cv2.CV_32F, 1, 0, ksize=3); gy = cv2.Sobel(alpha, cv2.CV_32F, 0, 1, ksize=3)
    light += 0.35 * (gx + gy) / 4.0
    return np.clip(light, 0.6, 1.25)


def place(scene, contour, rule, mask_all):
    H, W = scene.shape[:2]
    region = np.zeros((H, W), np.uint8)
    cv2.drawContours(region, [contour], -1, 255, cv2.FILLED)
    b_, g_, r_ = [scene[..., i].astype(int) for i in range(3)]
    strong = ((r_ > 150) & (b_ > 150) & (g_ < 120)).astype(np.uint8) * 255
    region |= strong & cv2.dilate(region, np.ones((15, 15), np.uint8))
    if rule.get("convex", True):
        hull_all = cv2.convexHull(cv2.findNonZero(region))
        region = np.zeros((H, W), np.uint8); cv2.fillConvexPoly(region, hull_all.reshape(-1, 2), 255)
    else:   # something stands on the surface (a cup on a coaster): keep the real outline
        region = cv2.morphologyEx(region, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
    grown = cv2.dilate(region, np.ones((5, 5), np.uint8))

    fill = rule.get("fill", "surround")
    shade = None; grain_add = None
    gy, gx, surf, noise, (rx, ry, rw, rh) = fit_surface(scene, region, mask_all, contour)
    if fill in ("surround", "pattern"):
        tex = surface_texture(scene, mask_all, rx, ry, rw, rh)
        grain = tex[gy - (ry - 6), gx - (rx - 6)] if tex is not None else \
            np.random.default_rng(int(rx * 7 + ry)).normal(0, noise, (len(gx), 1))
        scene[gy, gx] = np.clip(surf, 0, 255).astype(np.uint8)
        grain_add = (gy, gx, grain)
        luma = surf @ np.array([0.114, 0.587, 0.299])
        shade = np.zeros((H, W), np.float32); shade[gy, gx] = np.clip(luma / np.median(luma), 0.8, 1.12)
    else:
        if fill == "above":   # paint the panel in the wall's own colour, sampled just above it
            band = scene[max(0, ry - 40):max(1, ry - 8), rx:rx + rw].reshape(-1, 3)
            fill = "#%02x%02x%02x" % tuple(int(v) for v in np.median(band, axis=0)[::-1])
        scene[grown > 0] = hexbgr(fill)
        luma = surf @ np.array([0.114, 0.587, 0.299])   # keep the scene's light falloff on painted panels
        if rule.get("keep_light", True):
            shade = np.zeros((H, W), np.float32); shade[gy, gx] = np.clip(luma / max(np.median(luma), 1), 0.85, 1.1)
            reg = grown > 0
            scene[reg] = np.clip(scene[reg].astype(np.float32) * shade[reg][:, None], 0, 255).astype(np.uint8)
    # pink fringe just outside the region: repaired from the background
    outer = cv2.dilate(region, np.ones((11, 11), np.uint8)) & ~grown
    hsv = cv2.cvtColor(scene, cv2.COLOR_BGR2HSV)
    pink = ((hsv[..., 0] >= 135) & (hsv[..., 0] <= 175) & (hsv[..., 1] > 25) & (outer > 0)).astype(np.uint8) * 255
    if pink.any():
        scene[:] = cv2.inpaint(scene, cv2.dilate(pink, np.ones((3, 3), np.uint8)) & ~grown, 3, cv2.INPAINT_TELEA)

    hull = cv2.convexHull(contour)
    quad = cv2.approxPolyDP(hull, 0.02 * cv2.arcLength(hull, True), True)
    if len(quad) != 4:
        quad = cv2.boxPoints(cv2.minAreaRect(contour))
    q = order_quad(quad)
    qw = (np.linalg.norm(q[1] - q[0]) + np.linalg.norm(q[2] - q[3])) / 2
    qh = (np.linalg.norm(q[3] - q[0]) + np.linalg.norm(q[2] - q[1])) / 2
    inside = (grown[..., None] > 0)

    # ---- pattern fill: complete marks, half-drop, perspective-warped into the region
    if fill == "pattern":
        spec = rule["pattern"]
        pw, ph = int(spec.get("width", 900)), int(round(spec.get("width", 900) * qh / max(qw, 1)))
        pat = make_pattern(spec, pw, ph)
        src = np.float32([[0, 0], [pw, 0], [pw, ph], [0, ph]])
        M = cv2.getPerspectiveTransform(src, q)
        prgb = cv2.warpPerspective(pat[..., :3] * (pat[..., 3:4] / 255), M, (W, H))
        pa = cv2.warpPerspective(pat[..., 3] / 255, M, (W, H))[..., None] * inside * spec.get("opacity", 1.0)
        base = scene.astype(np.float32)
        comp = prgb * inside * spec.get("opacity", 1.0)
        if shade is not None:
            comp = comp * shade[..., None]
        scene[:] = np.clip(comp + base * (1 - pa), 0, 255).astype(np.uint8)
        if spec.get("border"):   # thin border line inset from the edge (e.g. red line on a rug)
            inset = cv2.erode(region, np.ones((int(spec.get("border_inset", 14)),) * 2, np.uint8))
            line = inset & ~cv2.erode(inset, np.ones((int(spec.get("border_w", 4)),) * 2, np.uint8))
            scene[line > 0] = hexbgr(spec["border"])

    iou = None
    if rule.get("logo"):
        logo = load_logo(rule["logo"])
        ys, xs = np.where(logo[..., 3] > 8)
        x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
        cw, ch = x1 - x0, y1 - y0
        p = rule.get("pad", 0.1)
        s = min(qw * (1 - 2 * p) / cw, qh * (1 - 2 * p) / ch)       # uniform scale only
        pre = min(1.0, 2.0 * s)
        if pre < 1.0:
            logo = cv2.resize(logo, None, fx=pre, fy=pre, interpolation=cv2.INTER_AREA)
            x0, y0, cw, ch, s = x0 * pre, y0 * pre, cw * pre, ch * pre, s / pre
        ax, ay = rule.get("align", [0.5, 0.5])   # where the logo sits inside the padded region
        cx = x0 + cw / 2 + (0.5 - ax) * (qw * (1 - 2 * p) / s - cw)
        cy = y0 + ch / 2 + (0.5 - ay) * (qh * (1 - 2 * p) / s - ch)
        sw, sh = qw / s, qh / s
        src = np.float32([[cx - sw / 2, cy - sh / 2], [cx + sw / 2, cy - sh / 2],
                          [cx + sw / 2, cy + sh / 2], [cx - sw / 2, cy + sh / 2]])
        M = cv2.getPerspectiveTransform(src, q)
        rgb = logo[..., :3].astype(np.float32); a = logo[..., 3:4].astype(np.float32) / 255
        if rule.get("tint"):   # single-colour version: colour swapped, alpha (= geometry) untouched
            rgb[:] = hexbgr(rule["tint"])
        warped_rgb = cv2.warpPerspective(rgb * a, M, (W, H), flags=cv2.INTER_LINEAR)
        warped_a = cv2.warpPerspective(a[..., 0], M, (W, H), flags=cv2.INTER_LINEAR)[..., None]
        clip = (grown[..., None] > 0) if not rule.get("crop_ok") else (grown[..., None] > 0)
        warped_a = warped_a * clip; warped_rgb = warped_rgb * clip
        shape_a = warped_a.copy()                       # the exact logo shape, for the overlap check
        op = float(rule.get("opacity", 1.0))
        finish = rule.get("finish", "print")
        base = scene.astype(np.float32); before = base.copy()
        col = np.where(warped_a > 1e-3, warped_rgb / np.maximum(warped_a, 1e-3), 0)
        if finish in ("embroidery", "woven"):
            light = stitch_texture(warped_a[..., 0], period=2.6 if finish == "woven" else 3.4)[..., None]
            col = col * light
            # thread sits proud of the cloth: a 1 px soft shadow under the shape
            sh = cv2.GaussianBlur(warped_a[..., 0], (0, 0), 1.2); sh = np.roll(np.roll(sh, 1, 0), 1, 1)[..., None]
            base = base * (1 - 0.35 * sh * (1 - warped_a))
        if finish == "engraved":     # cut into wood/stone: darker tone of the surface itself
            col = base * 0.55
        if finish == "etched":       # etched glass / mirror: frosted white
            col = np.full_like(base, 235.0); op = op if "opacity" in rule else 0.55
        if finish == "frosted":      # frosted vinyl on clear glass
            col = np.full_like(base, 245.0); op = op if "opacity" in rule else 0.8
            warped_a = cv2.GaussianBlur(warped_a[..., 0], (0, 0), 0.6)[..., None]
        if finish == "dimensional":  # stand-off letters: soft cast shadow below-right
            off = max(2, int(round(qh * 0.012)))
            sh = cv2.GaussianBlur(warped_a[..., 0], (0, 0), max(1.5, qh * 0.008))
            sh = np.roll(np.roll(sh, off, 0), off // 2, 1)[..., None]
            base = base * (1 - 0.45 * sh * (1 - warped_a))
        if finish == "halo":         # backlit halo letters: soft light behind, letters face unlit
            glow = cv2.GaussianBlur(warped_a[..., 0], (0, 0), max(4, qh * 0.025))[..., None]
            base = np.clip(base + glow * np.array([120, 115, 110], np.float32) * 1.4, 0, 255)
            col = col * 0.82
        if shade is not None and finish not in ("halo",):
            col = col * shade[..., None]
        wa = warped_a * op
        scene[:] = np.clip(col * wa + base * (1 - wa), 0, 255).astype(np.uint8)
        # overlap check: re-detect the logo from the composite and compare with the exact shape
        if finish not in ("etched", "frosted", "engraved") and op >= 0.9 and not rule.get("tint") \
                and not (RENDER / rule["logo"]).exists():
            ref = shape_a[..., 0] > 0.5
            det = (np.abs(scene.astype(np.float32) - before).max(2) > 40) & (grown > 0)
            if finish in ("embroidery", "woven", "halo", "dimensional"):   # shadow/glow pixels lie outside the shape by design
                det &= cv2.dilate(ref.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
            # boundary-tolerant overlap (1 px): plain IoU punishes anti-aliased edges on small logos
            k3 = np.ones((3, 3), np.uint8)
            ref_d = cv2.dilate(ref.astype(np.uint8), k3) > 0; det_d = cv2.dilate(det.astype(np.uint8), k3) > 0
            iou = min((det & ref_d).sum() / max(det.sum(), 1), (ref & det_d).sum() / max(ref.sum(), 1))
    if grain_add is not None:   # the cloth/paper texture runs through the print as well
        gy, gx, grain = grain_add
        scene[gy, gx] = np.clip(scene[gy, gx].astype(np.float32) + grain * rule.get("grain", 0.9), 0, 255).astype(np.uint8)
    return q, qw, qh, iou


def run(name):
    cfg = CFG[name]
    src = SCENES / f"{cfg.get('scene', name)}.png"
    scene = cv2.imread(str(src))
    H, W = scene.shape[:2]
    mask = magenta_mask(scene)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    contours = [c for c in cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0]
                if cv2.contourArea(c) >= 0.0004 * mask.size]
    rules = cfg["rules"]; ious = []
    if cfg.get("largest_only") and contours:   # e.g. a floor reflection of the panel: repaint it, no logo
        contours.sort(key=cv2.contourArea, reverse=True)
        for c in contours[1:]:   # reflection: keep its light, take the floor's own colour (chroma)
            reg = np.zeros(mask.shape, np.uint8); cv2.drawContours(reg, [c], -1, 255, cv2.FILLED)
            zone = cv2.dilate(reg, np.ones((41, 41), np.uint8))
            ring = cv2.dilate(reg, np.ones((81, 81), np.uint8)) & ~zone
            lab = cv2.cvtColor(scene, cv2.COLOR_BGR2LAB).astype(np.float32)
            ab = np.median(lab[ring > 0][:, 1:], axis=0)
            z = zone > 0
            lab[z, 1:] = ab; lab[z, 0] = np.minimum(lab[z, 0], np.percentile(lab[ring > 0][:, 0], 90) + 6)
            scene[:] = cv2.cvtColor(np.clip(lab, 0, 255).astype(np.uint8), cv2.COLOR_LAB2BGR)
        contours = contours[:1]
    for c in contours:
        m = cv2.moments(c); cxy = np.array([m["m10"] / m["m00"] / W, m["m01"] / m["m00"] / H])
        anchored = [r for r in rules if "at" in r]
        if anchored:
            i = int(np.argmin([np.linalg.norm(cxy - np.array(r["at"])) if "at" in r else 9 for r in rules]))
        else:
            i = 0
        q, qw, qh, iou = place(scene, c, rules[i], mask)
        if iou is not None:
            ious.append(iou)
        print(f"  {name}: region ({cxy[0]:.2f},{cxy[1]:.2f}) {qw:.0f}x{qh:.0f}px -> {rules[i].get('logo', 'pattern')} "
              f"{rules[i].get('finish', '')} IoU={'-' if iou is None else f'{iou:.3f}'}")
    if cfg.get("clean_reflections"):   # faint magenta reflections (glossy floors): take the floor's chroma
        hsv = cv2.cvtColor(scene, cv2.COLOR_BGR2HSV)
        pinkish = ((hsv[..., 0] >= 135) & (hsv[..., 0] <= 175) & (hsv[..., 1] > 40)).astype(np.uint8) * 255
        pinkish = cv2.morphologyEx(pinkish, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
        zone = cv2.dilate(pinkish, np.ones((25, 25), np.uint8))
        ring = cv2.dilate(zone, np.ones((61, 61), np.uint8)) & ~zone
        if zone.any() and ring.any():
            lab = cv2.cvtColor(scene, cv2.COLOR_BGR2LAB).astype(np.float32)
            lab[zone > 0, 1:] = np.median(lab[ring > 0][:, 1:], axis=0)
            scene[:] = cv2.cvtColor(np.clip(lab, 0, 255).astype(np.uint8), cv2.COLOR_LAB2BGR)
    rng = np.random.default_rng(7)
    scene = np.clip(scene.astype(np.float32) + rng.normal(0, 1.4, scene.shape), 0, 255).astype(np.uint8)
    b, g, r = [scene[..., i].astype(int) for i in range(3)]
    left = int(((r > 170) & (b > 170) & (g < 110)).sum())
    cv2.imwrite(str(OUT / f"{name}.png"), scene)
    ok = left == 0 and len(contours) > 0 and (not ious or min(ious) > 0.93)
    print(f"{'OK' if ok else 'CHECK'} {name}: regions={len(contours)} magenta_left={left} "
          f"min_overlap={'-' if not ious else f'{min(ious):.3f}'}")
    return ok


if __name__ == "__main__":
    names = [a for a in sys.argv[1:] if not a.endswith(".json")] or [k for k in CFG if not k.startswith("_")]
    bad = [n for n in names if not run(n)]
    if bad:
        print("CHECK:", " ".join(bad))
