# Print the brand book to deck.pdf with Chrome via Playwright (local files only).
#   uv run --with playwright --with pypdf scripts/make_pdf.py brand.json
# Each page is printed on its own 1920 x 1080 px PDF page and the pages are then joined: Chrome shrinks
# a long multi-page HTML document inconsistently when printed in one go. Text and logo art stay vector.
import io, json, pathlib, sys
from playwright.sync_api import sync_playwright
from pypdf import PdfReader, PdfWriter

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from brandlib import Brand, config_path

B = Brand(config_path())
SRC = B.out / "src"
pages = json.loads((SRC / "pages.json").read_text())
w = PdfWriter()
with sync_playwright() as p:
    try:
        b = p.chromium.launch(channel="chrome")
    except Exception:
        b = p.chromium.launch()
    pg = b.new_page(viewport={"width": 1920, "height": 1080})
    for q in pages:
        pg.goto((SRC / f"{q['file']}.html").as_uri(), wait_until="load")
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
