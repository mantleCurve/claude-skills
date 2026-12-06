---
name: brand-book
description: Use when someone gives a logo (SVG) plus brand name, colours and fonts and wants a full brand book as a PDF - brand guidelines, identity manual, style guide or logo usage guide - covering logo rules, colour and type, a digital design system (type scale, light/dark themes, components, accessibility), stationery, merchandise and apparel mockups, packaging, signage and office interiors. Also for a shorter 9-page identity deck or a ~25-page standard book.
---

# Brand book: any logo in, full PDF brand book out

Give it a logo SVG, the brand name, its colours and its fonts. It builds a brand book of up to 44
pages (`deck.pdf`, page PNGs, a clickable `index.html` and a contact sheet). The book covers
identity, colour and type, a digital design system generated from the brand colours, imagery,
print, apparel, accessories, packaging, signage and interiors. Every page uses the same template.

**Core rule: the logo is never redrawn.** Every use is the exact master SVG (linked, or inlined with
its paths unchanged) at uniform scale. Single-colour versions are colour swaps of the master. On photo
pages an image model paints flat magenta placeholders and the real logo is composited into them.
`verify.py` checks all of this by pixel overlap against the master.

## Required inputs (ask for anything missing)

| Input | Notes |
|---|---|
| Logo SVG | The master mark. Optional extras: a primary lockup (mark + name) and on-dark versions. Missing on-dark versions are made by swapping the primary colour to the on-dark colour. |
| Brand name | Used as plain text in sentences, metadata and alt text |
| Colours | Name + HEX for each, primary first, with a rough share of a layout (%) |
| Fonts | A sans family (display/body) and a mono family. Font files (TTF/OTF, open licence) should be in the project so headless renders don't fall back to system fonts |

Optional: domain, contact email, wordmark style (e.g. a name with an accent-coloured dot), clear-space
unit, an existing design system to read tokens from, scope.

Write everything into a real project folder (for example `<project>/brand/`). Never use a temp dir.

## brand.json (schema by example)

Copy `examples/northwind-atelier/` (a fictional brand) into the project and edit it. Paths are relative
to brand.json.

```json
{
 "name": "Northwind Atelier", "edition": "2027",
 "domain": "northwind-atelier.example", "email": "studio@northwind-atelier.example",
 "wordmark": {"text": "Northwind.", "accent": ".", "weight": 500, "tracking": "0.01em"},
 "colours": [{"name": "Pine", "hex": "#1F3B33", "role": "Primary. Logo, headings.", "share": 55}, "..."],
 "roles": {"primary": "Pine", "accent": "Ember", "light": "Paper", "neutral": "Fog", "on_dark": "#EEF0EC", "ink": "#151917"},
 "fonts": {"sans": {"family": "Work Sans", "licence": "SIL OFL 1.1", "files": {"400": "fonts/WorkSans-Regular.ttf", "700": "..."}},
           "mono": {"family": "IBM Plex Mono", "files": {"400": "fonts/IBMPlexMono-Regular.ttf"}}},
 "logo": {"mark": "logo/mark.svg", "primary": "logo/lockup.svg", "mark_on_dark": "...", "primary_on_dark": "..."},
 "clear_space": {"x": 20, "x_label": "the stroke width of the N", "multiple": 2, "guides": [{"y": 150, "label": "baseline"}]},
 "pattern": {"motif_px": 56, "gap": 1.9, "crop": [cx, cy, zoom]},
 "watermark": {"width": 0.58, "opacity": 0.05, "corner_opacity": 0.30, "photo": "scene:wm-photo"},
 "ui": {"radius": 6, "layout": [["Content width", "1200 px"]]},
 "type_scale": [["Body", 17, 1.55, 400, "0.01em", "Sample text"]],
 "scope": "full",
 "out": "brand-book",
 "copy": "copy.json", "placements": "placements.json", "scenes": "scenes.json", "scenes_dir": "scenes",
 "design_system": {"tokens_css": "site/tokens.css", "tokens_json": "site/tokens.json", "prefix": "ds-",
                   "themes": {"Light": {"css": ":root", "json": "light"}, "Dark": {"css": ":root[data-theme=\"dark\"]", "json": "dark"}},
                   "map": {"bg": "ds-bg", "fg": "ds-fg", "action": "ds-action", "alert-fill": "ds-alert-fill"},
                   "type_scale": [["Body", "--ds-fs-body", "--ds-lh-body", "font.weight.regular", "--ds-track-body", "Sample"]],
                   "url": "http://127.0.0.1:8000/", "shots": [], "components": [], "screenshots_dir": "ui", "website_png": "..."}
}
```

