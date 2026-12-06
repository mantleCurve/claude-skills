# Text clipping and overflow check on every page (local files only).
#   uv run --with playwright scripts/check_layout.py brand.json
# Fails when: body copy runs into the footer or above the page counter, any text element is clipped
# by an overflow:hidden box, anything sticks out past the 1920 px page, or the title is not two lines.
import json, pathlib, sys
from playwright.sync_api import sync_playwright

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from brandlib import Brand, config_path

B = Brand(config_path())
SRC = B.out / "src"
pages = json.loads((SRC / "pages.json").read_text())
JS = """() => {
  const out = [], R = e => e.getBoundingClientRect();
  const body = document.querySelector('.body'), foot = document.querySelector('.foot'), idx = document.querySelector('.idx');
  if (body && foot && R(body).bottom > R(foot).top - 4) out.push('body copy overlaps the footer');
  if (body && idx && R(body).top < R(idx).bottom + 8) out.push('body copy too long: reaches the page counter');
  const t = document.querySelector('.title'); if (t) { const lh = parseFloat(getComputedStyle(t).lineHeight) || 61;
    if (R(t).height > lh * 2.2) out.push('title wraps to more than two lines'); }
  for (const e of document.querySelectorAll('.slide *')) {
    const r = R(e); if (r.right > 1922 || r.bottom > 1082) { if (e.closest('.tile')) continue; out.push('outside page: ' + e.tagName + '.' + e.className); }
    if (e.closest('svg')) continue;   // SVG text has no meaningful scroll box
    if (!e.childNodes.length || ![...e.childNodes].some(n => n.nodeType === 3 && n.textContent.trim())) continue;
    const cs = getComputedStyle(e);
    if ((cs.overflow === 'hidden' || cs.whiteSpace === 'nowrap') && (e.scrollWidth > e.clientWidth + 2 || e.scrollHeight > e.clientHeight + 2) && e.clientWidth > 0)
      out.push('clipped text: "' + e.textContent.trim().slice(0, 40) + '"');
  }
  return [...new Set(out)].slice(0, 12);
}"""
bad = 0
with sync_playwright() as p:
    try:
        b = p.chromium.launch(channel="chrome")
    except Exception:
        b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 1920, "height": 1080})
    for q in pages:
        pg.goto((SRC / f"{q['file']}.html").as_uri(), wait_until="load")
        pg.evaluate("document.fonts.ready"); pg.wait_for_timeout(150)
        issues = pg.evaluate(JS)
        bad += bool(issues)
        print(("FAIL " if issues else "PASS ") + q["file"] + ("" if not issues else ": " + "; ".join(issues)))
    b.close()
print("LAYOUT OK" if not bad else f"{bad} PAGE(S) WITH LAYOUT PROBLEMS")
sys.exit(1 if bad else 0)
