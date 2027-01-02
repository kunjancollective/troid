#!/usr/bin/env python3
"""Render troid's static pages from web/templates and web/i18n, one copy per published language.

English renders to web/public/{page}.html, exactly as before the pages became templates. Every other
language renders to web/public/{lang}/{page}.html, and only when its file says _status 'live'
(i18n_import.py sets that from the reviewer's sheet). A language that is not live is not published,
not linked, not in hreflang and not in the switcher; its directory is removed if one exists.

  python site_build.py                      # the live languages, into web/public (gen_compare.py calls this)
  python site_build.py --audit-line         # only the calculator audit's line and the sitemap (audit.yml calls this)
  python site_build.py --preview OUT        # every language with a file, drafts included, into OUT
  python site_build.py --preview OUT --langs ar,zh

A template asks for strings by key; a key missing from en.json stops the build.
"""
from __future__ import annotations
import argparse
import hashlib
import html
import json
import re
import shutil
import sys
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import i18n  # noqa: E402
import site_text  # noqa: E402
import sources  # noqa: E402
import geo  # noqa: E402
from jinja2 import Environment, FileSystemLoader, StrictUndefined  # noqa: E402

ROOT = HERE.parent
PUB = ROOT / "web" / "public"
TEMPLATES = ROOT / "web" / "templates"
SITE = json.loads((ROOT / "web" / "i18n" / "site.json").read_text())
STATIC = ["index", "faq", "dashboard", "chat", "terms", "sources", "404"]   # rendered here; compare, ledger, tearsheet by their generators
NOT_FOUND = "404"   # web/public/404.html, which Vercel serves for any address with no page: English only, not in the sitemap
# Pages rendered for a function to serve, never into web/public: troid Pro's waitlist (launch handoff 6.4 step 1), which
# web/api/pro/page.js serves at /pro only while TROID_WAITLIST is on. site.json pro_waitlist adds it to the sitemap and
# llms.txt and the FAQ's "Will troid charge?" (6.3, gate 0: publish it once Vercel's plan allows a commercial page).
PRIVATE = {"pro": ROOT / "web" / "pro" / "waitlist.html"}


def published(page):
    return page != "pro" or bool(SITE.get("pro_waitlist"))
FIRMS_JSON = json.loads((ROOT / "firms.json").read_text())
# troid's page of each compared firm's rules (launch handoff 2026-09-26, 5.2 A): /firms/<slug>, rendered by gen_compare
# from firms.json, its words the generic firm.* strings with the firm's name (page_T), so no firm is named in en.json
FIRM_PAGES = {"firms/" + k.replace("_", "-"): k
              for k in sorted(k for k, f in FIRMS_JSON.items() if isinstance(f, dict) and "compare_product" in f)}
PAGES = ["index", "compare", "ledger", "dashboard", "tearsheet", "chat", "faq", "terms", "sources", *FIRM_PAGES]
BASE_URL = "https://troid.ai"

ENV = Environment(loader=FileSystemLoader(str(TEMPLATES)), autoescape=False, keep_trailing_newline=True,
                  undefined=StrictUndefined)


def targets(preview=False, only=None):
    """The languages to render: live ones, or in a preview every language that has a file."""
    codes = [l["code"] for l in i18n.LANGS if l["code"] == "en" or
             (i18n.load(l["code"])[0].get("_status") in (("live", "draft") if preview else ("live",)))]
    return [c for c in codes if not only or c in only]


def out_path(code, page, out=None):
    base = Path(out) if out else PUB
    name = "index.html" if page == "index" else f"{page}.html"
    return base / name if code == "en" else base / code / name


def page_url(code, page):
    """The public path of a page in a language: /compare, /zh/compare, /, /zh."""
    if page == "index":
        return "/" if code == "en" else f"/{code}"
    return f"/{page}" if code == "en" else f"/{code}/{page}"


class _PageKeys:
    """en.json as one page sees it: its own keys ({page}.meta.title, {page}.og.*, …) read the keys it maps them to."""
    def __init__(self, en, prefix, to):
        self.en, self.p, self.to = en, prefix, to

    def _k(self, key):
        return self.to + key[len(self.p):] if isinstance(key, str) and key.startswith(self.p) else key

    def __contains__(self, key):
        return self._k(key) in self.en

    def __getitem__(self, key):
        return self.en[self._k(key)]

    def get(self, key, default=None):
        return self.en.get(self._k(key), default)

    def __iter__(self):
        return iter(self.en)

    def __len__(self):
        return len(self.en)

    def keys(self):
        return self.en.keys()

    def items(self):
        return self.en.items()


class PageT:
    """T as one page reads it: the page's own keys ({page}.*) read the keys they map to, filled with the page's arguments
    from firms.json, so no firm is named in en.json. A firm's page (FIRM_PAGES) reads the generic firm.* strings with
    {firm}; troid's compare fills {firms} ("A vs B vs C") and {firm_list} ("A, B and C") in its own. Everything else is
    T's, so the head, the share tags, the structured data and llms.txt work as on any page."""
    def __init__(self, T, page, to, kw):
        self._T, self._p, self._kw = T, page + ".", kw
        self._to = to
        self.en = _PageKeys(T.en, self._p, to)
        self.firm = kw.get("firm")

    def _k(self, key, kw):
        if key.startswith(self._p):
            return self._to + key[len(self._p):], {**self._kw, **kw}
        return key, kw

    def __call__(self, key, **kw):
        k, kw = self._k(key, kw)
        return self._T(k, **kw)

    def attr(self, key, **kw):
        k, kw = self._k(key, kw)
        return self._T.attr(k, **kw)

    def __getattr__(self, name):
        return getattr(self._T, name)


def compared_names():
    """The compared firms' names, in troid's compare's order (alphabetical by key)."""
    return [FIRMS_JSON[k]["name"] for k in FIRM_PAGES.values()]


def page_T(T, page):
    """T as page reads it (PageT): a firm's page, and troid's compare, whose title and description name the firms."""
    if isinstance(T, PageT):
        return T
    if page in FIRM_PAGES:
        return PageT(T, page, "firm.", {"firm": FIRMS_JSON[FIRM_PAGES[page]]["name"]})
    if page == "compare":
        names = compared_names()
        pair, last = T("index.js.list_comma"), T("compare.js.list_and")
        acc = names[0]
        for nm in names[1:-1]:
            acc = pair.replace("{a}", acc).replace("{b}", nm)
        firm_list = last.replace("{a}", acc).replace("{b}", names[-1]) if len(names) > 1 else acc
        return PageT(T, page, "compare.", {"firms": " vs ".join(names), "firm_list": firm_list})
    return T


def features_on(T):
    """The i18n reading aids (local time beside UTC, Intl formatting, the country selector) show on
    translated pages, and on English once site.json turns them on (launch day)."""
    return T.code != "en" or bool(SITE.get("english_features"))


