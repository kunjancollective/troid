#!/usr/bin/env python3
"""Render web/public/compare.html from firms.json, and rewrite the marked regions of index.html and faq.html.

Three columns, alphabetical, PER-CELL verification. Everything firm-specific on the site comes from
firms.json: the firms panel on the landing page (<!-- firms:start/end -->), the calculator's data
(<!-- profiles -->), the landing page's crossover stat with its provenance line (<!-- crossover -->), and the
shared footer (<!-- footer -->, from site_text.py) on every static page, which carries every listed firm's
required_disclaimer. The generic text around those regions never names a firm.

Every cell shows its value with its source and read date, 'source not yet recorded' where troid has a value
but no source, or 'pending' where it has no value. Derived cells compute only when their inputs exist. The
same rule applies to every firm. A firm's link shows once its affiliate agreement exists and daily, max,
target and price each have a recorded source (firms.json _link_rule, the page's words; _link_rule_impl, the check);
until then it is held. Nothing is
scored. Nothing is ranked.

The columns are in the page as served, sized at the page's default inputs (DEFAULTS; static_column, numbers written by
jsnum.py as the browser writes them), so a reader without the script and a search or AI crawler read every value with
its provenance line (launch handoff 2026-09-26, 5.1 item 4). The script's render() redraws them on load and on every
input; at the defaults it writes the same HTML, which web/test_compare_static.py holds in Chromium for every language.
A change to render() is a change to static_column(), and the test says so.

The page renders once per published language (render_compare; site_build.py). Its words come from
web/i18n (compare.*, and the script's compare.js.*); text from firms.json (labels, rule values, the
criterion, link rule and disclosure, open questions) goes through T.data, so a reviewed
translation of it shows and anything unreviewed stays in English. Rule-source names stay in English.
"""
from __future__ import annotations
import json, html, math, re, sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
import i18n
import jsnum
import site_build
import site_text
import geo
FIRMS = json.loads((HERE.parent / "firms.json").read_text())
BRAND = (HERE.parent / "web" / "public" / "index.html").read_text()
STYLE = BRAND[BRAND.index('<link rel="icon"'):BRAND.index("</style>") + 8]
ORDER = sorted(k for k in FIRMS if isinstance(FIRMS[k], dict) and "compare_product" in FIRMS[k])
FIELDS = ["daily_pct","max_pct","target_pct","min_days","price","daily_basis","drawdown_type","reset_utc",
          "fee_per_side_pct","max_leverage","hold_cap","max_open","refund","split","us_available",
          "consistency_rule","news_rule","profit_cap"]

INDEX = HERE.parent / "web" / "public" / "index.html"
FAQ = HERE.parent / "web" / "public" / "faq.html"
PUB = HERE.parent / "web" / "public"
RANK = {e["firm"]: (i + 1, e) for i, e in enumerate((FIRMS.get("_external_ranking_snapshot") or {}).get("top", []))}


def cite(f, field, product=None, fallback=True):
    """Where a rule was read: {'c': section, 'o': [read dates]} from firms.json provenance, or None when no source
    is recorded. A product's own limits never fall back to the firm-level cite (that would credit one product's
    source to another); firm-wide rules do."""
    P = f.get("provenance") or {}
    ent = ((P.get("products") or {}).get(product) or {}).get(field) if product else None
    if product and field in (P.get("product_only") or []):
        fallback = False                                  # the firm-level cite covers one product only
    if ent is None and fallback:
        ent = (P.get("fields") or {}).get(field)
    if not ent:
        return None
    S = P.get("sources") or {}
    unknown = [i for i in ent["src"] if i not in S]
    assert not unknown, f"{f['name']}: provenance for {field} cites unknown source(s) {unknown}"
    sec = ent["section"]
    if sec.startswith(f["name"] + " "):
        sec = sec[len(f["name"]) + 1:]                    # the block already names the firm
    return {"c": sec.replace(" — ", ": "), "o": sorted({S[i]["read_on"] for i in ent["src"] if S[i].get("read_on")})}


PROV_TAIL = "Rules change without notice. Verify with the firm before trading."


def sourced(f, x, p):
    """A compare cell with a value and a recorded source — looked up the way the cell's provenance block is."""
    return p.get(x) is not None and cite(f, x, p.get("key")) is not None


def link_live(f):
    """The contract (firms.json _link_rule_impl): a human set link_live, AND daily, max, target and price each have a
    recorded source. Until then the link is held."""
    p = f["compare_product"]
    return (bool(f.get("link_live")) and bool(f.get("affiliate_url"))
            and all(sourced(f, x, p) for x in ("daily_pct", "max_pct", "target_pct", "price")))


