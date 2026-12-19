/* EntroMorphic — client-side view router (loaded on every page).
   Same-site .html links fetch the target page, take its <main id="view">, and
   slide it in over the persistent background + Blob Core instead of a full
   page load. Every page is built from the same shell and shares one
   stylesheet, so swapping <main> (plus the page's own <head> metadata) is the
   whole difference between pages.
   Each history entry remembers its scroll position, so Back and Forward land
   where the reader left off.
   Progressive enhancement: any failure falls back to normal navigation. */
(function () {
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const wait = (ms) => new Promise((r) => setTimeout(r, reduce ? 0 : ms));
  let busy = false, pending = null;

  // "Research.html", "/Research" and "/research.html" are one page; compare them as one.
  const pageOf = (pathname) => {
    const f = decodeURIComponent(pathname.split("/").pop() || "").toLowerCase();
    if (f === "") return "index.html";
    return /\.[a-z0-9]+$/.test(f) ? f : f + ".html";
  };
  let shown = pageOf(location.pathname); // page now in #view

  // ---- scroll memory: the browser's own restore can't see swapped content ----
  if ("scrollRestoration" in history) history.scrollRestoration = "manual";
  function remember() {
    try { history.replaceState(Object.assign({}, history.state, { y: Math.round(scrollY) }), ""); } catch (e) {}
  }
  let saveT = 0;
  addEventListener("scroll", () => { clearTimeout(saveT); saveT = setTimeout(remember, 150); }, { passive: true });
  addEventListener("pagehide", remember);

  function scrollToHash(hash) {
    const el = hash && document.getElementById(hash);
    // Instant, not smooth: the content was just swapped in, so it should simply be in place.
    if (!el) { window.scrollTo({ top: 0, behavior: "instant" }); return; }
    // The incoming view is still sliding up; measure where the target will rest, not where it is
    // mid-slide, and keep the scroll-padding that clears the sticky nav.
    // Measure against <main>'s layout position (offsetTop ignores transforms), so the result is
    // the same whether or not the slide animation has started.
    const view = document.getElementById("view");
    let top = el.getBoundingClientRect().top + scrollY;
    if (view && view.contains(el)) {
      let base = 0;
      for (let n = view; n; n = n.offsetParent) base += n.offsetTop;
      top = el.getBoundingClientRect().top - view.getBoundingClientRect().top + base;
    }
    const pad = parseFloat(getComputedStyle(document.documentElement).scrollPaddingTop) || 0;
    window.scrollTo({ top: top - pad, behavior: "instant" });
  }

  // Carry the new page's head metadata over, so share sheets and bookmarks see the right page.
  const HEAD = ['meta[name="description"]', 'link[rel="canonical"]', 'meta[property="og:title"]',
    'meta[property="og:description"]', 'meta[property="og:url"]', 'meta[name="robots"]',
    'link[rel="alternate"][type="text/html"]'];
  function syncHead(doc) {
    HEAD.forEach((sel) => {
      const mine = document.head.querySelector(sel), theirs = doc.head && doc.head.querySelector(sel);
      if (theirs && mine) mine.replaceWith(document.importNode(theirs, false));
      else if (theirs) document.head.appendChild(document.importNode(theirs, false));
      else if (mine) mine.remove();
    });
    // The text-edition links sit outside <main>; point them at the new page's text edition.
    const alt = document.head.querySelector('link[rel="alternate"][type="text/html"]');
    if (alt) document.querySelectorAll("[data-text-edition]").forEach((a) => a.setAttribute("href", alt.getAttribute("href")));
  }

  // restoreY: a remembered scroll position (Back/Forward), or null to go to the hash / top.
  async function navigate(url, push, restoreY) {
    const view = document.getElementById("view");
    if (!view) { location.href = url; return; }
    // A click during a transition is queued (latest wins), never turned into a hard reload.
    if (busy) { pending = [url, push, restoreY]; return; }
    const hi = url.indexOf("#");
    const path = hi >= 0 ? url.slice(0, hi) : url;
    const hash = hi >= 0 ? url.slice(hi + 1) : "";
    busy = true;
    try {
      const res = await fetch(path, { cache: "no-cache" });
      if (!res.ok) throw new Error("status " + res.status);
      const doc = new DOMParser().parseFromString(await res.text(), "text/html");
      const nv = doc.getElementById("view");
      if (!nv) throw new Error("no view");
      if (push) { clearTimeout(saveT); remember(); }
      view.classList.add("vout");
      await wait(300);
      view.innerHTML = nv.innerHTML;
      view.setAttribute("data-view", nv.getAttribute("data-view") || "");
      if (doc.title) document.title = doc.title;
      syncHead(doc);
      shown = pageOf(new URL(path, document.baseURI).pathname);
      if (push) history.pushState({ url: path + (hash ? "#" + hash : "") }, "", path + (hash ? "#" + hash : ""));
      view.classList.remove("vout");
      view.classList.add("vin");
      if (window.EMEnhance) window.EMEnhance(view);
      if (window.EMOnView) window.EMOnView(view);
      if (window.EMRefadeOrb) window.EMRefadeOrb();
      if (restoreY != null) window.scrollTo({ top: restoreY, behavior: "instant" });
      else scrollToHash(hash);
      // Move focus to the new content so keyboard and screen-reader users land on it.
      view.focus({ preventScroll: true });
      await wait(440);
      view.classList.remove("vin");
    } catch (e) {
      location.href = url;
    } finally {
      busy = false;
      if (pending) { const [u, p, y] = pending; pending = null; navigate(u, p, y); }
    }
  }

  document.addEventListener("click", (e) => {
    if (e.defaultPrevented || e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    const a = e.target.closest && e.target.closest("a");
    if (!a) return;
    const href = a.getAttribute("href");
    if (!href || href.charAt(0) === "#") return;
    if (a.target === "_blank" || a.hasAttribute("download")) return;
    if (a.hasAttribute("data-text-edition")) return; // a different site shell: load it normally
    if (/^[a-z][a-z0-9+.-]*:/i.test(href)) return; // any scheme: http, mailto, tel…
    if (!/\.html$/i.test(href.split("#")[0])) return;
    e.preventDefault();
    const target = new URL(href, document.baseURI);
    // A #section of the page already showing: scroll to it, as a plain in-page link would.
    if (target.hash && pageOf(target.pathname) === shown && !busy) {
      clearTimeout(saveT); remember();
      history.pushState({ url: href }, "", target.hash);
      scrollToHash(decodeURIComponent(target.hash.slice(1)));
      dispatchEvent(new Event("em:hash")); // let page features react, as a native hashchange would
      return;
    }
    navigate(href, true, null);
  });

  // Seed this entry, keeping a scroll position saved before a reload or a return from another site.
  const st = history.state;
  const savedY = st && typeof st.y === "number" ? st.y : null;
  history.replaceState({ url: (location.pathname.split("/").pop() || "index.html") + location.hash, y: savedY }, "");
  const navEntry = performance.getEntriesByType && performance.getEntriesByType("navigation")[0];
  if (savedY != null && navEntry && navEntry.type !== "navigate") {
    // Wait for fonts and layout to settle, as the browser's own restore would.
    addEventListener("load", () => window.scrollTo({ top: savedY, behavior: "instant" }), { once: true });
  }

  window.addEventListener("popstate", (e) => {
    const file = pageOf(location.pathname);
    const hash = location.hash.slice(1);
    const y = e.state && typeof e.state.y === "number" ? e.state.y : null;
    // Same page (an in-page #anchor entry): just scroll, don't refetch.
    if (file === shown) {
      if (y != null) window.scrollTo({ top: y, behavior: "instant" }); else scrollToHash(hash);
      return;
    }
    navigate((e.state && e.state.url) || (location.pathname.split("/").pop() || "index.html") + location.hash, false, y);
  });
})();
