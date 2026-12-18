# entromorphic.com

The website of EntroMorphic, an independent research lab. Static HTML, CSS and JavaScript, served by GitHub Pages from `main`.

## Layout

| Path | What it is |
|---|---|
| `index.html`, `Research.html`, `Projects.html`, `Companies.html`, `Writing.html`, `About.html`, `404.html` | Pages. Every page shares one shell: nav, `<main id="view">`, footer. |
| `em-styles.css` | The single stylesheet. Pages carry no `<style>` of their own. |
| `em-site.js` | Shared behaviour: buttons, mobile menu, reveals, filters, the Flynn live preview. |
| `em-router.js` | Client-side navigation: swaps `<main id="view">` so the orb persists between pages. |
| `em-consciousness.js` | The shared "mood" state that drives the orb and a few CSS variables. |
| `em-orb.js`, `src/` | The WebGL Blob Core. Falls back to a CSS glow without WebGL, or if three.js fails to load. |
| `vendor/three/` | three.js 0.160.0 (minified build + the post-processing files the orb imports), served from this site. MIT, see `vendor/three/LICENSE`. |
| `fonts/` | Share Tech and Share Tech Mono (latin, woff2), served from this site. SIL OFL 1.1, licences alongside. |
| `CNAME`, `.nojekyll`, `robots.txt`, `sitemap.xml`, `favicon.svg` | Hosting and discovery. |
| `text/` | The text edition: plain HTML, no scripts, images or stylesheet. **Generated** by `tools/build-text.py` from each page's `<main>`; don't edit by hand. |
| `tools/build-text.py` | Rebuilds `text/`. Run `python3 tools/build-text.py` (needs `pip install beautifulsoup4`) after any copy change. |

## Working on it

No build step. Serve the folder with any static server, e.g. `python3 -m http.server`, and open `http://localhost:8000`.

Rules the code relies on:
- Keep nav and footer identical on every page; the router only swaps `<main>`.
- **After any copy change, rerun `python3 tools/build-text.py`** so the text edition matches. Each graphical page links to its text edition three ways: `<link rel="alternate">`, a focus-revealed link after the skip link, and the footer; the router keeps those links pointed at the page on screen. Text pages carry a canonical link to their graphical page, so search engines index the graphical one.
- Put all CSS in `em-styles.css`.
- `.real-button` must stay above `.button` (z-index) or the buttons stop responding to hover and clicks.
- Every page sets `html.js` from a tiny inline script in `<head>`; reveal-on-scroll hides content only under that class, and the script removes it again if `em-site.js` never finishes, so content is never stranded invisible. The hero and nav intro are pure CSS.
- Every page carries a Content-Security-Policy `<meta>` that allows inline scripts only by hash. **If you change an inline script (the `js` flag, the importmap, or the 404 redirect), recompute its sha256 in that page's CSP**, or the browser will block it. The design-project copy omits the CSP line, because its preview injects scripts of its own.
- `404.html` also sends mis-cased or extensionless addresses of real pages (`/research`, `/ABOUT.html`) to the right page.
- The footer's end year is filled in by `em-site.js` (`data-year`); the static value is only the no-JS fallback.
- `404.html` carries `<base href="/">` because GitHub Pages serves it at whatever URL was missing; without it, deep URLs would break its CSS and links. (The design-project copy omits this line so it previews correctly there.)