RUNTIME_KEYS = {"country_label": "common.country.label", "country_unset": "common.country.unset",
                "country_note": "common.country.note", "avail_excluded": "common.avail.excluded",
                "avail_platform": "common.avail.platform", "avail_not_recorded": "common.avail.not_recorded",
                "avail_not_excluded": "common.avail.not_excluded", "time_local": "common.time.local",
                "share": "common.share", "share_copied": "common.share.copied", "share_line": "share.line"}


def availability(T):
    """Each firm's recorded country exclusions (firms.json 'availability'), for the country selector, with the
    firm's own note where troid recorded one (Bitfunded: its Terms list no countries; 4(b) puts local law on the
    trader), translated by content like other firm text."""
    F = json.loads((ROOT / "firms.json").read_text())
    out = {}
    for k, f in F.items():
        if k.startswith("_") or not isinstance(f, dict) or not f.get("availability"):
            continue
        a = f["availability"]
        out[k] = {"recorded": bool(a.get("recorded")), "excluded": a.get("excluded") or [],
                  "platform": a.get("platform") or {}}
        if a.get("note"):
            out[k]["note"] = T.data(a["note"])
    return out


def runtime(T):
    """window.TROID for web/public/i18n.js: the locale, the strings it shows, the availability record. Loaded in
    the head, before the page's own scripts, so they can format with TROID.usd / TROID.num."""
    cfg = {"code": T.code, "loc": T.lang["intl"], "t": {n: T(k) for n, k in RUNTIME_KEYS.items()},
           "avail": availability(T)}
    return ('<script>window.TROID=' + json.dumps(cfg, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
            + ';</script>\n<script src="/i18n.js"></script>')


# troid's own accounts: the footer's links to the repo, X and Reddit (site_text.LINKS), which the structured data names
# as troid's (sameAs) and the X card credits (twitter:site)
SAME_AS = [u for u, _ in site_text.LINKS if u.startswith("https://")]
X_HANDLE = "@" + next(u for u in SAME_AS if u.startswith("https://x.com/")).rstrip("/").rsplit("/", 1)[-1]


def description_key(T, page):
    """The key of a page's meta description (launch handoff 2026-09-26, 5.1 item 1): {page}.meta.description where
    en.json has one, else the line the page previews with when shared ({page}.og.description), else the site's. The
    search audit's strings go in as {page}.meta.description."""
    return next(k for k in (f"{page}.meta.description", f"{page}.og.description", "og.description") if k in T.en)


def bing_value():
    """Bing Webmaster's site verification value (site.json bing_site_verification): the public code Bing shows the
    site's owner, the same for its meta tag and for BingSiteAuth.xml. Empty until the owner records it; anything but
    letters and digits is refused, so no other token can ride in on it."""
    v = str(SITE.get("bing_site_verification") or "").strip()
    if v and not re.fullmatch(r"[0-9A-Za-z]{16,64}", v):
        raise SystemExit(f"site.json bing_site_verification {v!r} isn't a Bing verification code (16 to 64 letters and digits)")
    return v


BING = bing_value()
BING_FILE = "BingSiteAuth.xml"


def head_extra(T, page, live):
    """The page's meta description (description_key), its canonical URL on troid.ai (and og:url), its type and site
    name, the X card (summary with the large
    image, troid's X account: every page, the tearsheet included; launch handoff 2026-09-26, 5.1 item 3; its image the
    page's og:image, named for the card too), Bing's verification tag on the home page once site.json records its value
    (bing_value), then hreflang
    alternates, the language's og tags and font. The alternates, og locale, font and i18n.css appear on English only
    once a second language is live."""
    lang = T.lang
    url = BASE_URL + page_url(T.code, page)
    if page == NOT_FOUND:                   # the page for an address with no page: not indexed, no URL of its own
        parts = ['<meta name="robots" content="noindex">']
    else:
        parts = [f'<meta name="description" content="{T.attr(description_key(T, page))}">',
                 f'<link rel="canonical" href="{url}">', f'<meta property="og:url" content="{url}">']
    parts += ['<meta property="og:type" content="website">', '<meta property="og:site_name" content="troid">',
              '<meta name="twitter:card" content="summary_large_image">', f'<meta name="twitter:site" content="{X_HANDLE}">',
              f'<meta name="twitter:image" content="{og(T, page)["image"]}">']
    if page == "index" and T.code == "en" and BING:
        parts.append(f'<meta name="msvalidate.01" content="{BING}">')   # Bing Webmaster's check reads the home page
    if len(live) > 1 and page != NOT_FOUND:
        for c in live:
            parts.append(f'<link rel="alternate" hreflang="{c}" href="{BASE_URL}{page_url(c, page)}">')
        parts.append(f'<link rel="alternate" hreflang="x-default" href="{BASE_URL}{page_url("en", page)}">')
    parts.append(f'<meta property="og:locale" content="{lang["og_locale"]}">')
    for c in live:
        if c != T.code:
            parts.append(f'<meta property="og:locale:alternate" content="{i18n.BY_CODE[c]["og_locale"]}">')
    if lang.get("font"):
        fam = lang["font"].replace(" ", "+")
        parts.append(f'<link href="https://fonts.googleapis.com/css2?family={fam}:wght@400;500;600;700&display=swap" rel="stylesheet">')
        parts.append('<style>:root{--sans:"Inter","' + lang["font"] + '",ui-sans-serif,-apple-system,"Segoe UI",Roboto,sans-serif}</style>')
    if T.code != "en" or len(live) > 1 or features_on(T):
        parts.append('<link rel="stylesheet" href="/i18n.css">')   # switcher, governing line, RTL details
    if features_on(T):
        parts.append(runtime(T))
    parts.append('<script defer src="/visits.js"></script>')      # the visit count, no cookies (the owner, 2026-12-24)
    parts.append(MENU)
    return "".join(p + "\n" for p in parts)


def og(T, page=None):
    """og:image / og:title / og:description for this language and page. A page with its own {page}.og.title in en.json
    previews as itself when shared; the desk, and any page without, uses the site's og.title and og.description."""
    has = (PUB / "og" / f"{T.code}.png").exists()     # gen_og.py renders it (English too; a language when it goes live)
    img = f"{BASE_URL}/og/{T.code}.png" if has else f"{BASE_URL}/og-image.png"
    key = f"{page}.og" if page and f"{page}.og.title" in T.en else "og"
    return {"image": img, "title": T.attr(key + ".title"), "description": T.attr(key + ".description")}


def _plain(s):
    """A string as text: tags dropped, entities read, spaces collapsed."""
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", s or ""))).strip()


class _FAQ(HTMLParser):
    """The FAQ page's questions (each div.q's heading) and answers (the paragraphs under it, its source line
    included), as the page shows them."""
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.pairs, self.depth, self.part, self.buf = [], 0, None, []

    def handle_starttag(self, t, a):
        if t == "div":
            if self.depth:
                self.depth += 1
            elif "q" in (dict(a).get("class") or "").split():
                self.depth = 1
                self.pairs.append({"q": "", "a": []})
        elif self.depth and t in ("h2", "h3"):
            self.part, self.buf = "q", []
        elif self.depth and t == "p":
            self.part, self.buf = "a", []

    def handle_endtag(self, t):
        if not self.depth:
            return
        if t == "div":
            self.depth -= 1
        elif t in ("h2", "h3") and self.part == "q":
            self.pairs[-1]["q"] = _plain("".join(self.buf)); self.part = None
        elif t == "p" and self.part == "a":
            self.pairs[-1]["a"].append(_plain("".join(self.buf))); self.part = None

    def handle_data(self, d):
        if self.part:
            self.buf.append(d)


def faq_pairs(text):
    p = _FAQ()
    p.feed(text)
    return [(x["q"], "\n\n".join(a for a in x["a"] if a)) for x in p.pairs if x["q"]]


def jsonld(T, page, text=""):
    """The page's structured data, one @graph (launch handoff 2026-09-26, 5.1 item 2). On every page troid as an
    Organization, its sameAs the repo, X and Reddit accounts the footer links, and the WebSite; then the page's own
    entity: the desk a WebApplication, free; the FAQ a FAQPage, each question with its answer as the page shows it;
    the ledger a Dataset, described as simulated; the research page an Article; the sources a CollectionPage listing
    each source; the compare a CollectionPage listing each compared firm's page, unordered (nothing ranked). Every
    string is the page's own, in its language; a figure appears only as the page states it."""
    org_id, site_id = BASE_URL + "/#organization", BASE_URL + "/#website"
    url = BASE_URL + page_url(T.code, page)
    graph = [{"@type": "Organization", "@id": org_id, "name": "troid", "url": BASE_URL + "/",
              "logo": BASE_URL + "/apple-touch-icon.png", "email": site_text.EMAIL, "sameAs": SAME_AS},
             {"@type": "WebSite", "@id": site_id, "name": "troid", "url": BASE_URL + "/", "inLanguage": T.code,
              "publisher": {"@id": org_id}}]
    key = f"{page}.og" if f"{page}.og.title" in T.en else "og"
    title, desc = _plain(T(key + ".title")), _plain(T(key + ".description"))
    if page == "index":
        graph.append({"@type": "WebApplication", "@id": url + "#desk", "name": T("product.desk"), "url": url,
                      "description": _plain(T("index.meta.description")), "applicationCategory": "FinanceApplication",
                      "operatingSystem": "Any", "browserRequirements": "Requires JavaScript", "isAccessibleForFree": True,
                      "offers": {"@type": "Offer", "price": "0", "priceCurrency": "USD"},
                      "publisher": {"@id": org_id}, "inLanguage": T.code})
    elif page == "faq":
        graph.append({"@type": "FAQPage", "@id": url + "#faq", "url": url, "name": title, "inLanguage": T.code,
                      "isPartOf": {"@id": site_id},
                      "mainEntity": [{"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}}
                                     for q, a in faq_pairs(text)]})
    elif page == "ledger":
        repo = next(u for u in SAME_AS if u.startswith("https://github.com/"))
        raw = repo.replace("https://github.com/", "https://raw.githubusercontent.com/") + "/main/backtest/journal.csv"
        graph.append({"@type": "Dataset", "@id": url + "#dataset", "name": title, "url": url,
                      "description": _plain(T("ledger.ld.description")), "creator": {"@id": org_id},
                      "publisher": {"@id": org_id}, "isAccessibleForFree": True, "license": repo + "/blob/main/LICENSE",
                      "inLanguage": T.code,
                      "distribution": [{"@type": "DataDownload", "encodingFormat": "text/csv", "contentUrl": raw}]})
    elif page == "dashboard":
        graph.append({"@type": "Article", "@id": url + "#article", "headline": title, "description": desc, "url": url,
                      "mainEntityOfPage": url, "image": og(T, page)["image"], "author": {"@id": org_id},
                      "publisher": {"@id": org_id}, "inLanguage": T.code})
    elif page in FIRM_PAGES:
        graph.append({"@type": "WebPage", "@id": url + "#page", "url": url, "name": title, "description": desc,
                      "about": {"@type": "Organization", "name": FIRMS_JSON[FIRM_PAGES[page]]["name"]},
                      "isPartOf": {"@id": site_id}, "publisher": {"@id": org_id}, "inLanguage": T.code})
    elif page == "sources":
        items = [{"@type": "ListItem", "position": i + 1,
                  "item": {k: v for k, v in (("@type", "CreativeWork"), ("name", x.get("title")), ("url", x.get("url")),
                                             ("publisher", {"@type": "Organization", "name": x["publisher"]} if x.get("publisher") else None),
                                             ("author", {"@type": "Person", "name": x["author"]} if x.get("author") else None),
                                             ("datePublished", x.get("published"))) if v}}
                 for i, x in enumerate(sources.SOURCES.values())]
        graph.append({"@type": "CollectionPage", "@id": url + "#sources", "url": url, "name": title, "description": desc,
                      "isPartOf": {"@id": site_id}, "inLanguage": T.code,
                      "mainEntity": {"@type": "ItemList", "numberOfItems": len(items), "itemListElement": items}})
    elif page == "compare":
        # the firms the compare sets side by side, each by its own page; unordered and unnumbered, since the columns'
        # order is no rank (the compare scores nothing and ranks nothing). Each name as its page reads it, from T itself:
        # the compare's PageT would read the firm page's keys as the compare's
        base = T._T if isinstance(T, PageT) else T
        items = [{"@type": "WebPage", "url": BASE_URL + page_url(T.code, fp), "name": page_name(base, fp),
                  "about": {"@type": "Organization", "name": FIRMS_JSON[FIRM_PAGES[fp]]["name"]}} for fp in FIRM_PAGES]
        graph.append({"@type": "CollectionPage", "@id": url + "#compare", "url": url, "name": title, "description": desc,
                      "isPartOf": {"@id": site_id}, "publisher": {"@id": org_id}, "inLanguage": T.code,
                      "mainEntity": {"@type": "ItemList", "itemListOrder": "https://schema.org/ItemListUnordered",
                                     "numberOfItems": len(items), "itemListElement": items}})
    body = json.dumps({"@context": "https://schema.org", "@graph": graph}, ensure_ascii=False, separators=(",", ":"))
    return '<script type="application/ld+json">' + body.replace("</", "<\\/") + "</script>"


def finish(T, page, text):
    """A page as published: its structured data (jsonld()) just before </head>, and geo.head() where it carries an
    affiliate link. Every page comes through here: the templates (render()) and the generators (compare, ledger, the
    tearsheet)."""
    i = text.find("</head>")
    if i < 0:
        return text
    # a page with an affiliate link waits for the visitor's country before showing it (geo.py, geo.js; plan 5.3)
    gh = geo.head() if 'data-geo="' in text[i:] else ""
    return text[:i] + gh + jsonld(T, page, text) + "\n" + text[i:]


def switcher(T, page, live):
    """Each published language, named in its own script. Nothing while only English is published, and nothing on the
    page for an address with no page (it is published in English only)."""
    if len(live) < 2 or page == NOT_FOUND:
        return ""
    items = []
    for c in live:
        name = html.escape(i18n.BY_CODE[c]["name"])
        if c == T.code:
            items.append(f'<span class="lang-cur" lang="{c}" aria-current="true">{name}</span>')
        else:
            items.append(f'<a href="{page_url(c, page)}" hreflang="{c}" lang="{c}">{name}</a>')
    share = f' <button type="button" class="share" data-share>{T("common.share")}</button>' if features_on(T) else ""
    return (f'\n    <span class="langs" aria-label="{T.attr("common.languages")}">' + " · ".join(items) + "</span>"
            + share)


def tagline_html(T):
    """The line troid introduces itself with (og.tagline), for the home page: each sentence a box of its own, so a phone
    breaks between them, never mid-sentence, and the letters that spell troid in the wordmark's colours
    (site_text.tagline_parts)."""
    def mark(text):
        return "".join(html.escape(t) if r is None else f'<span class="{r}">{html.escape(t)}</span>'
                       for t, r in site_text.tagline_parts(text))
    parts = T("og.tagline").split(". ")
    return " ".join(f'<span class="s">{mark(p)}{"." if i < len(parts) - 1 else ""}</span>' for i, p in enumerate(parts))


NAV = [("index", "product.desk"), ("compare", "product.compare"), ("ledger", "product.ledger"),
       ("dashboard", "product.research"), ("chat", "product.ask"), ("faq", "common.nav.faq")]


def nav(T, page, live):
    """The site's links, the same on every page (the header partial, the FAQ, the research page, the ledger): the
    current page marked, the language switcher at the end. On a phone (640 px and under) they fold into a dropdown
    behind a button labelled "data" (the owner, 2026-09-26: "a drop down for the menu to fit, cleaner"; "rename menu button
    to read: data"); MENU in
    head_extra styles and runs it, and without script the links stay the one sideways-scrolling row they were."""
    links = []
    for pg, key in NAV:
        href = T.H if pg == "index" else f"{T.L}/{pg}"
        cur = ' aria-current="page"' if pg == page else ""
        links.append(f'<a href="{href}"{cur}>{T(key)}</a>')
    return (f'<button type="button" class="menu" aria-expanded="false" aria-controls="menu-nav">{T("common.nav.menu")}</button>\n'
            f'    <nav id="menu-nav">{"".join(links)}\n'
            f'    <a href="https://github.com/kunjancollective/troid">{T("common.nav.source")}</a>{switcher(T, page, live)}</nav>')


# The phone menu (nav above): the class goes on <html> before the first paint, so the page never shows the row and then
# folds it. A 640 px and under screen shows the button beside the wordmark and hides the links until it is pressed;
# they open as a panel under the bar, over the page, each link a 44 px target, the current page in the signal blue.
# A tap outside, Escape (focus back to the button) or widening past 640 px closes it.
MENU = """<style>
.menu{display:none}
@media (max-width:640px){
  .js-menu .bar{position:relative;flex-wrap:nowrap;align-items:center}
  .js-menu .menu{display:inline-flex;align-items:center;gap:8px;margin-inline-start:auto;min-height:36px;padding:0 12px;
    border:1px solid var(--line);border-radius:3px;background:none;color:var(--dim);font:500 12px/1 var(--mono);
    letter-spacing:.04em;cursor:pointer}
  .js-menu .menu::after{content:"";width:6px;height:6px;border:solid currentColor;border-width:0 1.5px 1.5px 0;
    transform:translateY(-2px) rotate(45deg);transition:transform var(--dur-fast,120ms) var(--ease-out,ease)}
  .js-menu .menu[aria-expanded="true"]{color:var(--ink);border-color:var(--dim)}
  .js-menu .menu[aria-expanded="true"]::after{transform:translateY(2px) rotate(-135deg)}
  .js-menu .menu:focus-visible{outline:1px solid var(--signal);outline-offset:2px}
  .js-menu .bar nav{display:none}
  .js-menu .bar nav.open{display:flex;flex-direction:column;align-items:stretch;flex:none;gap:0;position:absolute;
    top:calc(100% + 6px);inset-inline-end:0;z-index:60;width:min(260px,calc(100vw - 40px));margin:0;padding:6px 0;
    overflow:visible;white-space:normal;background:var(--surface);border:1px solid var(--line);border-radius:4px}
  .js-menu .bar nav.open a{display:block;padding:14px 16px;font-size:13px;line-height:16px;color:var(--ink);border:0}
  .js-menu .bar nav.open a::after{content:none}
  .js-menu .bar nav.open a[aria-current="page"]{color:var(--signal)}
  .js-menu .bar nav.open a+a{border-top:1px solid var(--line)}
  .js-menu .bar nav.open .langs,.js-menu .bar nav.open .share{padding:12px 16px}
}
@media (prefers-reduced-motion:reduce){.menu::after{transition:none}}
</style>
<script>document.documentElement.classList.add("js-menu");
document.addEventListener("DOMContentLoaded",function(){var b=document.querySelector(".menu"),n=document.getElementById("menu-nav");
if(!b||!n)return;function set(o){b.setAttribute("aria-expanded",o?"true":"false");n.classList.toggle("open",o)}
b.addEventListener("click",function(e){e.stopPropagation();set(b.getAttribute("aria-expanded")!=="true")});
document.addEventListener("click",function(e){if(n.classList.contains("open")&&!n.contains(e.target))set(false)});
document.addEventListener("keydown",function(e){if(e.key==="Escape"&&n.classList.contains("open")){set(false);b.focus()}});
var m=matchMedia("(min-width:641px)");(m.addEventListener?m.addEventListener("change",function(){set(false)}):0)});</script>"""


WORDMARK = json.loads((HERE / "wordmark_paths.json").read_text())


MARK_LINE = 1600     # the page's line height, 1.6, in font units: the line box the text wordmark sat in


def _letters(d):
    """A pair of the wordmark's letters as an SVG (backtest/wordmark.py): no font to wait for, so nothing moves when
    the page's fonts arrive (design handoff 2026-09-24, 1c). The box is the one the text had: Plex Mono's ascent and
    descent with half the 1.6 line height's leading on each side, 1.175em above the baseline and .425em below."""
    lead = (MARK_LINE - WORDMARK["ascent"] - WORDMARK["descent"]) // 2
    return (f'<svg viewBox="0 -{WORDMARK["ascent"] + lead} {WORDMARK["width"]} {MARK_LINE}" aria-hidden="true" focusable="false">'
            f'<path d="{d}"/></svg>')


def status_now(now=None):
    """The status light's state as web/public/status.json gives it at build time, by live.js's own rule:
    ("live" | "still" | "unknown", the minute its label names). The shadow run writes status.json before the pages
    render, so the dot is right on first paint; live.js only confirms or corrects it."""
    from datetime import datetime, timedelta, timezone
    try:
        s = json.loads((PUB / "status.json").read_text())
        run = datetime.fromisoformat(s["last_run_utc"])
        bar = datetime.fromisoformat(s["as_of_bar_utc"]) + timedelta(minutes=float(s.get("bar_minutes") or 0))
    except (OSError, ValueError, KeyError, TypeError):
        return "unknown", None
    now = now or datetime.now(timezone.utc)
    run_age, bar_age = (now - run).total_seconds() / 60, (now - bar).total_seconds() / 60
    stale = float(s["stale_after_minutes"])
    live = -30 < run_age <= stale and bar_age <= float(s.get("bar_stale_after_minutes") or stale)
    when = run if live else min(run, bar)
    return ("live" if live else "still"), when.astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M")


def mark(T):
    """The tr●id wordmark, the same on every page. "tr" and "id" link home; the dot is troid's status light and
    links to troid's ledger. It ripples while the last shadow run and the last bar sit inside the windows
    /status.json states, and holds still otherwise: the state is written here from status.json at build time
    (status_now), then checked by /live.js, which fades any change and writes the label with its time (neutral until
    then). The letters are SVG paths (_letters). Pinned left to right on a
    translated page (.mark is inline-flex, so a right-to-left page would otherwise read id·tr)."""
    ltr = "" if T.code == "en" else ' dir="ltr"'
    # only the state is baked in, never its time: live.js writes the label, so a shadow run that leaves the state as it
    # was leaves every page's bytes as they were (the owner, after the first build carried the run's minute)
    state, _ = status_now()
    label = T.attr("common.mark.ledger")
    return (f'<span class="mark"{ltr} translate="no"><a class="wm" href="{T.H}" aria-label="{T.attr("common.mark.home")}">'
            f'{_letters(WORDMARK["tr"])}</a>'
            f'<a class="dot{" live" if state == "live" else ""}" href="{T.L}/ledger" aria-label="{label}" title="{label}"'
            f' data-live="{T.attr("common.mark.live")}" data-still="{T.attr("common.mark.still")}" data-unknown="{T.attr("common.mark.unknown")}">'
            f'<i class="rp"></i></a>'
            f'<a class="wm" href="{T.H}" tabindex="-1" aria-hidden="true">{_letters(WORDMARK["id"])}</a></span>'
            f'<script src="/live.js" defer></script>')


def _ticker_spec():
    """The symbols and source web/api/ticker.js serves, read from that file, so the strip and the API can't disagree."""
    import re
    js = (ROOT / "web" / "api" / "ticker.js").read_text()
    syms = re.findall(r'\["([A-Z]+)", "[A-Z]+USDT"\]', js[js.index("const SYMBOLS"):js.index("const SOURCE")])
    return syms, re.search(r'const SOURCE = "([^"]+)"', js).group(1)


TICKER_SYMBOLS, TICKER_SOURCE = _ticker_spec()
TAPE = json.loads((ROOT / "firms.json").read_text())["_ticker_universe"]
# TradingView's widget locales (its Ticker Tape page lists them, read 2026-09-24): Hindi and Bengali are not among them,
# so those pages get the English tape.
TV_LOCALE = {"en": "en", "es": "es", "fr": "fr", "ru": "ru", "id": "id", "ar": "ar_AE", "zh": "zh_CN", "pt": "br"}
TV_CREDIT = "https://www.tradingview.com/"


def _tape_name(T, s, group):
    """A symbol as the tape and the still row name it: crypto and stock tickers as they are, commodities in words."""
    return T(f"ticker.sym.{s['sym']}") if group == "commodities" else s["sym"]


def tape_config(T, path=None):
    """The Ticker Tape widget's settings (ticker v3 handoff, section B). web/public/ticker.js adds colorTheme from the
    page's theme when it loads the widget. A tapped symbol opens troid's desk with it named, never TradingView's site
    (path: another page to open instead of the language's home page). largeChartUrl is the bare page: the widget appends
    ?tvwidgetsymbol=EXCHANGE%3ASYMBOL to whatever it is given and fills no {symbolname} placeholder (captured 2026-09-25,
    web/tape_captured.json; the old ?tvwidgetsymbol={symbolname}#desk put the symbol after the #, where the desk didn't
    look). desk2.js scrolls the desk into view itself."""
    return {"symbols": [{"proName": s["tv"], "description": _tape_name(T, s, g["group"])} for g in TAPE["groups"] for s in g["symbols"]],
            "showSymbolLogo": False, "isTransparent": True, "displayMode": "regular", "locale": TV_LOCALE.get(T.code, "en"),
            "largeChartUrl": f"{BASE_URL}{path or T.L or '/'}"}


def ticker(T, desk=False, path=None, hint=False):
    """The price tape under the header (web/public/ticker.js; ticker v3 handoff, section B): TradingView's Ticker Tape,
    scrolling, with its attribution under it, and troid's still row of the same symbols in the same reserved space.
    The still row shows under prefers-reduced-motion, when the visitor pauses the tape, and when the widget fails to
    load; its crypto prices come from /api/ticker (Binance.US), and on the desk each crypto symbol is a button that opens
    a note with "use as entry" (pop.js). Gold, oil and the stocks are names there: their quotes are TradingView's, inside
    its frame, and troid doesn't copy them. Both labels share one cell and the box has one height, so the header is the
    same height whatever shows. On the desk the credit line ends with how to use the tape there (hint; ticker v3
    handoff, section D)."""
    row = []
    for i, g in enumerate(TAPE["groups"]):
        if i:                                   # the first separator is a line break when the row has room for two lines
            row.append(f'<span class="tksep{" tkbr" if i == 1 else ""}" aria-hidden="true">│</span>')
        for s in g["symbols"]:
            if g["group"] == "crypto":
                inner = f'<b>{s["sym"]}</b> <span class="p">—</span> <span class="c"></span>'
                row.append(f'<button type="button" class="tki" data-sym="{s["sym"]}" data-pop="tk-use" aria-expanded="false" aria-controls="tk-use">{inner}</button>'
                           if desk else f'<span class="tki" data-sym="{s["sym"]}">{inner}</span>')
            else:
                row.append(f'<span class="tki tkx"><b>{_tape_name(T, s, g["group"])}</b></span>')
    note = (f'<div class="pop" id="tk-use" hidden><p class="tkn"></p><p><button type="button" class="linkbtn">{T("ticker.use")}</button></p></div>'
            if desk else "")
    cfg = html.escape(json.dumps(tape_config(T, path), ensure_ascii=False, separators=(",", ":")), quote=True)
    tip = f'<span class="tkh"> · {T("desk2.tape_hint")}</span>' if hint else ""
    return (f'<div class="tk off" id="tk" role="region" aria-label="{T.attr("ticker.aria")}" data-source="{TICKER_SOURCE}"'
            f' data-up="{T.attr("ticker.up")}" data-down="{T.attr("ticker.down")}" data-note="{T.attr("ticker.note")}" data-tv="{cfg}">'
            f'<div class="tkbox"><div class="tradingview-widget-container" id="tv"><div class="tradingview-widget-container__widget"></div></div>'
            f'<div class="tkrow">{"".join(row)}</div></div>'
            f'<p class="tkl"><span class="tkt"><span class="tkc"><a href="{TV_CREDIT}" rel="noopener nofollow" target="_blank">{T("ticker.credit")}</a>{tip}</span>'
            f'<span class="tks">{T("ticker.still", source=TICKER_SOURCE)} <span class="tkd">{T("ticker.delayed")}</span></span></span>'
            f'<button type="button" class="tkp" aria-controls="tk" aria-label="{T.attr("ticker.pause_label")}"'
            f' data-pause="{T.attr("ticker.pause_label")}" data-play="{T.attr("ticker.play_label")}">'
            f'<span class="tkpp">{T("ticker.pause")}</span><span class="tkpl">{T("ticker.play")}</span></button></p>'
            f'</div>{calendar_strip(T, desk)}{note}<script src="/ticker.js" defer></script>')


CAL_KINDS = ["cpi", "ppi", "jobs", "jolts", "gdp", "pce", "fomc", "minutes"]


def calendar_strip(T, desk=False):
    """The calendar strip under the tape (web/public/calendar.js; ticker v2 handoff, section D, kept by v3): the scheduled
    US releases of the next 7 days, from web/public/calendar.json, each opening a note with its source (pop.js, which
    the desk's template loads itself). On the desk each event says how long before or after the selected firm's reset
    it lands. Hidden, its space kept, until the schedule loads, and when it can't or is over 14 days old. The note says
    why troid lists them, the MEASURED finding with its sample (verify_claims re-measures it), and what it doesn't show."""
    t = {"kinds": {k: T(f"calendar.kind.{k}") for k in CAL_KINDS}, "longs": {k: T(f"calendar.long.{k}") for k in CAL_KINDS},
         "est": {k: T(f"calendar.est.{k}") for k in ("advance", "second", "third")},
         **{k: T(f"calendar.{k}") for k in ("before", "after", "h", "hm", "m", "empty")},
         **{k: T(f"calendar.note.{k}") for k in ("what", "inside", "outside", "source")}}
    data = html.escape(json.dumps(t, ensure_ascii=False, separators=(",", ":")), quote=True)
    return (f'<div class="cal off" id="cal" role="region" aria-label="{T.attr("calendar.aria")}" data-t="{data}"><div class="calrow"></div></div>'
            f'<div class="pop" id="cal-note" hidden><p class="cn1"></p>'
            f'<p>{T("calendar.note.why")} {T("calendar.note.measured")} {T("calendar.note.cause")}</p>'
            f'<p class="cn2"></p><p class="cn3"></p></div><script src="/calendar.js" defer></script>'
            + ("" if desk else '<script src="/pop.js" defer></script>'))


def html_attrs(T):
    return f' lang="{T.code}"' + ("" if T.code == "en" else f' dir="{T.lang["dir"]}"')


def common(T, page, live, preview=False):
    """What every template gets."""
    return {"t": T, "T": T, "code": T.code, "lang": T.lang, "dir": T.lang["dir"], "L": T.L, "H": T.H, "page": page,
            "html_attrs": html_attrs(T), "head_extra": head_extra(T, page, live), "og": og(T, page),
            "switcher": switcher(T, page, live), "nav": nav(T, page, live), "tagline": tagline_html(T), "mark": mark(T), "features": features_on(T), "live": live, "preview": preview,
            "ticker": ticker(T, desk=page == "index", hint=page == "index"),
            "footer": site_text.footer_html(T), "governs": governs_html(T),
            "governs_for": lambda key=None: governs_html(T, key),
            "intl": T.lang["intl"], "site_text": site_text,
            "country_box": country_box(T), "avail_attr": avail_attr(T),
            "src": lambda sid: sources.tier(T, sid), "S": sources.SOURCES, "GEO": geo.GEO, "geo_names": {k: f["name"] for k, f in json.loads((ROOT / "firms.json").read_text()).items()
                                                     if not k.startswith("_") and isinstance(f, dict) and "name" in f}, "pro_waitlist": published("pro"),
            "calc_audit": bool(SITE.get("calc_audit")), "page_list": lambda: page_list(T)}


def country_box(T):
    """Where i18n.js puts the country selector (compare page, firms panel). Nothing where the features are off."""
    return '<div class="country" data-country></div>' if features_on(T) else ""


def avail_attr(T):
    """A function for templates and generators: the data-avail attribute for a firm's block, or nothing."""
    return (lambda key: f' data-avail="{key}"') if features_on(T) else (lambda key: "")


def governs_html(T, summary_key=None):
    """On a translated page, before English legal text or quotation: a one-line summary in the reader's
    language, then 'This translation is provided for convenience. The English version governs.'"""
    if site_text._english(T):
        return ""
    s = f'<span class="gov-sum">{T(summary_key)}</span> ' if summary_key else ""
    return f'<p class="governs">{s}<span class="gov-line">{T("legal.governs")}</span></p>'


DATE_MARK = "\x00updated\x00"


def dated(text, old):
    """A page that shows a date ("Last updated", "Effective") shows the last change of its own content: the text
    between <!-- dated --> and <!-- /dated --> (challenge-proof audit, D4: the FAQ said "Last updated 23 September 2026"
    after changing on the 25th). The same content as the page published before (old) keeps that page's date; any
    change makes it today (UTC). Nav, ticker and footer are outside the marks, so a change there moves no date."""
    if DATE_MARK not in text:
        return text
    def region(s):
        i, j = s.find("<!-- dated"), s.find("<!-- /dated -->")
        return s[i:j] if 0 <= i < j else None
    new, prev, date = region(text), region(old) if old else None, None
    if new and prev:
        m = re.fullmatch(re.escape(new).replace(re.escape(DATE_MARK), "(.+?)"), prev, re.S)
        if m and len(set(m.groups())) == 1:
            date = m.group(1)
    from datetime import datetime, timezone
    return text.replace(DATE_MARK, date or datetime.now(timezone.utc).strftime("%Y-%m-%d"))


def render(template, T, page, live, preview=False, **extra):
    ctx = common(T, page, live, preview)
    ctx["updated"] = DATE_MARK
    ctx.update(extra)
    text = ENV.get_template(template).render(**ctx)
    prev = out_path(T.code, page)
    return finish(T, page, dated(text, prev.read_text() if prev.exists() else None))


def extra_context(T):
    """Generated fragments the static templates embed (from gen_compare), imported lazily so this module
    stays importable by the generators themselves."""
    import regions
    return regions.template_context(T)


GENERATED = {"compare": ("gen_compare", "render_compare"), "ledger": ("gen_ledger", "render_ledger"),
             "tearsheet": ("gen_tearsheet", "render_stub")}


def render_page(page, T, live, preview=False, ctx=None):
    """One page in T's language as HTML, or None where there is nothing to render yet (a page still waiting
    for its template, or the English tearsheet, which quantstats writes). The generators' own mains write their
    pages for every live language; the checks (i18n_equiv.py, i18n_pseudo.py) and previews come through here."""
    if page in STATIC:
        if not (TEMPLATES / f"{page}.html").exists():
            return None
        return render(f"{page}.html", T, page, live, preview, **(ctx if ctx is not None else extra_context(T)))
    if page == "tearsheet" and T.code == "en" and not getattr(T, "pseudo", False):
        return None
    if page in FIRM_PAGES:
        return __import__("gen_compare").render_firm(T, live, page, preview)
    mod_name, fn_name = GENERATED[page]
    fn = getattr(__import__(mod_name), fn_name, None)
    return fn(T, live) if fn else None


def render_static(codes, out=None, preview=False):
    live = targets(preview=preview) if preview else targets()
    written = []
    for code in codes:
        T = i18n.Strings(code, fallback=preview)
        ctx = extra_context(T)
        for page in STATIC:
            if not (TEMPLATES / f"{page}.html").exists() or (page == NOT_FOUND and code != "en"):
                continue                                    # not converted yet: the page in public/ stays as it is
            p = out_path(code, page, out)
            p.parent.mkdir(parents=True, exist_ok=True)
            text = render(f"{page}.html", T, page, live, preview, **ctx)
            if not p.exists() or p.read_text() != text:
                p.write_text(text)
                written.append(str(p.relative_to(out if out else PUB)))
        if code == "en" and out is None:
            for page, p in PRIVATE.items():
                # no price tape: TradingView's embed runs in the page, and this page takes an email
                text = render(f"{page}.html", T, page, live, preview, **dict(ctx, ticker=""))
                if not p.exists() or p.read_text() != text:
                    p.write_text(text)
                    written.append(str(p.relative_to(ROOT)))
        if T.missing:
            print(f"  {code}: {len(T.missing)} string(s) fell back to English (draft preview)")
    return written


def body_text(s):
    """A page's body as a reader reads it: scripts, styles, drawings, comments and tags dropped, spaces collapsed. A
    page's lastmod moves when this moves, not on a change to its head or to quantstats' fresh SVG ids."""
    i = s.lower().find("<body")
    b = s[i:] if i >= 0 else s
    b = re.sub(r"<(script|style|svg|noscript|template)\b.*?</\1\s*>", " ", b, flags=re.S | re.I)
    b = re.sub(r"<!--.*?-->", " ", b, flags=re.S)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", b))).strip()


# a URL's lastmod as the sitemap last wrote it, with the hash of the page's text on that date
LASTMOD = re.compile(r"<loc>([^<]+)</loc>\s*<lastmod>(\d{4}-\d{2}-\d{2})</lastmod><!-- text ([0-9a-f]{16}) -->")


# each page's name where troid lists its pages (llms.txt, the 404 page); a firm's page reads firm.name ("{firm}'s rules")
PAGE_NAMES = {"index": "product.desk", "compare": "product.compare", "ledger": "product.ledger", "dashboard": "product.research",
              "tearsheet": "common.link.tearsheet", "chat": "product.ask", "faq": "common.link.faq", "sources": "common.link.sources",
              "terms": "common.link.terms", "pro": "pro.hero.eyebrow"}


def published_pages():
    """Every page troid publishes, in the sitemap's order: PAGES, then a page a function serves while it is published."""
    return PAGES + [p for p in PRIVATE if published(p)]


def page_name(T, page):
    P = page_T(T, page)
    return P(PAGE_NAMES[page]) if page in PAGE_NAMES else P(f"{page}.name")


def page_list(T):
    """The 404 page's list (published_pages()): each page's address, its name and the line it previews with when shared
    ({page}.og.description, else its meta description), so an address with no page leads to every page there is."""
    out = []
    for page in published_pages():
        P = page_T(T, page)
        k = next(k for k in (f"{page}.og.description", f"{page}.meta.description") if k in P.en)
        out.append((T.H if page == "index" else T.L + "/" + page, page_name(T, page), P(k)))
    return out


# a page whose shared description leans on its share title for what state it is in: llms.txt sets the description under
# the page's bare name, so it reads the meta description, which says it. troid Pro's og:title is "in preparation" and
# its og.description gives the price alone, which under "troid Pro" reads as on sale (the SEO audit of 2026-11-09).
LLMS_META = {"pro"}


def llms_txt(base=None, today=None):
    """/llms.txt (llmstxt.org): what troid is and where each page and file is, for a language model reading the site.
    English. Each page's line is its own description (en.json: its structured-data description where it has one, the
    ledger's "Simulated: …", else the one it previews with when shared, else its meta description; LLMS_META's pages
    their meta description), the rest site_text.LLMS and the footer's words, so the file changes when the pages do.
    Dated under the summary with the day its text last changed, as the sitemap's lastmod is: the date already in
    base/llms.txt while the rest of the file is the same, else today (UTC)."""
    T, L = i18n.Strings("en"), site_text.LLMS

    def line(page):
        P = page_T(T, page)
        order = ("ld", "meta", "og") if page in LLMS_META else ("ld", "og", "meta")
        k = next(k for k in (*(f"{page}.{x}.description" for x in order), "og.description") if k in P.en)
        return f"- [{page_name(T, page)}]({BASE_URL}{page_url('en', page)}): {_plain(P(k))}"
    repo = next(u for u in SAME_AS if u.startswith("https://github.com/"))
    ext = [(u, T(site_text.LINK_KEYS[u])) for u in SAME_AS]
    head = ["# troid", "", "> " + _plain(T("index.meta.description")), ""]
    rest = ["", f"{L['about']} {site_text.NO_EDGE_SHORT}", "", site_text.FOOTER_TEXT, "",
            f"## {L['pages']}", "", *[line(p) for p in published_pages()], "",
            f"## {L['assist']}", "",
            f"- [TROID.md]({BASE_URL}/TROID.md): {L['troid_md']}",
            f"- [MCP server]({repo}/tree/main/mcp): {L['mcp']}",
            f"- [METHODOLOGY.md]({BASE_URL}/METHODOLOGY.md): {L['methodology']}", "",
            f"## {L['optional']}", "", *[f"- [{name}]({u})" for u, name in ext], ""]

    def text(date):
        return "\n".join([*head, L["updated"].format(date=date), *rest])
    f = (Path(base) if base else PUB) / "llms.txt"
    prev = f.read_text() if f.exists() else ""
    dated = re.escape(L["updated"]).replace(re.escape("{date}"), r"(\d{4}-\d{2}-\d{2})")
    m = re.search("^" + dated + "$", prev, re.M)
    if m and text(m.group(1)) == prev:
        return prev
    return text(today or datetime.now(timezone.utc).date().isoformat())


def write_seo(out=None, today=None):
    """robots.txt (allow all, with the sitemap line), llms.txt, BingSiteAuth.xml while site.json records Bing's value
    (bing_value), and sitemap.xml: every published page in every live
    language, with its hreflang alternates once a second language is live, and its lastmod: the day its text last
    changed (body_text), kept from the sitemap as last written while the text's hash is the same, else today (UTC).
    Written with each build."""
    base = Path(out) if out else PUB
    live = targets()
    old = base / "sitemap.xml"
    prev = {m.group(1): (m.group(2), m.group(3)) for m in LASTMOD.finditer(old.read_text())} if old.exists() else {}
    today = today or datetime.now(timezone.utc).date().isoformat()
    urls = []
    for code in live:
        for page in PAGES + [p for p in PRIVATE if published(p) and code == "en"]:
            f = PRIVATE[page] if page in PRIVATE else out_path(code, page, out)
            if not f.exists() and not (code == "en" and page == "tearsheet"):
                continue
            alts = ""
            if len(live) > 1:
                alts = "".join(f'\n    <xhtml:link rel="alternate" hreflang="{c}" href="{BASE_URL}{page_url(c, page)}"/>' for c in live)
                alts += f'\n    <xhtml:link rel="alternate" hreflang="x-default" href="{BASE_URL}{page_url("en", page)}"/>'
            loc = BASE_URL + page_url(code, page)
            h = hashlib.sha256(body_text(f.read_text()).encode()).hexdigest()[:16] if f.exists() else "0" * 16
            lm = prev[loc][0] if loc in prev and prev[loc][1] == h else today
            urls.append(f"  <url>\n    <loc>{loc}</loc>\n    <lastmod>{lm}</lastmod><!-- text {h} -->{alts}\n  </url>")
    xhtml = ' xmlns:xhtml="http://www.w3.org/1999/xhtml"' if len(live) > 1 else ""      # only once an alternate uses it
    sitemap = ('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"'
               + xhtml + '>\n' + "\n".join(urls) + "\n</urlset>\n")
    robots = f"User-agent: *\nAllow: /\n\nSitemap: {BASE_URL}/sitemap.xml\n"
    files = [("sitemap.xml", sitemap), ("robots.txt", robots), ("llms.txt", llms_txt(base, today))]
    written = []
    # Bing Webmaster's file check (/BingSiteAuth.xml), from the same public value as the home page's msvalidate.01 tag;
    # no file while site.json records none
    if BING:
        files.append((BING_FILE, f'<?xml version="1.0"?>\n<users>\n\t<user>{BING}</user>\n</users>\n'))
    elif (base / BING_FILE).exists():
        (base / BING_FILE).unlink(); written.append(BING_FILE)
    for name, text in files:
        f = base / name
        if not f.exists() or f.read_text() != text:
            f.write_text(text); written.append(name)
    return written


# the calculator audit's line under the desk (partials/_desk2.html), which the build fills from web/public/audit.json
AUDIT_LINE = re.compile(r'<p class="audit" id="audit"[^>]*>.*?</p>', re.S)


def write_audit_line():
    """The calculator audit's line (regions.desk_audit) on each live language's home page, as the build writes it from
    web/public/audit.json now, and the sitemap, whose entry follows the page's text: what the weekly audit's pull
    request carries beside audit.json (.github/workflows/audit.yml), so the page and the file reach main together. The
    rest of the page stays as published, because a whole build at that hour can bring in what isn't the audit's: the
    status light gone still on every page once the last shadow run is 13 hours old, or a new read date on /sources
    between Monday's calendar read and the next shadow run."""
    import regions
    if not SITE.get("calc_audit"):
        return []                                   # site.json has the line off the page
    live, written = targets(), []
    for code in live:
        T, f = i18n.Strings(code), out_path(code, "index")
        if regions.desk_audit(T) is None:
            sys.exit("web/public/audit.json is missing or doesn't hold together: there is no audit line to write")
        line, page = AUDIT_LINE.search(render_page("index", T, live)).group(0), f.read_text()
        text, n = AUDIT_LINE.subn(lambda _: line, page)
        if n != 1:
            sys.exit(f"{f.relative_to(PUB)} holds {n} audit lines, not one: build the site first")
        if text != page:
            f.write_text(text)
            written.append(str(f.relative_to(PUB)))
    return written + write_seo()


def prune(out=None):
    """Remove the directory of any language that is not live, so an unpublished language is not served."""
    base = Path(out) if out else PUB
    live = set(targets())
    gone = []
    for l in i18n.LANGS:
        d = base / l["code"]
        if l["code"] != "en" and l["code"] not in live and d.is_dir():
            shutil.rmtree(d)
            gone.append(l["code"])
        og_png = base / "og" / f"{l['code']}.png"
        if l["code"] != "en" and l["code"] not in live and og_png.exists():
            og_png.unlink()                          # its share image goes with it
    return gone


def main():
    ap = argparse.ArgumentParser()
    mode = ap.add_mutually_exclusive_group()
    mode.add_argument("--preview", metavar="OUT", help="render drafts too, into OUT (never web/public)")
    mode.add_argument("--audit-line", action="store_true", help="only the calculator audit's line, from audit.json, and the sitemap")
    ap.add_argument("--langs", help="comma-separated codes")
    a = ap.parse_args()
    only = a.langs.split(",") if a.langs else None
    if a.preview:
        out = Path(a.preview).resolve()
        if out == PUB.resolve() or PUB.resolve() in out.parents:
            sys.exit("--preview must not write into web/public")
        codes = targets(preview=True, only=only)
        w = render_static(codes, out, preview=True)
        live = targets(preview=True)
        for code in codes:
            T = i18n.Strings(code, fallback=True)
            for page in [*GENERATED, *FIRM_PAGES]:
                text = render_page(page, T, live, preview=True)
                if text is not None:
                    q = out_path(code, page, out); q.parent.mkdir(parents=True, exist_ok=True); q.write_text(text)
                    w.append(str(q.relative_to(out)))
        for f in PUB.iterdir():                     # assets, so the preview serves as a site
            if f.is_file() and f.suffix != ".html" and not (out / f.name).exists():
                shutil.copy(f, out / f.name)
    elif a.audit_line:
        w = write_audit_line()
    else:
        w = render_static(targets(only=only))
        gone = prune()
        w += write_seo()
        if gone:
            print(f"removed unpublished language directories: {gone}")
    print(f"site_build: {len(w)} page(s) written" + (f": {w}" if w and len(w) < 12 else ""))


if __name__ == "__main__":
    main()
