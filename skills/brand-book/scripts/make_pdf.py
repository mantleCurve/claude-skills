# Print the brand book to deck.pdf with Chrome via Playwright (local files only).
#   uv run --with playwright --with pypdf scripts/make_pdf.py brand.json
# Each page is printed on its own 1920 x 1080 px PDF page and the pages are then joined: Chrome shrinks
# a long multi-page HTML document inconsistently when printed in one go. Text and logo art stay vector;
# photos are printed from 1800 px JPEG copies (src/print-img/) to keep the file small.
import io, json, pathlib, re, subprocess, sys
from playwright.sync_api import sync_playwright
from pypdf import PdfReader, PdfWriter

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from brandlib import Brand, config_path, magick

B = Brand(config_path())
SRC = B.out / "src"
pages = json.loads((SRC / "pages.json").read_text())
SCENES = B.p(B.c.get("scenes_dir", "scenes"))
PI = SRC / "print-img"; PI.mkdir(exist_ok=True)


def print_copy(q):
    """The page with every photo (composites, raw scenes) swapped for an 1800 px JPEG copy, so the PDF
    stays small. Logo art, text and UI screenshots are untouched."""
    h = (SRC / f"{q['file']}.html").read_text()
    def swap(m):
        rel = m.group(2); f = (SRC / rel).resolve()
        if not ("composites/" in rel or SCENES in f.parents) or not f.exists():
            return m.group(0)
        out = PI / (f.parent.name + "-" + f.stem + ".jpg")
        if not out.exists() or out.stat().st_mtime < f.stat().st_mtime:
            subprocess.run([magick(), str(f), "-resize", "1800x1800>", "-quality", "86", str(out)], check=True)
        return f'{m.group(1)}print-img/{out.name}"'
    h = re.sub(r'(src=")([^"]+\.png)"', swap, h)
    out = SRC / f"{q['file']}.print.html"
    out.write_text(h)
    return out

w = PdfWriter()
with sync_playwright() as p:
    try:
        b = p.chromium.launch(channel="chrome")
    except Exception:
        b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 1920, "height": 1080})
    for q in pages:
        pg.goto(print_copy(q).as_uri(), wait_until="load")
        pg.evaluate("document.fonts.ready")
        pg.wait_for_timeout(250)
        data = pg.pdf(width="1920px", height="1080px", print_background=True, margin={"top": "0", "right": "0", "bottom": "0", "left": "0"})
        r = PdfReader(io.BytesIO(data))
        assert len(r.pages) == 1, f"page {q['n']} printed as {len(r.pages)} PDF pages (content overflows)"
        w.add_page(r.pages[0])
    b.close()
w.add_metadata({"/Title": f"{B.name} brand guidelines {B.edition}".strip(), "/Author": B.name, "/Subject": "Brand guidelines"})
w.compress_identical_objects()
with open(B.out / "deck.pdf", "wb") as f:
    w.write(f)
print(f"deck.pdf written ({len(pages)} pages)")