**Optional: an existing design system.** Without `design_system`, the Digital pages are generated
from the brand colours. With `tokens_css` and/or `tokens_json`, the build reads the real tokens:
- `:root` is the base of every theme, and each theme selector overrides it. The CSS file wins over
  the JSON where both define a name.
- `map` sends page roles (`bg fg fg2 panel line action action-h on-action accent alert-fill on-alert
  alert-text ok focus focus-ink`) to token names.
- `type_scale` cells may be token references: `--css-var` or a JSON path such as `font.size.body`.
- Every imported value is tagged in the page HTML. `verify.py` parses the token files independently
  and fails if any value on the page differs.

Only `name`, `colours`, `logo.mark` and `fonts` are needed. `roles.accent_text` (a darker accent for
fills that carry text) is computed when white text on the accent fails 4.5:1.

**copy.json** holds the body copy for every page: 2 to 4 short paragraphs of real usage rules for
this brand, never lorem ipsum. You can give a different `title`, and photo pages list their
`photos`. Placeholders: `{wordmark} {name} {domain} {email} {edition} {hex:Colour} {contrast:A:B}`
(contrast is computed). Any page without copy renders a red TODO and fails verification.

## Scope: pick a size

| Scope | Pages | What |
|---|---|---|
| `core` | 9 | Primary logo, logomark, clear space, colour system, pattern, typography, signage, stationery, mockups |
| `standard` | ~25 | Cover and contents, identity incl. wordmark, variations and misuse, colour pairs, watermark, components, social, accessibility, print collateral, stationery, mockups, signage, with section dividers |
| `full` | 44 | Everything below |

Or give a list of page slugs. Dividers and contents are added automatically.

## Page template (every page)

1920×1080 on white. The title is two lines at the top left. The page counter `NN / total` sits under
it. Body copy goes bottom left in a 470 px column. The footer (wordmark + "brand guidelines" +
edition on the left, domain on the right) sits under the body. The visual panel is on the right,
x 640–1856 and y 64–1016, with 16 px gutters. Only the panel changes from page to page. Section
dividers show the section name on the primary colour with its page list. The contents page lists
every page with its number. `index.html` links each entry to its page. Template:
`templates/deck.css`.

## Section catalogue (full book)

| # | Page (slug) | Panel shows | Body copy must say |
|---|---|---|---|
| | **Cover, Contents** | Primary logo on primary colour; two-column contents with page numbers | Edition, what the book covers, contact |
| | **Identity** | | |
| | `primary-logo` | Lockup on primary colour and on neutral | Where it is used, which version on which ground, never retype/rotate/recolour |
| | `logomark` | Mark on 4 grounds incl. single colour white | Square/small uses, forbidden grounds, single colour only for one-colour processes |
| | `wordmark` | Wordmark on dark and light + construction table | Typeface, tracking, accent rule; plain name in text; domain never styled |
| | `logo-variations` | 7 versions + favicon sizes + app icon | When full colour vs single colour; minimum size per version |
| | `clear-space` | Master inlined with construction lines, x boxes, dashed boundary | What x is (a named part of the mark), 2x rule, minimum sizes screen/print |
| | `logo-misuse` | ~15 crossed tiles: stretch, rotate, recolour, remove/split parts, outline, effects, retype, busy photo, too small, crowded, low contrast, wordmark/domain misuse | "Wrong on purpose", list of don'ts |
| | `logo-placement` | A4, social square, story, slide, LinkedIn, X header with margins at true scale | Corner/centre rule, margins ≥ clear space, per-format positions |
| | **Colour & Type** | | |
| | `colour-system` | Stripes sized by share: name, role, HEX, RGB, CMYK≈ (computed) | Proportions, accent limits, contrast of key pairs, proof CMYK on stock |
| | `colour-combinations` | Share bar; 6 approved and 6 failing pairs with computed ratios | Balance rule; why the failing pairs fail (white on bright accent) |
| | `typography` | Big specimen, A–Z a–z 0–9, weights; mono specimen; name in use | Which weight for what, licence, name casing |
| | `type-hierarchy` | A4 sample + print table + digital table | Print vs screen hierarchies, smallest sizes |
| | `brand-pattern` | Half-drop of the complete mark + cropped mark | Complete mark only, one size and angle, never logo on pattern |
| | `watermark` | A4 with 5% mark, photo corner at 30%, tiled proof | Single colour only, sizes and opacities, AAA text over it, file names |
| | **Digital** (generated from brand.json; an existing design system is optional) | | |
| | `ui-type-scale` | Every text style at real size with CSS values | Body size, floors, rem scaling |
| | `ui-colour` | Light, Dark and Black themes, token swatches, computed ratios | One action colour, accent decorative, darker accent for text fills |
| | `space-layout-shape` | Spacing scale, control heights, layout table | 4 px scale, radius, targets, grid |
| | `components` | Built-in component sheet rendered live (or real screenshots of an existing site) | Button/input/status rules |
| | `iconography` | Line icon set, icons with words | One set, always with a word |
| | `social-templates` | Square, portrait, story with UI-safe zones | Formats, safe zones, one message |
| | `banners-email` | LinkedIn, X header, live-HTML email signature | Profile-photo zone, signature contents |
| | `presentation-website` | Title + content slide, website first screen | Slide master rules |
| | `accessibility` | Contrast table (computed), focus, status | AA/AAA targets, sizes, colour never alone |
| | **Imagery** `imagery` | 6 photos | Photo style; logo on photos |
| | **Applications** | | |
| | `print-collateral` | Business card front/back, A4 letterhead, DL envelope, compliment slip at true proportion with 3 mm bleed | Sizes in mm, logo sizes and positions, solid colours |
| | `stationery` | Flat-lay photo, backdrop extended to the panel | Which version on each item |
| | `apparel-tshirts` | 6 photos | Chest 7–9 cm, back 25–30 cm, sleeve 5–6 cm, print method |
| | `apparel-outerwear` | 6 photos incl. embroidery close-up | Embroidery sizes, below 25 mm use woven label, outline never changes |
| | `accessories` | 9 photos | Per-item sizes (mug, bottle, pin, stickers, umbrella) |
| | `packaging` | Box + tape, tissue, hang tag, neck label | Pattern of complete marks, label sizes |
| | **Environment** | | |
| | `signage` | Facade photo | Panel colours, clear space, ~25 mm logo per metre viewing distance |
| | `reception-entrance` | Stand-off wall mark, frosted glass, halo, doormat | Heights, stand-off depth, lighting |
| | `workspace-meeting` | Glass manifestation band, feature wall, acoustic felt, lift | Manifestation 1.0–1.5 m (centre ~1.2 m), accent limits |
| | `wayfinding-cafe` | Room, directional, floor signs, café menu, coasters | Typeset signs (render_assets.py), mounting heights |
| | `lounge-furniture` | Sofa, rug with pattern, cushions, engraved table | Tonal marks, never split across seams |
| | `restrooms` | Plates with pictograms, etched mirror, tiles, towels | Plate family, heights |
| | **Assets** `asset-index` | Table of every master and export file | Use files as supplied |

