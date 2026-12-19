#!/usr/bin/env python3
"""Build the text edition of entromorphic.com (text/*.html) from the real pages.

The text edition is plain HTML: no scripts, no images, no stylesheet. It is
generated from each page's <main id="view">, so its copy never drifts from the
graphical site. Run it from the repository root after any copy change:

    python3 tools/build-text.py

Needs Python 3 and BeautifulSoup (pip install beautifulsoup4).
"""
import datetime
import html
import pathlib
import re
import sys

from bs4 import BeautifulSoup, NavigableString, Tag

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "text"
SITE = "https://entromorphic.com/"

# Graphical page -> text page, in nav order.
PAGES = [
    ("index.html", "index.html", "Home"),
    ("Research.html", "research.html", "Research"),
    ("Projects.html", "projects.html", "Projects"),
    ("Companies.html", "companies.html", "Companies"),
    ("Writing.html", "writing.html", "Writing"),
    ("About.html", "about.html", "About"),
]
TEXT_OF = {g.lower(): t for g, t, _ in PAGES}

# Visual-only parts of the graphical pages: decoration, the live embed, and
# controls that need JavaScript.
DROP = [".arw", ".flynn-reveal", ".dot", "[aria-hidden=true]", ".live-tag", ".visual-link",
        ".filters", "[data-filter-status]", ".legend", ".slot-empty", ".crumb", ".sr-only", ".crew-hint", ".person .ph"]

BLOCK = {"p", "h1", "h2", "h3", "h4", "ul", "ol", "li", "dl", "dt", "dd", "hr", "section",
         "article", "header", "div", "blockquote"}
INLINE_KEEP = {"em": "em", "i": "em", "strong": "strong", "b": "strong", "small": "small", "code": "code"}


LAST = [1]  # level of the most recent heading written, so cards never skip a level


def esc(s):
    return html.escape(s, quote=False)


def text_of(node):
    return re.sub(r"\s+", " ", node.get_text(" ")).strip()


def link(a):
    """Rewrite a link for the text edition."""
    href = a.get("href", "")
    if href.startswith(("mailto:", "http://", "https://", "#")):
        return href
    path, _, frag = href.partition("#")
    t = TEXT_OF.get(path.lower())
    if t is None:
        sys.exit(f"build-text: no text page for link {href!r}")
    return t + ("#" + frag if frag else "")


def inline(node):
    """Render inline content: text, links and emphasis; everything else is unwrapped."""
    if isinstance(node, NavigableString):
        return esc(str(node))
    if not isinstance(node, Tag):
        return ""
    inner = "".join(inline(c) for c in node.children)
    if node.name == "a":
        return f'<a href="{html.escape(link(node))}">{inner.strip()}</a>'
    if node.name in INLINE_KEEP:
        tag = INLINE_KEEP[node.name]
        return f"<{tag}>{inner}</{tag}>"
    if node.name == "br":
        return "<br />"
    return inner


def squash(s):
    return re.sub(r"\s+", " ", s).strip()


def para(s, tag="p"):
    s = squash(s)
    return f"<{tag}>{s}</{tag}>" if s else ""


def links_line(nodes):
    """A row of buttons/links becomes one paragraph of links separated by middots."""
    return para(" · ".join(inline(a).strip() for a in nodes))