def last_read():
    """The most recent date troid read any listed firm's document: every read_on in firms.json outside _reading and
    _excluded (firms read and not listed). troid's compare shows it as 'reviewed', so the date moves when a read is
    recorded and never by hand."""
    dates = []
    def walk(x):
        if isinstance(x, dict):
            for k, v in x.items():
                if k == "read_on" and isinstance(v, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", v):
                    dates.append(v)
                else:
                    walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    for k, v in FIRMS.items():
        if k not in ("_reading", "_excluded"):            # a read of a firm not yet listed is not a review of the columns
            walk({k: v})
    return max(dates)


def reference():
    """The reference firm's entry (firms.json 'reference')."""
    return FIRMS[next(k for k in ORDER if FIRMS[k].get("reference"))]


# A firm's conflicts, on its own page and under troid's compare: the topic beside its documents on a wide screen and above
# them on a phone, what each document says in the ink, what troid shows last.
CONFLICTS_CSS = """.cf ul{list-style:none;margin:8px 0 0;padding:0}
.cf li{display:grid;grid-template-columns:minmax(0,220px) minmax(0,1fr);gap:0 24px;padding:12px 0;border-top:1px solid var(--line)}
.cf strong{grid-row:1/span 9;color:var(--ink);font-weight:600}.cf .sd,.cf .sh{grid-column:2;min-width:0;overflow-wrap:break-word;margin-bottom:3px}
.cf b{color:var(--ink);font-weight:400}.cf .rd{white-space:nowrap}.cf .sh{margin:3px 0 0;padding-inline-start:18px;position:relative;color:var(--ink)}
.cf .sh::before{content:"\\2192";content:"\\2192" / "";position:absolute;inset-inline-start:0;color:var(--signal)}[dir=rtl] .cf .sh::before{transform:scaleX(-1)}
@media(max-width:760px){.cf li{grid-template-columns:minmax(0,1fr)}.cf strong{grid-row:auto;margin-bottom:3px}.cf .sd,.cf .sh{grid-column:1}}"""


def conflicts_html(T, f, heading="p"):
    """A firm's logged conflicts between its own documents (_conflicts_found), each side with its document, linked, and
    the date troid read it, then what troid shows: one document to a line (CONFLICTS_CSS). Document labels and wording go
    through T.data. heading: the tag of its title line (a firm's page makes it a section heading, h2, over a panel). A
    conflict stays one <li> of inline tags, so claim_check reads its figures beside its read dates."""
    S = (f.get("provenance") or {}).get("sources") or {}
    items = []
    for c in f.get("_conflicts_found") or []:
        sides = []
        for s in c["sides"]:
            src = S.get(s.get("src")) or {}
            doc = html.escape(T.data(s["doc"]))
            if src.get("url"):
                doc = f'<a href="{html.escape(src["url"])}">{doc}</a>'
            read = src.get("read_on") or s.get("read_on")
            when = T("compare.conflicts.read", date=read) if read else T("compare.conflicts.unread")
            sides.append(f'<span class="sd">{doc} <span class="rd">({when}):</span> <b>{html.escape(T.data(s["says"]))}</b></span>')
        items.append("\n".join([f'<li><strong>{html.escape(T.data(c["topic"]))}</strong>', *sides,
                                f'<span class="sh">{T("compare.conflicts.troid", what=html.escape(T.data(c["troid"])))}</span></li>']))
    if not items:
        return ""
    title = T("compare.conflicts.h", firm=html.escape(f["name"]), n=len(items))
    rows = "<ul>" + "\n".join(items) + "</ul>"
    if heading == "p":
        return f'<div class="s cf" style="margin:18px 0 0;line-height:1.7"><p style="margin:0">{title}</p>\n{rows}</div>\n'
    return f'<{heading}>{title}</{heading}>\n<div class="rows cf">{rows}</div>\n'


def reading_next_html(T):
    """'Reading next', under the columns (the owner's brief, 2026-11-24): the firms troid has read or is reading and
    has not listed (firms.json _reading), names only, with no rule and no date promised, and the firms considered and
    left out (_excluded), each with its reason and the date troid read the firm's own page. An older _excluded note with
    no dated read is not named at all (the owner, 2026-11-24: no firm without a reason). Generated
    here, never hand-written; alphabetical, as everywhere."""
    K = _Kit(T)
    named = lambda d: sorted((v for k, v in (d or {}).items() if not k.startswith("_") and isinstance(v, dict)),  # noqa: E731
                             key=lambda v: v["name"].lower())
    reading = [html.escape(v["name"]) for v in named(FIRMS.get("_reading"))]
    out = []
    for v in named(FIRMS.get("_excluded")):
        name = html.escape(v["name"])
        if v.get("reason") and v.get("read_on"):
            src = v.get("src") or {}
            doc = html.escape(src.get("doc") or "")
            if src.get("url"):
                doc = f'<a href="{html.escape(src["url"])}">{doc}</a>'
            out.append("<li>" + T("compare.next.out.dated", firm=name, reason=html.escape(T.data(v["reason"])), doc=doc,
                                  date=v["read_on"]) + "</li>")
    if not reading and not out:
        return ""
    parts = [f'<p style="margin:0"><strong>{T("compare.next.h")}</strong></p>']
    if reading:
        parts.append(f'<p style="margin:4px 0 0">{T("compare.next.reading", firms=K.andj(reading))}</p>')
    if out:
        parts.append(f'<p style="margin:8px 0 0">{T("compare.next.out.h")}</p>\n'
                     f'<ul style="margin:4px 0 0;padding-inline-start:18px">{"".join(out)}</ul>')
    return '<div class="s" id="reading-next" style="margin:16px 0 0;line-height:1.7">' + "\n".join(parts) + "</div>\n"


def required_sentences():
    """Every listed firm's required disclaimer, verbatim, while the firm is listed."""
    return [(FIRMS[k]["name"], FIRMS[k]["required_disclaimer"].strip())
            for k in ORDER if (FIRMS[k].get("required_disclaimer") or "").strip()]


def required_span(T, f):
    """A firm's required sentence (firms.json required_disclaimer), verbatim: the firm's own words, so in English on
    every page. It sits beside the firm's link wherever troid shows one (this page's column foot, the desk's firms
    panel) and in the terms' affiliate notices; the site-wide footer names no firm (design handoff 2026-09-24, 2d)."""
    lang = "" if site_text._english(T) else ' lang="en"'
    return f'<span{lang}>{html.escape(f["required_disclaimer"].strip())}</span>'


def required_html(inline=False):
    items = required_sentences()
    if inline:
        return " ".join(html.escape(t) for _, t in items)
    return "\n".join(f"<p>{html.escape(t)}</p>" for _, t in items)


def rewrite_region(path, tag, inner):
    """Replace everything between <!-- tag:start --> and <!-- tag:end --> in a static page. Returns True if it changed."""
    start, end = f"<!-- {tag}:start -->", f"<!-- {tag}:end -->"
    s = path.read_text(); i = s.index(start) + len(start); j = s.index(end)
    body = ("\n" + inner.strip("\n") + "\n") if inner.strip() else "\n"
    new = s[:i] + body + s[j:]
    if new != s:
        path.write_text(new); return True
    return False


# Translated pages only (site_build.features_on): the daily reset gets the reader's local time beside it, the
# firm's link sits in a block i18n.js can replace with "not available in <country> per the firm's own documents".
RESET_FMT = ',function(x){return /^\\d\\d?:\\d\\d([–-]\\d\\d?:\\d\\d)?$/.test(x)?\'<bdi data-utc-hm="\'+x+\'">\'+x+\' UTC</bdi>\':x}'
AVAIL_WRAP = "\n      foot='<div data-avail-link>'+foot+'</div>';"
AFTER_RENDER = "\n  TROID.avail_apply(document);TROID.times(document);"


def _numbers(T):
    """The page's number helpers: English exactly as before; a translated page formats in its locale (i18n.js)."""
    if site_build.features_on(T):
        return ("function fx(x,d){return TROID.fixed(x,d)}function tl(x,o){return TROID.num(x,o)}"
                "function $(x){return TROID.usd(x,0)}")
    return ("function fx(x,d){return x.toFixed(d)}function tl(x,o){return x.toLocaleString(undefined,o)}"
            'function $(x){return "$"+tl(x,{maximumFractionDigits:0})}')


def _style(T):
    """index.html's icon, og and font links and its stylesheet, with the compare page's own og title and description
    (a shared /compare link previews as itself) and the language's og image."""
    og = site_build.og(T, "compare")
    s = re.sub(r'<meta name="twitter:card"[^>]*>\n?', "", STYLE)     # head_extra writes the card, on every page
    for prop, val in (("og:image", og["image"]), ("og:title", og["title"]), ("og:description", og["description"])):
        s = re.sub(rf'(<meta property="{prop}" content=")[^"]*(">)', lambda m, v=val: m.group(1) + v + m.group(2), s, count=1)
    return s


def header(T, live):
    """The compare page's bar (it has no <header> block, so not partials/_header.html): links inside T's language,
    the language switcher at the end of the nav."""
    return f'''<div class="bar">
  {site_build.mark(T)}
  {site_build.nav(T, "compare", live)}
</div>'''


def js_data(k, f, T):
    """One firm's column data for the page's script. p holds the rule values as firms.json has them (the script's
    logic reads them); pt holds the ones whose text differs in T's language, which the script shows instead."""
    p = f["compare_product"]
    link_ok = link_live(f)
    c = f.get("calc") or {}; pc = (c.get("products") or {}).get(p.get("key")) or {}
    pt = {}
    for x in FIELDS:
        if isinstance(p.get(x), str):
            t = T.data(p[x])
            if t != p[x]:
                pt[x] = t
    qs = f.get("_open_questions") or []
    on = pc.get("lev_platforms", c.get("lev_platforms"))      # the platforms the cap is for, where the firm's others allow more
    return {"key": k, "name": f["name"], "p": p, "pt": pt, "label": T.data(p["label"]),
        "basis": pc.get("daily_basis", c.get("daily_basis")),
        "lock": pc.get("locks_at_initial_after_pct", c.get("locks_at_initial_after_pct")),
        "prov": dict({x: cite(f, x, p.get("key")) for x in FIELDS if p.get(x) is not None},
                     **{b["cite"]: cite(f, b["cite"]) for b in (c.get("lev_bands") or []) if "max_leverage" not in pc}),
        "levb": None if "max_leverage" in pc else c.get("lev_bands"),
        **({"levp": on} if on else {}),
        "verified_n": sum(1 for x in FIELDS if p.get(x) is not None), "total": len(FIELDS),
        "open_n": len(qs), "open1": T.data(qs[0]).split(".")[0] if qs else None,
        "url": f.get("affiliate_url") if link_ok else None,
        "req": required_span(T, f) if link_ok and (f.get("required_disclaimer") or "").strip() else None,
        "geo": T("common.geo.hidden") if link_ok else None}


def js(k, f, T):
    return json.dumps(js_data(k, f, T), ensure_ascii=site_text._english(T))


# The page's inputs as it opens. Its script sizes every column at these, and the page carries the columns already
# sized at them, so a reader without the script, and a search or AI crawler, reads each firm's rules with their sources
# (launch handoff 2026-09-26, 5.1 item 4: until then the columns were empty until the script ran).
DEFAULTS = {"quota": 100000, "risk": 0.5, "stop": 1.66, "lev": 5}
RESET_HM = re.compile(r"[0-9][0-9]?:[0-9][0-9]([–-][0-9][0-9]?:[0-9][0-9])?")      # the script's reset test, ASCII digits


def _fmt(T):
    """The page's $ and fx, as _numbers(T) defines them in its script: Intl in the page's locale where the reading
    aids are on, otherwise toLocaleString and toFixed as an en-US browser writes them."""
    if site_build.features_on(T):
        I = jsnum.Intl(T.lang)
        return (lambda x: I.usd(x, 0)), I.fixed
    en = jsnum.Intl(i18n.BY_CODE["en"])
    return (lambda x: "$" + en.num(x, 0)), jsnum.to_fixed


class _Kit:
    """The page script's helpers (F, esc, list, andj, pv, row, rr, sec) in Python, for troid's compare columns
    (static_column) and a firm's page (render_firm) alike: the same provenance line under every rule."""
    def __init__(self, T):
        self.J = J = json.loads(T.js("compare.js."))
        self.usd, self.fx = _fmt(T)
        self.features = site_build.features_on(T)
        self.LAB = {k[4:]: v for k, v in J.items() if k.startswith("lab_")}
        self.tail, self.lc = T("prov.tail"), T("index.js.list_comma")
        self.P = '<span class="pend">' + J["pending"] + '</span>'

    @staticmethod
    def F(s, o):
        S = jsnum.js_str
        return re.sub(r"\{([A-Za-z0-9_]+)\}", lambda m: S(o[m.group(1)]) if m.group(1) in o else m.group(0), s)

    @staticmethod
    def esc(x):
        return jsnum.js_str(x).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace('"', "&quot;")

    def v(self, x, fmt=None):
        return self.P if x is None else (fmt(x) if fmt else jsnum.js_str(x))

    def lst(self, a):
        if not a:
            return ""
        acc = a[0]
        for y in a[1:]:
            acc = self.F(self.lc, {"a": acc, "b": y})
        return acc

    def andj(self, a):
        return "".join(a) if len(a) < 2 else self.F(self.J["list_and"], {"a": self.lst(a[:-1]), "b": a[-1]})

    def pv(self, f, keys, formula=None):
        J, p, LAB, F, esc = self.J, f["p"], self.LAB, self.F, self.esc
        by, order, dates, miss = {}, [], [], []
        for x in keys:
            c = f["prov"].get(x)
            if x in p and p[x] is None:
                continue
            if not c:
                miss.append(LAB.get(x) or x)
                continue
            if c["c"] not in by:
                by[c["c"]] = {"labs": [], "o": c["o"]}
                order.append(c["c"])
            by[c["c"]]["labs"].append(LAB.get(x) or x)
            for dt in c["o"]:
                if dt not in dates:
                    dates.append(dt)
        dates.sort()
        o = {"firm": esc(f["name"]), "product": esc(f["label"]), "missing": self.lst(miss), "tail": self.tail}
        if order:
            o["dates"] = self.andj(dates)
            o["sources"] = esc(order[0]) if len(order) == 1 and len(keys) == 1 else " · ".join(
                F(J["pv_src_read"] if len(dates) > 1 and by[c]["o"] else J["pv_src"],
                  {"labels": self.lst(by[c]["labs"]), "source": esc(c), "dates": self.andj(by[c]["o"])}) for c in order)
            t = F(J["pv_dated_miss"] if miss else J["pv_dated"], o)
        else:
            t = F(J["pv_miss"] if miss else J["pv_plain"], o)
        if not f["label"]:                                # a rule of the whole firm: the line names no product
            t = re.sub(r" {2,}", " ", t)
        if formula:
            t += " <code>" + formula + "</code>"
        return '<div class="pv">' + t + '</div>'

    @staticmethod
    def row(l, val, prov=""):
        return '<div class="r"><div class="rt"><span class="l">' + l + '</span><span class="v">' + val + '</span></div>' + (prov or "") + '</div>'

    def rr(self, f, l, x, fmt=None, formula=None):
        val = f["p"].get(x)
        return self.row(l, self.v(f["pt"][x] if x in f["pt"] else val, fmt), "" if val is None else self.pv(f, [x], formula))

    @staticmethod
    def sec(t):
        return '<div class="r sec">' + t + '</div>'


def static_column(d, T, inputs=DEFAULTS):
    """One firm's rows and column foot as the page's render() writes them at inputs: the same HTML, in the page before
    the script runs. d is the firm's js_data(). Each step mirrors render() line for line (render() stays the page's
    only logic once it runs); web/test_compare_static.py holds the two equal in Chromium, every language."""
    K_ = _Kit(T)
    J, usd, fx, features, P = K_.J, K_.usd, K_.fx, K_.features, K_.P
    f, p = d, d["p"]
    S, F, v = jsnum.js_str, K_.F, K_.v
    row, sec = K_.row, K_.sec

    def pv(keys, formula=None):
        return K_.pv(f, keys, formula)

    def rr(l, x, fmt=None, formula=None):
        return K_.rr(f, l, x, fmt, formula)

    def reset(x):
        return '<bdi data-utc-hm="' + S(x) + '">' + S(x) + ' UTC</bdi>' if RESET_HM.fullmatch(S(x)) else S(x)

    Q, rp, s, lev = (float(inputs["quota"]), float(inputs["risk"]) / 100, float(inputs["stop"]) / 100,
                     float(inputs["lev"]))
    dly = p["daily_pct"] / 100 if p.get("daily_pct") is not None else None
    m = p["max_pct"] / 100 if p.get("max_pct") is not None else None
    is_static = p.get("drawdown_type") is not None and S(p["drawdown_type"]).startswith("static")
    known = dly is not None and m is not None
    derivable = known and p.get("drawdown_type") is not None and p.get("daily_basis") is not None
    h = sec(J["sec_rules"])
    h += row(J["row_daily_loss"], v(p.get("daily_pct"), lambda x: S(x) + "% · " + usd(Q * x / 100)),
             "" if p.get("daily_pct") is None else pv(["daily_pct", "daily_basis"],
                                                     J["f_daily_day_start"] if f["basis"] == "day_start" else J["f_daily"]))
    h += rr(J["row_daily_basis"], "daily_basis")
    h += rr(J["row_reset"], "reset_utc", reset if features else None)
    h += row(J["row_max_loss"], v(p.get("max_pct"), lambda x: S(x) + "% · " + usd(Q * x / 100)),
             "" if p.get("max_pct") is None else pv(["max_pct", "drawdown_type"], J["f_max"] if is_static else J["f_max_trailing"]))
    h += rr(J["row_drawdown_type"], "drawdown_type")
    h += rr(J["row_target"], "target_pct", lambda x: S(x) + "%")
    h += rr(J["row_min_days"], "min_days")
    h += rr(J["row_leverage_cap"], "max_leverage", lambda x: S(x) + "×")
    h += rr(J["row_hold_cap"], "hold_cap")
    h += rr(J["row_open_positions"], "max_open")
    h += rr(J["row_consistency_rule"], "consistency_rule")
    h += rr(J["row_news_rule"], "news_rule")
    h += rr(J["row_profit_cap"], "profit_cap")
    h += sec(J["sec_sizing"])
    risk = rp * Q
    h += row(J["row_risk"], usd(risk) + " (" + fx(rp * 100, 2) + "%)",
             '<div class="pv">' + J["pv_inputs"] + ' <code>' + J["f_risk"] + '</code></div>')
    K = ["daily_pct", "max_pct", "daily_basis", "drawdown_type"]
    cross, cf = None, ""
    if derivable and is_static:
        if f["basis"] in ("initial", "max_balance_equity"):
            cross, cf = Q * (1 - m + dly), J["f_cf_initial"]
        elif f["basis"] == "day_start":
            cross, cf = Q * (1 - m) / (1 - dly), J["f_cf_day_start"]
    if cross is not None:
        room = Q - cross
        h += row(J["row_room"], usd(room) + " (" + fx(room / Q * 100, 1) + "%)", pv(K, F(J["f_room"], {"cf": cf})))
        h += row(J["row_cross"], usd(cross), pv(K, F(J["f_cross"], {"cf": cf})))
        # Which ceiling binds, not a breach: after floor(room / risk) losses the balance is still at or above the
        # crossover, and at the crossover itself the desk's tie-break names the daily limit, so an exact multiple keeps
        # its count here. That is why this stays floor() and is not the ceil() − 1 of the row below. The epsilon points
        # the same way as the tie-break: room and risk come out of float products, so an exact multiple can arrive as
        # 3.9999999999999942 (quota 12345, 0.5%, 4%/6%) or 7.99999999999997 (100000, 0.5%, 4%/8%), and floor() alone
        # would drop the loss the tie-break keeps.
        h += row(J["row_losses"], F(J["v_losses"], {"n": math.floor(room / risk + 1e-9), "pct": fx(rp * 100, 2)})
                 if room > 0 and risk > 0 else "—", pv(K, J["f_losses"]))
        # Losses that leave equity above the max-loss floor. A loss that lands exactly on it is a breach (firms word a
        # breach as reaching the limit, and troid's simulators count bal <= floor as failure), so an exact multiple
        # counts one fewer, as on the desk (calculator audit 2026-09-29, F7). The epsilon reads a quotient of
        # 12.000000000000002 as 12, not 13.
        h += row(J["row_survive"], F(J["v_survive"], {"n": math.ceil(Q * m / risk - 1e-9) - 1}) if risk > 0 else "—",
                 pv(["max_pct", "drawdown_type"], J["f_survive"]))
    elif derivable and not is_static:
        h += row(J["row_room"], '<span class="pend">' + J["v_room_trail"] + '</span>', pv(["drawdown_type"]))
        h += row(J["row_cross"], '<span class="pend">' + J["v_cross_trail"] + '</span>', pv(["drawdown_type"]))
        h += row(J["row_losses"], '<span class="pend">' + J["v_losses_trail"] + '</span>', pv(["drawdown_type"]))
        # A trailing floor sits a fixed quota × max% below the high-water mark (firms.json _trailing_trap), so the count
        # holds at every new high and falls below it; where the product locks the floor at the starting balance, room
        # grows again past the lock. The lock clause is shown only for a product whose calc states one.
        surv = F(J["v_survive_trail"], {"n": math.ceil(Q * m / risk - 1e-9) - 1})
        if f.get("lock") is not None:
            surv += F(J["v_survive_lock"], {"lock": S(f["lock"])})
        h += row(J["row_survive"], surv if risk > 0 else "—", pv(["max_pct", "drawdown_type"], J["f_survive"]))
    else:
        h += row(J["row_room"], P) + row(J["row_cross"], P) + row(J["row_losses"], P) + row(J["row_survive"], P)
    if p.get("fee_per_side_pct") is not None:
        # The compare has no side input, so this is the side-neutral share, both fees priced at the entry price. The desk
        # prices the exit fee at the stop (calculator audit F6): a long's share is a little lower, a short's a little
        # higher, and the neutral figure lies between them (verify_claims.py checks that). f_fee says so on the page.
        fee = p["fee_per_side_pct"] / 100
        drag = 2 * fee / (s + 2 * fee) * 100 if s > 0 else 0
        h += row(F(J["row_fee_at"], {"stop": fx(s * 100, 2)}), F(J["v_fee"], {"drag": fx(drag, 1), "fee": p["fee_per_side_pct"]}),
                 pv(["fee_per_side_pct"], J["f_fee"]))
    else:
        h += row(J["row_fee"], P)
    cap, ck = p.get("max_leverage"), "max_leverage"
    if f["levb"] is not None:                              # an empty list is truthy in the script
        cap = None
        for b in f["levb"]:
            if (b.get("max_quota") is None or Q <= b["max_quota"]) and (b.get("min_quota") is None or Q >= b["min_quota"]):
                cap, ck = b["lev"], b["cite"]
    if cap is not None:
        L = min(lev, cap)
        # a cap that is only for some of the firm's platforms names them, as on the desk (firms.json lev_platforms)
        on, lo = f.get("levp"), {"cap": cap, "quota": usd(Q)}
        on = on if on and cap < on["others_lev"] else None
        if on:
            lo |= {"platforms": K_.andj(on["capped"]), "others": K_.andj(on["others"]), "most": on["others_lev"]}
        h += row(J["row_liq"], F(J["v_liq"], {"pct": fx((1 - (1 - 1 / L)) * 100, 0), "lev": L}),
                 pv([ck], F(J["f_liq_on" if on else "f_liq"], lo)))
    else:
        h += row(J["row_liq"], P)
    h += sec(J["sec_cost"])
    h += rr(J["row_price"], "price") + rr(J["row_refund"], "refund") + rr(J["row_split"], "split")
    h += rr(J["row_us"], "us_available")
    if f["url"]:
        # One line: the link and "affiliate link", as the index's firms panel has it. The link is disclosed, never
        # sold, so nothing beside it says the price is lower (the owner's independence stance, 29 Sep 2026), and no
        # code is printed (the owner, 2026-11-24).
        foot = F(J["foot_link"], {"url": f["url"], "name": f["name"]})
        if f["req"]:
            foot += '<div class="req">' + f["req"] + '</div>'
        if features:
            foot = '<div data-avail-link>' + foot + '</div>'
        # shown only where the visitor's country allows the link (geo.json; plan 5.3), else the message; the script
        # below writes the same wrapper
        foot = geo.wrap(T, f["key"], foot)
    else:
        foot = '<span class="pend">' + F(J["foot_held"], {"name": f["name"]}) + '</span>'
    if f["open_n"]:
        foot += ('<div style="margin-top:8px;color:var(--dim);font-size:10.5px">'
                 + F(J["foot_open_n"] if f["open_n"] > 1 else J["foot_open_1"], {"n": f["open_n"], "first": f["open1"]}) + '</div>')
    return h, foot


def firm_page(k):
    """The address of a firm's page (site_build.FIRM_PAGES), without the language: firms/<slug>."""
    return next(pg for pg, key in site_build.FIRM_PAGES.items() if key == k)


def column(k, f, T):
    p = f["compare_product"]; n = sum(1 for x in FIELDS if p.get(x) is not None); m = sum(1 for x in FIELDS if sourced(f, x, p))
    tag = "good" if m == len(FIELDS) else ("warn" if m >= len(FIELDS)//2 else "bad")
    rows, foot = static_column(js_data(k, f, T), T)
    return f'''<div class="col" id="col-{k}">
  <div class="colhead"><div style="font-family:var(--mono);font-size:15px;font-weight:600"><a href="{T.L}/{firm_page(k)}" style="color:inherit">{html.escape(f["name"])}</a></div>
    <div class="s" style="margin-top:3px">{html.escape(T.data(p["label"]))}</div>
    <div style="margin-top:7px"><span class="tag {tag}">{T("compare.col.tag", n=n, total=len(FIELDS), m=m)}</span></div></div>
  <div class="rows" id="rows-{k}">{rows}</div><div class="colfoot" id="foot-{k}"{site_build.avail_attr(T)(k)}>{foot}</div></div>'''


def render_compare(T, live):
    """troid's compare in T's language, as HTML (site_build.GENERATED). T is an i18n.Strings, live the published
    language codes. English renders exactly as the page did before it was keyed. Its title and description name the
    firms from firms.json (site_build.page_T)."""
    T = site_build.page_T(T, "compare")
    gov = site_build.governs_html(T, "legal.summary.citations")
    D = lambda key: html.escape(T.data(FIRMS.get(key, "")))   # noqa: E731
    ref_text = D("_reference_firm").replace("{conflicts}", str(len(reference().get("_conflicts_found") or [])))
    return site_build.finish(T, "compare", f'''<!DOCTYPE html><html{site_build.html_attrs(T)}><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>{T("compare.meta.title")}</title>
{_style(T)}
<style>
.cols{{display:grid;grid-template-columns:repeat({min(len(ORDER), 3)},1fr);gap:1px;background:var(--line);border:1px solid var(--line);border-radius:4px;margin-top:14px}}
@media(max-width:760px){{.cols{{grid-template-columns:1fr}}}}
.col{{background:var(--surface);display:flex;flex-direction:column}}
.colhead{{padding:16px 16px 12px;border-bottom:1px solid var(--line)}}
.rows{{flex:1}}
.r{{padding:8px 16px;border-bottom:1px solid var(--line);font-family:var(--mono);font-size:12px}}
.r .rt{{display:flex;flex-wrap:wrap;justify-content:space-between;gap:0 10px}}.r .pv{{font-size:9.5px;line-height:1.5;color:var(--dim);margin-top:4px}}
.r .pv code{{font-size:9.5px;padding:0 3px}}.r .l{{color:var(--dim)}}.r .v{{font-variant-numeric:tabular-nums;margin-inline-start:auto;min-width:0;overflow-wrap:break-word}}   /* a figure sits at the end of its line; one that wraps fills it and reads from the start */
.r.sec{{background:var(--surface2);color:var(--dim);font-size:9.5px;text-transform:uppercase;letter-spacing:.12em;padding:6px 16px}}
.pend{{color:var(--dim);font-style:italic}}
.colfoot{{padding:14px 16px 16px;border-top:1px solid var(--line);font-family:var(--mono);font-size:12px;line-height:1.7;background:var(--surface2)}}
.colfoot .req{{margin-top:8px;color:var(--dim);font-size:10.5px;line-height:1.6}}
.colfoot .geono{{color:var(--dim)}}
.inputs{{display:grid;grid-template-columns:repeat(4,1fr);gap:10px}}
@media(max-width:640px){{.inputs{{grid-template-columns:1fr 1fr}}}}
/* a value that doesn't fit beside its label takes the next line, and nothing is wider than a phone (design handoff
   2026-09-24, 1a) */
.inputs>*{{min-width:0}}
.s{{font-family:var(--mono);font-size:10.5px;color:var(--dim)}}
.foot{{font-family:var(--mono);font-size:11px;color:var(--dim);border-top:1px solid var(--line);margin-top:36px;padding-top:20px;line-height:1.8}}
{CONFLICTS_CSS}
</style>{site_build.head_extra(T, "compare", live)}</head><body><div class="wrap">
{header(T, live)}
{site_build.ticker(T)}
<p class="eyebrow" style="margin-top:28px;text-transform:none">{T("product.compare")}</p>
<h1>{T("compare.hero.h1", n=len(ORDER))}</h1>
<p class="lede">{T("compare.hero.lede")}</p>
<p class="meta">{T("compare.hero.meta", n=len(ORDER), date=html.escape(last_read()))}</p>
{gov + chr(10) if gov else ""}<div class="panel"><p class="eyebrow">{T("compare.sizing.h")}</p><div class="inputs">
  <div><label>{T("compare.sizing.quota")}</label><input id="quota" type="number" value="{jsnum.js_str(DEFAULTS["quota"])}"></div>
  <div><label>{T("compare.sizing.risk")}</label><input id="risk" type="number" step="any" value="{jsnum.js_str(DEFAULTS["risk"])}"></div>
  <div><label>{T("compare.sizing.stop")}</label><input id="stop" type="number" step="any" value="{jsnum.js_str(DEFAULTS["stop"])}"></div>
  <div><label>{T("compare.sizing.lev")}</label><input id="lev" type="number" step="any" value="{jsnum.js_str(DEFAULTS["lev"])}"></div>
</div></div>
{site_build.country_box(T)}<div class="cols">{"".join(column(k, FIRMS[k], T) for k in ORDER)}</div>
<p class="s" id="subscribe" style="margin:16px 0 0;line-height:1.7">{site_text.subscribe_html(T)}</p>
{reading_next_html(T)}<p class="s" id="chosen" style="margin:16px 0 0;line-height:1.7">{ref_text} {D("_bitfunded_directory_note")}</p>
{conflicts_html(T, reference())}<p class="s" style="margin:10px 0 0;line-height:1.7">{D("_criterion")}</p>
<p class="s" style="margin:10px 0 0;line-height:1.7">{D("_link_rule")}</p>
<p class="s" style="margin:10px 0 0;line-height:1.7">{D("_disclosure")}</p>
<p class="foot">{site_text.footer_html(T)}</p>
</div>
<script>
var FIRMS={{{",".join(f'"{k}":{js(k, FIRMS[k], T)}' for k in ORDER)}}};var ORDER={json.dumps(ORDER)};
var T={T.js("compare.js.")},LANG="{T.code}";
function F(s,o){{return s.replace(/\\{{(\\w+)\\}}/g,function(m,k){{return k in o?o[k]:m}})}}
function n(id){{return parseFloat(document.getElementById(id).value)||0}}
{_numbers(T)}
var P='<span class="pend">'+T.pending+'</span>';
function v(x,fmt){{return (x===null||x===undefined)?P:(fmt?fmt(x):String(x))}}
function esc(x){{return String(x).replace(/[&<>"]/g,function(c){{return{{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}}[c]}})}}
var LAB={{}};for(var lk in T)if(lk.indexOf("lab_")===0)LAB[lk.slice(4)]=T[lk];
/* The provenance block under every number: firm, product, the date troid read each rule, the section, the formula.
   Section names stay in English, as each firm publishes them. */
var PROV_TAIL={json.dumps(T("prov.tail"), ensure_ascii=False)};
var LC={json.dumps(T("index.js.list_comma"), ensure_ascii=False)};
function list(a){{return a.length?a.reduce(function(x,y){{return F(LC,{{a:x,b:y}})}}):""}}
function andj(a){{return a.length<2?a.join(""):F(T.list_and,{{a:list(a.slice(0,-1)),b:a[a.length-1]}})}}
function pv(f,keys,formula){{
  var by={{}},order=[],dates=[],miss=[];
  keys.forEach(function(x){{var c=f.prov[x];if((x in f.p)&&(f.p[x]===null||f.p[x]===undefined))return;
    if(!c){{miss.push(LAB[x]||x);return}}
    if(!by[c.c]){{by[c.c]={{labs:[],o:c.o}};order.push(c.c)}}by[c.c].labs.push(LAB[x]||x);
    c.o.forEach(function(d){{if(dates.indexOf(d)<0)dates.push(d)}})}});
  dates.sort();
  var t,o={{firm:esc(f.name),product:esc(f.label),missing:list(miss),tail:PROV_TAIL}};
  if(order.length){{
    o.dates=andj(dates);
    o.sources=(order.length===1&&keys.length===1)?esc(order[0]):order.map(function(c){{
      return F(dates.length>1&&by[c].o.length?T.pv_src_read:T.pv_src,{{labels:list(by[c].labs),source:esc(c),dates:andj(by[c].o)}})}}).join(" · ");
    t=F(miss.length?T.pv_dated_miss:T.pv_dated,o);
  }}else t=F(miss.length?T.pv_miss:T.pv_plain,o);
  if(formula)t+=" <code>"+formula+"</code>";
  return '<div class="pv">'+t+'</div>';
}}
function row(l,val,prov){{return '<div class="r"><div class="rt"><span class="l">'+l+'</span><span class="v">'+val+'</span></div>'+(prov||"")+'</div>'}}
function rr(f,l,x,fmt,formula){{var val=f.p[x];return row(l,v(x in f.pt?f.pt[x]:val,fmt),val===null||val===undefined?"":pv(f,[x],formula))}}
function sec(t){{return '<div class="r sec">'+t+'</div>'}}
function render(){{
  var Q=n("quota"),rp=n("risk")/100,s=n("stop")/100,lev=n("lev");
  ORDER.forEach(function(k){{
    var f=FIRMS[k],p=f.p,h="";
    var d=p.daily_pct!=null?p.daily_pct/100:null,m=p.max_pct!=null?p.max_pct/100:null;
    var isStatic=p.drawdown_type!=null&&String(p.drawdown_type).indexOf("static")===0;
    var known=d!=null&&m!=null, derivable=known&&p.drawdown_type!=null&&p.daily_basis!=null;
    h+=sec(T.sec_rules);
    h+=row(T.row_daily_loss,v(p.daily_pct,function(x){{return x+"% · "+$(Q*x/100)}}),p.daily_pct==null?"":pv(f,["daily_pct","daily_basis"],
      f.basis==="day_start"?T.f_daily_day_start:T.f_daily));
    h+=rr(f,T.row_daily_basis,"daily_basis");
    h+=rr(f,T.row_reset,"reset_utc"{RESET_FMT if site_build.features_on(T) else ""});
    h+=row(T.row_max_loss,v(p.max_pct,function(x){{return x+"% · "+$(Q*x/100)}}),p.max_pct==null?"":pv(f,["max_pct","drawdown_type"],
      isStatic?T.f_max:T.f_max_trailing));
    h+=rr(f,T.row_drawdown_type,"drawdown_type");
    h+=rr(f,T.row_target,"target_pct",function(x){{return x+"%"}});
    h+=rr(f,T.row_min_days,"min_days");
    h+=rr(f,T.row_leverage_cap,"max_leverage",function(x){{return x+"×"}});
    h+=rr(f,T.row_hold_cap,"hold_cap");
    h+=rr(f,T.row_open_positions,"max_open");
    h+=rr(f,T.row_consistency_rule,"consistency_rule");
    h+=rr(f,T.row_news_rule,"news_rule");
    h+=rr(f,T.row_profit_cap,"profit_cap");
    h+=sec(T.sec_sizing);
    var risk=rp*Q;
    h+=row(T.row_risk,$(risk)+" ("+fx((rp*100),2)+"%)",'<div class="pv">'+T.pv_inputs+' <code>'+T.f_risk+'</code></div>');
    var K=["daily_pct","max_pct","daily_basis","drawdown_type"];
    var cross=null,cf="";
    if(derivable&&isStatic){{
      if(f.basis==="initial"||f.basis==="max_balance_equity"){{cross=Q*(1-m+d);cf=T.f_cf_initial;}}
      else if(f.basis==="day_start"){{cross=Q*(1-m)/(1-d);cf=T.f_cf_day_start;}}
    }}
    if(cross!==null){{
      var room=Q-cross;
      h+=row(T.row_room,$(room)+" ("+fx((room/Q*100),1)+"%)",pv(f,K,F(T.f_room,{{cf:cf}})));
      h+=row(T.row_cross,$(cross),pv(f,K,F(T.f_cross,{{cf:cf}})));
      h+=row(T.row_losses,room>0&&risk>0?F(T.v_losses,{{n:Math.floor(room/risk+1e-9),pct:fx((rp*100),2)}}):"—",pv(f,K,T.f_losses));
      h+=row(T.row_survive,risk>0?F(T.v_survive,{{n:Math.ceil(Q*m/risk-1e-9)-1}}):"—",pv(f,["max_pct","drawdown_type"],T.f_survive));
    }}else if(derivable&&!isStatic){{
      h+=row(T.row_room,'<span class="pend">'+T.v_room_trail+'</span>',pv(f,["drawdown_type"]));
      h+=row(T.row_cross,'<span class="pend">'+T.v_cross_trail+'</span>',pv(f,["drawdown_type"]));
      h+=row(T.row_losses,'<span class="pend">'+T.v_losses_trail+'</span>',pv(f,["drawdown_type"]));
      var surv=F(T.v_survive_trail,{{n:Math.ceil(Q*m/risk-1e-9)-1}});if(f.lock!=null)surv+=F(T.v_survive_lock,{{lock:String(f.lock)}});
      h+=row(T.row_survive,risk>0?surv:"—",pv(f,["max_pct","drawdown_type"],T.f_survive));
    }}else{{
      h+=row(T.row_room,P);h+=row(T.row_cross,P);h+=row(T.row_losses,P);h+=row(T.row_survive,P);
    }}
    if(p.fee_per_side_pct!=null){{var fee=p.fee_per_side_pct/100,drag=s>0?2*fee/(s+2*fee)*100:0;
      h+=row(F(T.row_fee_at,{{stop:fx((s*100),2)}}),F(T.v_fee,{{drag:fx(drag,1),fee:p.fee_per_side_pct}}),pv(f,["fee_per_side_pct"],T.f_fee));}}
    else h+=row(T.row_fee,P);
    var cap=p.max_leverage,ck="max_leverage";
    if(f.levb){{cap=null;f.levb.forEach(function(b){{if((b.max_quota==null||Q<=b.max_quota)&&(b.min_quota==null||Q>=b.min_quota)){{cap=b.lev;ck=b.cite}}}})}}
    if(cap!=null){{var L=Math.min(lev,cap),on=f.levp&&cap<f.levp.others_lev?f.levp:null,lo={{cap:cap,quota:$(Q)}};
      if(on){{lo.platforms=andj(on.capped);lo.others=andj(on.others);lo.most=on.others_lev}}
      h+=row(T.row_liq,F(T.v_liq,{{pct:fx(((1-(1-1/L))*100),0),lev:L}}),pv(f,[ck],F(on?T.f_liq_on:T.f_liq,lo)));}}
    else h+=row(T.row_liq,P);
    h+=sec(T.sec_cost);
    h+=rr(f,T.row_price,"price");h+=rr(f,T.row_refund,"refund");h+=rr(f,T.row_split,"split");
    h+=rr(f,T.row_us,"us_available");
    var foot="";
    if(f.url){{foot=F(T.foot_link,{{url:f.url,name:f.name}});
      if(f.req)foot+='<div class="req">'+f.req+'</div>';{AVAIL_WRAP if site_build.features_on(T) else ""}
      foot='<div data-geo="'+f.key+'">'+foot+'</div><div class="geono" data-geo-no="'+f.key+'">'+f.geo+'</div>';}}
    else foot='<span class="pend">'+F(T.foot_held,{{name:f.name}})+'</span>';
    if(f.open_n)foot+='<div style="margin-top:8px;color:var(--dim);font-size:10.5px">'+F(f.open_n>1?T.foot_open_n:T.foot_open_1,{{n:f.open_n,first:f.open1}})+'</div>';
    document.getElementById("rows-"+k).innerHTML=h;document.getElementById("foot-"+k).innerHTML=foot;
  }});{AFTER_RENDER if site_build.features_on(T) else ""}
}}
["quota","risk","stop","lev"].forEach(function(i){{document.getElementById(i).addEventListener("input",render)}});
render();
</script></body></html>''')


# ------------------------------------------------------------------ a firm's page (launch handoff 2026-09-26, 5.2 A)
# /firms/<slug>: every rule troid holds for one firm, from the firm's own documents, each with the section and the date
# troid read it. The compare column for the firm first (the same rows and provenance lines, at the compare's default
# sizing, no link: where affiliate links show is the owner's call, 5.3); then each product the desk sizes, a figure shown
# only with a source recorded for that product (the compare product may use the firm-wide one, as its column does); the
# funded stage and countries; the conflicts between the firm's documents; the rule changes troid logged.
PRODUCT_FIELDS = [("daily_pct", "row_daily_loss", "%"), ("max_pct", "row_max_loss", "%"), ("target_pct", "row_target", "%"),
                  ("min_days", "row_min_days", ""), ("max_leverage", "row_leverage_cap", "×"), ("split", "row_split", ""),
                  ("refund", "row_refund", "")]


def firm_read(f):
    """The last date troid read one of the firm's documents."""
    return max((s["read_on"] for s in ((f.get("provenance") or {}).get("sources") or {}).values() if s.get("read_on")), default="")


def product_rows(k, f, T):
    """Each other product troid's desk sizes for the firm (calc.products; the compare product is the rules section's),
    its limits as rows with their provenance lines. A figure needs a source recorded for that product: the firm-wide
    one would credit one product's source to another. A rule the firm's documents give for its other products and not for
    this one is a null in firms.json with the documents troid read for it: its row says pending, and where troid looked."""
    K_ = _Kit(T)
    cp = f["compare_product"].get("key")
    h = ""
    for pk, meta in ((f.get("calc") or {}).get("products") or {}).items():
        if pk == cp:
            continue                                      # the rules section above is this product's
        vals = (f.get("products") or {}).get(pk) or {}
        d = {"name": f["name"], "label": T.data(meta.get("label") or pk), "p": {}, "prov": {}, "pt": {}}
        rows = ""
        for x, lab, unit in PRODUCT_FIELDS:
            val, c = vals.get(x), cite(f, x, pk, fallback=False)
            if x in vals and val is None and c:
                rows += K_.row(K_.J[lab], K_.P, '<div class="pv">' + T("firm.products.unstated", firm=K_.esc(f["name"]), source=K_.esc(c["c"]),
                                                                       dates=K_.andj(c["o"])) + '</div>')
                continue
            if not isinstance(val, (int, float, str)) or isinstance(val, bool) or val == "":
                continue
            if c is None:
                rows += K_.row(K_.J[lab], '<span class="pend">' + T("firm.products.held") + '</span>')
                continue
            d["p"][x], d["prov"][x] = val, c
            shown = K_.esc(T.data(val)) if isinstance(val, str) else jsnum.js_str(val) + unit
            rows += K_.row(K_.J[lab], shown, K_.pv(d, [x]))
        if rows:
            h += K_.sec(K_.esc(d["label"])) + rows
    return h


# ---- text set to be read (2026-12-29). Bitfunded's rules as read on 28 Dec 2026 are paragraphs, five of them about 1,000
# characters or more, and the page had them in Plex Mono, one block apiece. BRAND.md keeps the mono for figures and labels and sets
# prose in Inter, so a rule in sentences is a list in Inter: its words are firms.json's, every one and in their order
# (web/test_firm_pages.py), only cut where a sentence, or a part of a list inside one, ends.
_OPEN, _CLOSE = "([（［“«", ")]）］”»"
_SHORT = re.compile(r"(?:\b[A-Za-z]|\be\.g|\bi\.e|\bvs|\bNo|\bArt|\bapprox)\.$")      # a full stop that ends no sentence
_SMALL = re.compile(r"troid\b|[a-z0-9-]+\.(?:com|ai|io)\b")       # what may open a sentence in small letters: troid, an address
_REF = re.compile(r"\((?:(?:Terms|FAQ|sections?|help centre|Restricted Trading Practices)\b[^();]*|\d+\.\d+(?:, \d+\.\d+)*)\)")


def _cuts(s):
    """Where s may be cut, as indexes past the mark and its space: after a sentence, after a semicolon, after a colon.
    Never inside brackets or double quotes. A sentence ends at . ! or ? before a space and a letter that isn't small
    (_SMALL aside), and at the full stops of the scripts that use none of these."""
    ends, semis, colons, depth, quoted = [], [], [], 0, False
    for i, c in enumerate(s[:-1]):
        if c in _OPEN:
            depth += 1
        elif c in _CLOSE:
            depth = max(0, depth - 1)
        elif c == '"':
            quoted = not quoted
        if depth or quoted:
            continue
        j = i + 1
        while j < len(s) and s[j].isspace():
            j += 1
        gap, nxt = j > i + 1, s[j:j + 1]
        stop = c in ".!?" or (c in _CLOSE + "\"'" and i and s[i - 1] in ".!?")
        if c in "。！？।" or (stop and gap and (not nxt.islower() or _SMALL.match(s, j)) and not _SHORT.search(s[:i + 1])):
            ends.append(j)
        elif c in ";；؛":
            semis.append(j)
        elif c == "：" or (c == ":" and gap):
            colons.append(j)
    return ends, semis, colons


def rule_items(s):
    """A rule's text as a list, [(lead, [parts])]: one entry a sentence. A sentence that lists things after a colon keeps
    what comes before it as the lead, its parts under it. A text that is one bare list, three parts or more and no full
    stop (the strategies a firm bans), gives each part an entry; any other sentence stays whole, so no clause is read
    without the one it depends on. The pieces joined by a space are the text."""
    s = s.strip()
    ends, semis, colons = _cuts(s)
    out = []
    for a, b in zip([0, *ends], [*ends, len(s)]):
        cut = [x for x in semis if a < x < b]
        parts = [s[x:y].strip() for x, y in zip([a, *cut], [*cut, b])]
        lead = next((x for x in colons if a < x < cut[0]), None) if cut else None
        if lead:
            out.append((s[a:lead].strip(), [s[lead:cut[0]].strip(), *parts[1:]]))
        elif len(parts) > 2 and not ends and s[-1] not in ".!?":
            out += [("", [x]) for x in parts]
        else:
            out.append(("", [s[a:b].strip()]))
    return out


def rule_html(text, over):
    """A rule's text, set to be read: a list (rule_items) when it is longer than over characters, else a paragraph. The
    clause or document a sentence is from stays in it, dimmed."""
    esc = lambda x: _REF.sub(lambda m: f'<span class="ref">{m[0]}</span>', _Kit.esc(x))   # noqa: E731
    items = rule_items(text)
    if len(text) <= over or len(items) < 2:
        return f"<p>{esc(text.strip())}</p>"
    return "<ul>" + "".join("<li>" + (esc(lead) + " <ul>" + " ".join(f"<li>{esc(x)}</li>" for x in parts) + "</ul>" if lead else esc(parts[0]))
                            + "</li>\n" for lead, parts in items) + "</ul>"


def steps_html(f, T):
    """The steps of a firm's margin limit as its page lists them (firms.json concentration_penalty_ladder: by product,
    [from %, penalty %], each step running to the next one's start and the last to 100%): a column for each ladder,
    products with the same one together. The products with none recorded are named under it: never given one. A range and a
    product's name are isolated (bdi), or a page in Arabic would read 55–64% from the wrong end."""
    ladder, penalty = f.get("concentration_penalty_ladder"), f.get("concentration_penalty_wording")
    if not (isinstance(ladder, dict) and penalty):
        return ""
    K_, cols, none = _Kit(T), [], []
    for pk, meta in ((f.get("calc") or {}).get("products") or {}).items():
        label = re.sub(r" · S\d$", "", html.escape(T.data(meta.get("label") or pk)))   # a challenge's stages share its ladder: name it once
        steps = ladder.get(pk)
        if not isinstance(steps, list):
            name = f'<bdi>{label.replace(" · ", " ")}</bdi>'      # "Funded after 1-Step", as a sentence reads it
            if name not in none:
                none.append(name)
            continue
        label = f"<bdi>{label}</bdi>"
        col = next((c for c in cols if c[0] == steps), None)
        if col is None:
            cols.append((steps, [label]))
        elif label not in col[1]:
            col[1].append(label)
    if not cols:
        return ""
    starts = sorted({a for steps, _ in cols for a, _ in steps})
    head = "".join(f'<th scope="col">{K_.andj(labels)}</th>' for _, labels in cols)
    body = ""
    for a, b in zip(starts, [*(x - 1 for x in starts[1:]), 100]):
        cells = [next((p for at, p in reversed(steps) if a >= at), None) for steps, _ in cols]
        body += (f'<tr><th scope="row"><bdi dir="ltr">{a}–{b}%</bdi></th>'
                 + "".join(f"<td>{p}%</td>" if p is not None else f'<td class="no">{T("firm.more.steps.none")}</td>' for p in cells) + "</tr>\n")
    return (f'<div class="steps"><table><caption>{T("firm.more.steps.cap", penalty=html.escape(T.data(penalty)))}</caption>\n'
            f'<thead><tr><th scope="col">{T("firm.more.steps.share")}</th>{head}</tr></thead>\n<tbody>{body}</tbody></table>'
            + (f'<p>{T("firm.more.steps.unrecorded", products=K_.andj(none), firm=html.escape(f["name"]))}</p>' if none else "") + "</div>")


def changes_html(f, T):
    """Every rule change troid logged, newest first: the latest day's open, the earlier ones folded under their count."""
    rc = sorted(f.get("rule_changes") or [], key=lambda c: c.get("date") or "", reverse=True)     # stable: a day's keep their order
    if not rc:
        return f'<p class="s">{T("firm.changes.none")}</p>'
    entry = lambda c: (f'<li class="e"><span class="d">{html.escape(c.get("date") or "")}</span> '   # noqa: E731
                       f'<div class="tx">{rule_html(T.data(c.get("found") or ""), 600)}</div></li>\n')
    ul = lambda cs: '<ul class="rows chg">' + "".join(entry(c) for c in cs) + "</ul>"   # noqa: E731
    new = [c for c in rc if c.get("date") == rc[0].get("date")]
    old = rc[len(new):]
    return ul(new) + (f'\n<details class="older"><summary>{T("firm.changes.earlier", n=len(old))}</summary>\n{ul(old)}</details>' if old else "")


def more_rows(k, f, T):
    """The rules no compare row holds (the funded stage, the margin limit, leverage where it depends on the platform or the account, how holding
    time is counted, opposite positions, payouts and their review, identity checks, challenges bought earlier, the strategies the firm bans, the
    countries it serves), where troid recorded a source for them. A rule of the
    whole firm (scope "firm" in its provenance) names no product in its source line: Instant's payouts are no 1-Step rule.
    Each is a box of its own: its name as a heading, its words (rule_html), the margin limit's steps under it, its source
    line. Returns the boxes and what the page's contents list links to, [(id, name)]."""
    K_ = _Kit(T)
    d = {"name": f["name"], "p": {}, "prov": {}, "pt": {}}
    fields = (f.get("provenance") or {}).get("fields") or {}
    a = f.get("availability") or {}
    h, links = "", []
    for x, key, sid in (("trader_stage_rule", "firm.more.trader_stage", "funded-stage"), ("concentration_limit", "firm.more.margin", "margin-limit"),
                        ("max_leverage", "firm.more.leverage", "leverage"), ("hold_counted", "firm.more.hold", "hold-limit"),
                        ("opposite_positions", "firm.more.opposite", "opposite-positions"),
                        ("payouts_note", "firm.more.payouts", "payouts"), ("payout_review", "firm.more.review", "payout-review"),
                        ("kyc", "firm.more.kyc", "identity-checks"), ("earlier_challenges", "firm.more.earlier", "earlier-challenges"),
                        ("prohibited_strategies", "firm.more.prohibited", "banned-strategies"), ("availability", "firm.more.availability", "countries")):
        c = cite(f, x)
        d["label"] = "" if (fields.get(x) or {}).get("scope") == "firm" else T.data(f["compare_product"]["label"])
        if x != "availability":
            shown = rule_html(T.data(f[x]), 200) if isinstance(f.get(x), str) and f[x] else None    # one number is the compare's row
        else:
            shown = (rule_html(T.data(a["note"]), 200) if a.get("note")
                     else "<p>" + T("firm.more.excluded", list=", ".join(a["excluded"])) + "</p>" if a.get("excluded") else None)
        if c is None or not shown:
            continue
        d["p"][x], d["prov"][x] = shown, c
        steps = steps_html(f, T) if x == "concentration_limit" else ""
        h += f'<div class="r rl" id="{sid}"><h3>{T(key)}</h3>\n<div class="tx">{shown}</div>{steps}{K_.pv(d, [x])}</div>\n'
        links.append((sid, T(key)))
    return h, links


def firm_aff_html(T, k, f):
    """troid's link on a firm's page (the owner's brief, 2026-11-24: a reader bought elsewhere without seeing it): one
    labelled link under the page's affiliate disclosure, only while the firm's link is live, in the desk's words and
    markup (regions.desk_aff_html) so it reads the same for every firm and nowhere as a recommendation. No code. The
    firm's required wording sits under it, word for word, and the whole block shows only where the visitor's country
    allows the link (geo.json)."""
    if not link_live(f):
        return ""
    bits = [T("desk2.aff.link", url=html.escape(f["affiliate_url"]), firm=html.escape(f["name"])), T("desk2.aff.funded")]
    req = f'\n  <p class="req">{required_span(T, f)}</p>' if (f.get("required_disclaimer") or "").strip() else ""
    inner = f'\n  <p class="aw">{T("desk2.aff.why")}</p>\n  <p class="al">{" · ".join(bits)}</p>{req}\n'
    return f'<div class="affl" id="affl">\n{geo.wrap(T, k, inner, sep=chr(10))}\n</div>'


def render_firm(T, live, page, preview=False):
    """A firm's page in T's language (site_build.FIRM_PAGES)."""
    FT = site_build.page_T(T, page)
    k = site_build.FIRM_PAGES[page]
    f = FIRMS[k]
    rows, _foot = static_column(js_data(k, f, FT), FT)          # the column's foot (link, code, open questions): not here
    # nor the column's sizing block: its "from your inputs" is the compare's inputs, and this page has none
    K_ = _Kit(FT)
    i, j = rows.index(K_.sec(K_.J["sec_sizing"])), rows.index(K_.sec(K_.J["sec_cost"]))
    rows = rows[:i] + rows[j:]
    read = firm_read(f)
    meta = (FT(f"{page}.hero.meta_verified", date=read, verified=f.get("verified_on")) if f.get("verified") and f.get("verified_on")
            else FT(f"{page}.hero.meta_unverified", date=read))
    products, (more, more_links), conflicts = product_rows(k, f, FT), more_rows(k, f, FT), conflicts_html(FT, f, "h2")
    # what the page holds, in its order: a firm's page runs to many screens on a phone
    contents = [{"id": sid, "label": label, "subs": subs} for sid, label, subs, on in (
        ("rules", FT(f"{page}.rules.h"), [], True), ("products", FT(f"{page}.products.h"), [], products),
        ("more", FT(f"{page}.more.h"), more_links, more),
        ("conflicts", FT("compare.conflicts.h", firm=html.escape(f["name"]), n=len(f.get("_conflicts_found") or [])), [], conflicts),
        ("changes", FT(f"{page}.changes.h"), [], True), ("arithmetic", FT(f"{page}.next.h"), [], True)) if on]
    ctx = {"firm": f["name"], "meta": meta, "partner": bool(f.get("affiliate_url")), "aff": firm_aff_html(FT, k, f), "rows": rows,
           "products": products, "more": more, "conflicts": conflicts, "contents": contents, "conflicts_css": CONFLICTS_CSS,
           "changes": changes_html(f, FT), "subscribe": site_text.subscribe_html(FT)}
    return site_build.render("firm.html", FT, page, live, preview, **ctx)


def unsourced():
    """Every compare cell that shows a value without a recorded source: troid's rule is that a cell shows a value only
    from the firm's own document, so the build refuses one (challenge-proof audit, 2026-09-26, C). Source it with a read
    date in firms.json provenance, or return it to pending (null)."""
    return [(FIRMS[k]["name"], x) for k in ORDER for x in FIELDS
            if FIRMS[k]["compare_product"].get(x) is not None and not sourced(FIRMS[k], x, FIRMS[k]["compare_product"])]


def main():
    bad = unsourced()
    if bad:
        sys.exit("compare: filled but unsourced — source each from the firm's document or return it to pending: "
                 + "; ".join(f"{n} {x}" for n, x in bad))
    live = site_build.targets()
    firm_pages = []
    for code in live:
        out = site_build.out_path(code, "compare")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(render_compare(i18n.Strings(code), live))
        for page in site_build.FIRM_PAGES:
            out = site_build.out_path(code, page)
            out.parent.mkdir(parents=True, exist_ok=True)
            text = render_firm(i18n.Strings(code), live, page)
            if not out.exists() or out.read_text() != text:
                out.write_text(text); firm_pages.append(str(out.relative_to(PUB)))
    cov={k:sum(1 for x in FIELDS if FIRMS[k]["compare_product"].get(x) is not None) for k in ORDER}
    links=[k for k in ORDER if link_live(FIRMS[k])]
    import regions
    templated = {pg for pg in site_build.STATIC if (site_build.TEMPLATES / f"{pg}.html").exists()}
    changed = [name for name, hit in (("index.html firms", "index" not in templated and rewrite_region(INDEX, "firms", regions.firms_panel_html())),
                                      ("index.html profiles", "index" not in templated and rewrite_region(INDEX, "profiles", regions.profiles_js())),
                                      ("index.html crossover", "index" not in templated and rewrite_region(INDEX, "crossover", regions.crossover_html())),
                                      ("dashboard.html hypo", "dashboard" not in templated and rewrite_region(PUB / "dashboard.html", "hypo", site_text.hypo_html())),
                                      *((f"{pg}.html footer", rewrite_region(PUB / f"{pg}.html", "footer", site_text.footer_html()))
                                        for pg in ("index", "faq", "dashboard", "chat", "terms")
                                        if (PUB / f"{pg}.html").exists() and pg not in templated)) if hit]
    changed += site_build.render_static(site_build.targets())
    changed += [f"removed {c}/" for c in site_build.prune()]
    changed += site_build.write_seo()
    # Context bundle for the assistant function (web/api/troid.js): a copy of firms.json outside
    # public/, packaged into the function by vercel.json includeFiles. Not served as a page.
    CONTEXT = HERE.parent / "web" / "context" / "firms.json"
    CONTEXT.parent.mkdir(exist_ok=True)
    if not CONTEXT.exists() or CONTEXT.read_bytes() != (HERE.parent / "firms.json").read_bytes():
        CONTEXT.write_bytes((HERE.parent / "firms.json").read_bytes()); changed.append("context/firms.json")
    print(f"compare.html: coverage {cov} of {len(FIELDS)}, every filled cell sourced · links live: {links} · required disclaimers: "
          f"{[n for n, _ in required_sentences()] or 'none'} · firm pages written: {firm_pages or 'none (already current)'} · "
          f"regions rewritten: {changed or 'none (already current)'}")


if __name__ == "__main__":
    main()