## Pipeline

```
scripts/render_assets.py brand.json      typeset signs/menu/restroom plates (real fonts + master mark) and watermark exports
scripts/gen_scenes.py    brand.json      OPTIONAL: Codex image generation of photo scenes with magenta placeholders (--dry-run to preview)
scripts/place_logo.py    brand.json      composite the real logo into every magenta region (uv + opencv)
scripts/stationery_panel.py brand.json   extend the flat-lay backdrop to the panel aspect (never crop)
scripts/capture_ui.py    brand.json      OPTIONAL: screenshots from an existing, locally running design-system site
scripts/build.py         brand.json      HTML per page, page PNGs, deck.pdf (via make_pdf.py), index.html, contact sheet
scripts/check_layout.py  brand.json      text clipping / overflow on every page (uv + playwright)
scripts/verify.py        brand.json      the gate (uv + opencv)
scripts/rebuild.sh       brand.json      all of the above except scene generation
```

Run Python tools that need packages with `uv run --with opencv-python-headless --with numpy ...` and
`uv run --with playwright --with pypdf ...`. Run every tool from a stable path (the skill folder)
rather than from throwaway copies.

## Compositing method (photo pages)

1. In `scenes.json`, write one prompt per scene. Name the surface that will carry the logo and make it
   **a flat, solid pure magenta (#FF00FF) shape, no text, no logo, no lettering anywhere**. Use the
   `{primary} {accent}` placeholders for brand colours. Never ask the model to draw the logo.
2. `gen_scenes.py` runs `codex exec --enable image_generation` (with stdin closed; otherwise it waits
   on "Reading additional input from stdin"). It only generates scenes that are missing. Run it with
   `--dry-run` first: it prints every final prompt and command, flags unreplaced placeholders and
   spends no quota.
3. In `placements.json`, give each scene a rule per magenta region: a logo key (`mark`,
   `mark_on_dark`, `primary`, `primary_on_dark`, `*_mono`, `*_mono_white`) or a typeset sign PNG,
   plus fill, padding, alignment and finish (`print`, `embroidery`, `woven`, `engraved`, `etched`,
   `frosted`, `dimensional`, `halo`, or `pattern` for complete-mark repeats on rugs, tape and glass
   bands).
4. `place_logo.py` finds each region and fits its quad. It repaints the surface with the surrounding
   light and texture, then perspective-warps the master PNG at uniform scale. Finishes only change
   light and colour inside or around the exact shape, never its outline. For each scene it prints
   the regions found, the magenta left and a logo overlap score (1 px tolerant, 1.0 = exact shape;
   anything under 0.93 is flagged).
5. Check every composite yourself: zero magenta, no AI lettering, no warped or cropped logo.
   Regenerate a scene if the model wrote text. If a photo is too narrow for the panel, extend the
   background instead of cropping.

## Verification gate (all must pass before delivery)

- `verify.py` prints `ALL CHECKS PASSED`. It checks that:
  - single-colour and on-dark versions are pure colour swaps (geometry identical);
  - the clear-space and pattern pages inline every master path verbatim;
  - the pattern is complete marks at one size, none cut by the panel edge;
  - logos on the rendered pages match the master PNG (shape IoU > 0.97, colour diff < 4);
  - the wordmark accent is the right colour;
  - with a design system configured, every colour and type value on the Digital pages equals the token files;
  - the watermark exports have the right size, opacity and single colour;
  - identity and colour pages contain only brand colours;
  - no magenta is left in any composite or on any rendered page;
  - no TODO or MISSING markers remain, every page is rendered, and deck.pdf exists.
- `check_layout.py` prints `LAYOUT OK`: no clipped text, body copy clear of the footer and counter,
  two-line titles, nothing past the page.
- Open the contact sheet and every photo page. Colour values are computed, not guessed.

## Common mistakes

| Mistake | Fix |
|---|---|
| Redrawing, retracing or re-proportioning the logo | Master SVG only, uniform scale; verify by pixel overlap against the master |
| Asking the image model for "a sign with the X logo" | Magenta placeholder, then composite the master |
| Embroidery or fabric texture that changes the outline | Texture is light/colour inside the exact alpha shape only |
| Cropping a flat-lay to fit the panel | Extend the background (`stationery_panel.py`) |
| Pattern built from fragments of the mark's strokes | Repeat the complete mark; a cropped-mark tile is the master with a viewBox crop, same colours and draw order |
| Full-colour or accent-coloured watermark | Single-colour mark: A4 centred 4–6%, photo corner 25–35% |
| Styling the plain name or the domain like the wordmark | The wordmark (e.g. a red dot) is for display only; text and metadata use the plain name; the domain is never styled |
| Digital pages drawn from imagination | Generate from brand.json tokens with computed contrast, render the built-in component sheet live; if a real design system exists, read its tokens and screenshot the running local site, never redraw it |
| White text on a bright accent at UI sizes | Use the computed darker `accent_text` for any fill that carries text |
| Printing one long HTML to PDF (Chrome shrinks pages) | Print each page separately at 1920×1080 and join (`make_pdf.py`) |
| Fonts falling back to system fonts in headless Chrome | Font files in the project, loaded with `@font-face`; check the render |
| Lorem ipsum or generic copy | copy.json per brand; TODO fails the gate |
| Different title positions per page | One template; only the panel changes |
| Saving to /tmp or deleting files during a build | Write into the project; overwrite in place or into a new folder; never `rm` mid-build |

## Build and deliver

```
<out>/
  deck.pdf              the book (one 1920×1080 page per page, text and logo art vector, photos as 1800 px JPEG)
  index.html            clickable contents + every page
  contact-sheet.png     all pages at a glance
  pages/NN-slug.png     page renders
  src/                  NN-slug.html, deck.css, pages.json, print.html, composites/
  assets/logo/          colour-swap derivatives + PNG renders of the masters
  assets/render/        typeset signs, menu, restroom plates
  assets/pattern-tile.svg
  watermark/            A4 SVG/PDF/PNG (300 dpi), corner PNGs, README.txt
  verify-manifest.json  logo positions checked by verify.py
```

Report the absolute path to `deck.pdf` and `index.html`, the page count, what verify printed, and any
pages that still use placeholders or missing photos.

## Requirements

- Python 3.9+ (the build itself uses only the standard library)
- [uv](https://docs.astral.sh/uv/) for `uv run --with opencv-python-headless --with numpy` (compositing, verify) and `--with playwright --with pypdf` (PDF, layout check)
- `rsvg-convert` (librsvg) for PNG renders of the master SVGs
- ImageMagick 7 (`magick`) for measuring, watermark PNGs and the contact sheet
- Google Chrome or Chromium (headless; set `$CHROME` if it is not found)
- fontTools (optional, to inspect or subset font files)
- Codex CLI, signed in (optional, only for generating photo scenes)