def block(node, out):
    """Render a block-level node into out (a list of HTML lines)."""
    if isinstance(node, NavigableString):
        if node.strip():
            out.append(para(esc(str(node))))
        return
    if not isinstance(node, Tag):
        return
    cls = set(node.get("class", []))
    name = node.name
    nid = f' id="{node["id"]}"' if node.has_attr("id") and node["id"] != "view" else ""

    # ---- site patterns ----
    if "hero-subhead" in cls:
        out.append(para(f"<strong>{squash(inline(node))}</strong>"))
    elif "eyebrow" in cls:
        out.append(para(f"<em>{squash(inline(node))}</em>"))
    elif cls & {"n", "badge", "rl", "person-role", "person-org"}:
        out.append(para(f"<small>{squash(inline(node))}</small>"))
    elif cls & {"cta-row", "actions"}:
        out.append(links_line(node.find_all("a")))
    elif "proofbar" in cls:
        items = [f"<li><strong>{text_of(c.select_one('.k'))}</strong> {esc(text_of(c.select_one('.l')))}</li>"
                 for c in node.select(".cell")]
        out.append("<ul>\n" + "\n".join(items) + "\n</ul>")
    elif "lifecycle" in cls:
        items = [f"<li><strong>{esc(text_of(c.select_one('.ph')))}.</strong> {esc(text_of(c.select_one('.d')))}</li>"
                 for c in node.select(".lc")]
        out.append("<ul>\n" + "\n".join(items) + "\n</ul>")
    elif "proj" in cls:
        h = node.select_one(".name")
        field = h.select_one(".field")
        ftext = text_of(field) if field else ""
        if field:
            field.extract()
        lvl = min(LAST[0] + 1, 3)
        out.append(f"<article>\n<h{lvl}>{squash(inline(h))}</h{lvl}>")
        meta = []
        if ftext:
            meta.append(esc(ftext))
        tag = node.select_one(".tag")
        if tag:
            meta.append("Stage: " + esc(text_of(tag)))
        if meta:
            out.append(para("<small>" + " · ".join(meta) + "</small>"))
        for b in node.select(".brief"):
            out.append(para(inline(b)))
        foot = node.select_one(".foot")
        if foot:
            bits = [squash(inline(c)) for c in foot.children if isinstance(c, Tag)]
            out.append(para(" · ".join(b for b in bits if b)))
        out.append("</article>")
    elif "wrow" in cls:
        ti = node.select_one(".ti")
        k = ti.select_one(".k")
        ktext = squash(inline(k)) if k else ""
        if k:
            k.extract()
        title = squash(inline(ti))
        if node.name == "a":  # a published entry: the title links to it
            title = f'<a href="{html.escape(link(node))}">{title}</a>'
        line = f"<strong>{title}</strong>"
        if ktext:
            line += f" — {ktext}"
        line += f" <small>({esc(text_of(node.select_one('.kind')))} · {esc(text_of(node.select_one('.date')))})</small>"
        out.append(f"<li>{line}</li>")
    elif "writing-list" in cls:
        inner = []
        for c in node.children:
            block(c, inner)
        out.append("<ul>\n" + "\n".join(x for x in inner if x) + "\n</ul>")
    elif "stats" in cls:
        kids = [c for c in node.children if isinstance(c, Tag)]
        items = [f"<li>{esc(text_of(kids[i]))}: <strong>{esc(text_of(kids[i + 1]))}</strong></li>"
                 for i in range(0, len(kids) - 1, 2)]
        out.append("<ul>\n" + "\n".join(items) + "\n</ul>")
    elif "mark" in cls:
        big = node.select_one(".big")
        rest = text_of(node).replace(text_of(big), "", 1).strip() if big else ""
        out.append(para(f"<strong>{esc(text_of(big))}</strong> {esc(rest)}" if big else inline(node)))
    elif cls & {"gate", "why"}:
        b = node.find("b")
        label = text_of(b) if b else ""
        if b:
            b.extract()
        out.append(para(f"<strong>{esc(label)}:</strong> {squash(inline(node))}" if label else inline(node)))
    elif "pending" in cls:
        out.append(para(f"<em>{squash(inline(node))}</em>"))
    elif "person" in cls:
        for c in node.children:
            block(c, out)
    elif "deflist" in cls or name == "dl":
        rows = []
        for dt in node.find_all("dt"):
            dd = dt.find_next_sibling("dd")
            rows.append(f"<dt>{squash(inline(dt))}</dt>\n<dd>{squash(inline(dd))}</dd>")
        out.append("<dl>\n" + "\n".join(rows) + "\n</dl>")
    # ---- plain HTML ----
    elif name in {"h1", "h2", "h3", "h4"}:
        LAST[0] = int(name[1])
        out.append(f"<{name}{nid}>{squash(inline(node))}</{name}>")
    elif name == "p":
        out.append(para(inline(node)))
    elif name == "hr":
        out.append("<hr />")
    elif name in {"ol", "ul"}:
        inner = []
        for li in node.find_all("li", recursive=False):
            if not any(isinstance(c, Tag) and c.name in BLOCK for c in li.children):
                inner.append(f"<li>{squash(inline(li))}</li>")  # a short item stays one line
                continue
            parts = []
            for c in li.children:
                block(c, parts)
            inner.append("<li>\n" + "\n".join(p for p in parts if p) + "\n</li>")
        out.append(f"<{name}>\n" + "\n".join(inner) + f"\n</{name}>")
    elif name == "a":
        out.append(para(inline(node)))
    elif name in {"section", "header", "article"} or name in BLOCK:
        wrap = name in {"section", "article"} or nid
        if wrap:
            out.append(f"<section{nid}>" if name != "article" else f"<article{nid}>")
        run = []  # consecutive inline children are gathered into one paragraph
        for c in node.children:
            if isinstance(c, Tag) and (c.name in BLOCK or c.name == "a" or set(c.get("class", [])) & {"tag", "pending"}):
                if run:
                    out.append(para("".join(inline(r) for r in run)))
                    run = []
                block(c, out)
            else:
                run.append(c)
        if run:
            out.append(para("".join(inline(r) for r in run)))
        if wrap:
            out.append("</section>" if name != "article" else "</article>")
    else:
        out.append(para(inline(node)))


