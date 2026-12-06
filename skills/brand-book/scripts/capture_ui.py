# OPTIONAL: screenshot real components from an existing, locally running design-system site.
# Only needed when brand.json has design_system.url + design_system.shots. Without it the Digital pages
# render the built-in component sheet (templates/components.css) themed with the brand colours.
#   uv run --with playwright scripts/capture_ui.py brand.json
# brand.json:
#   "design_system": {"url": "http://127.0.0.1:8000/", "theme_attr": "data-theme", "screenshots_dir": "ui",
#                     "shots": [{"name": "buttons", "selector": "#buttons .demo", "theme": "light"}, ...],
#                     "components": [["buttons", "Buttons"], ["cards", "Cards"], ...]}
# Screenshots are never redrawn or retouched; they go into the book as they are.
import pathlib, sys
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from brandlib import Brand, config_path

B = Brand(config_path())
DS = B.c.get("design_system") or {}
if not DS.get("url") or not DS.get("shots"):
    raise SystemExit("no design_system.url / shots in brand.json: nothing to capture (the built-in component sheet is used)")
OUT = B.p(DS.get("screenshots_dir", "ui")); OUT.mkdir(parents=True, exist_ok=True)
attr = DS.get("theme_attr", "data-theme")
with sync_playwright() as p:
    try:
        b = p.chromium.launch(channel="chrome")
    except Exception:
        b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 1280, "height": 900}, device_scale_factor=2)
    pg.goto(DS["url"], wait_until="networkidle")
    pg.evaluate("document.fonts.ready")
    for s in DS["shots"]:
        if s.get("theme"):
            pg.evaluate(f"document.documentElement.setAttribute('{attr}', '{s['theme']}')")
            pg.wait_for_timeout(300)
        el = pg.locator(s["selector"]).first
        el.scroll_into_view_if_needed(); pg.wait_for_timeout(250)
        el.screenshot(path=str(OUT / f"{s['name']}.png"), animations="disabled")
        print(s["name"], s.get("theme", ""), "ok")
    if DS.get("website_url"):
        pg.set_viewport_size({"width": 1280, "height": 800})
        pg.goto(DS["website_url"], wait_until="load"); pg.wait_for_timeout(3000)
        pg.screenshot(path=str(OUT / "website.png"))
        print("website first screen ok")
    b.close()