def nav(current):
    bits = []
    for g, t, label in PAGES:
        bits.append(f'<strong aria-current="page">{label}</strong>' if t == current else f'<a href="{t}">{label}</a>')
    return " · ".join(bits)


def build(graphical, textname):
    soup = BeautifulSoup((ROOT / graphical).read_text(encoding="utf-8"), "html.parser")
    main = soup.find("main", id="view")
    for sel in DROP:
        for n in main.select(sel):
            n.decompose()
    for n in main.select(".spinout .visual"):  # keep the facts, drop the embed frame
        n.name = "div"

    body = []
    LAST[0] = 1
    for c in main.children:
        block(c, body)
    body = [b for b in body if b]

    title = text_of(soup.title)
    desc = soup.find("meta", attrs={"name": "description"})["content"]
    canonical = SITE if graphical == "index.html" else SITE + graphical
    shown = "entromorphic.com/" + ("" if graphical == "index.html" else graphical)
    year = datetime.date.today().year
    footer_line = text_of(soup.select_one("footer.site .about"))
    n = nav(textname)

    page = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>{esc(title)} (text edition)</title>
<meta name="description" content="{html.escape(desc)}" />
<link rel="canonical" href="{canonical}" />
<link rel="icon" href="../favicon.svg" type="image/svg+xml" />
</head>
<body>
<!-- Generated by tools/build-text.py from {graphical}. Edit the graphical page, then rebuild. -->
<header>
<p><a href="#main">Skip to content</a></p>
<p>ENTROMORPHIC — Independent research lab — <em>text edition</em></p>
<nav aria-label="Text edition">{n}</nav>
<p>Graphical version of this page (needs JavaScript): <a href="../{graphical}">{shown}</a></p>
</header>
<hr />
<main id="main">
{chr(10).join(body)}
</main>
<hr />
<footer>
<p>This is the text edition of entromorphic.com. No scripts, no images, no stylesheet dependency.</p>
<p>{esc(footer_line)}</p>
<p>Contact: <a href="mailto:atari@entromorphic.com">atari@entromorphic.com</a></p>
<nav aria-label="Text edition, repeated">{n}</nav>
<p>© 2025–{year} EntroMorphic</p>
</footer>
</body>
</html>
"""
    (OUT / textname).write_text(page, encoding="utf-8")
    return textname


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    for g, t, _ in PAGES:
        print("built text/" + build(g, t))
