#!/usr/bin/env python3
"""The generated fragments troid's desk (index) embeds, built from firms.json: the firms panel, the calculator's
data, the crossover stat. Each takes the page's strings (i18n.Strings) so it renders in the reader's language;
with no strings (gen_compare.py's own calls) it renders English, exactly as before. site_build.py asks for them
through template_context(); gen_compare.py owns the rules they share (cite, sourced, link_live).

Words come from web/i18n (keys index.firms.*, index.crossover.*, index.js.*, prov.tail). Firm prose and rule values
from firms.json go through T.data(); firm names and rule-source names stay as the firm publishes them."""
from __future__ import annotations
import datetime as dt
import html
import json
import re

import i18n
import site_build
import site_text
import geo
import jsnum
from gen_compare import FIRMS, ORDER, FIELDS, RANK, cite, sourced, link_live, required_span   # noqa: F401


def _strings(T):
    """The page's strings, or English when a caller passes none."""
    return T if T is not None else i18n.Strings("en")


def _join(T, key, items):
    """Items joined one pair at a time through a language's own pattern: index.js.list_comma ('{a}, {b}') gives
    'a, b, c'; index.js.list_and ('{a} and {b}') gives 'a and b and c', as the English always read."""
    items = list(items)
    out = items[0] if items else ""
    for x in items[1:]:
        out = T(key, a=out, b=x)
    return out


def reference_firm():
    """The firm the desk and the crossover stat are computed against (firms.json 'reference')."""
    return FIRMS[next(k for k in ORDER if FIRMS[k].get("reference"))]


def _panel_read(f, what):
    """The date troid last read the documents a firm's panel summary or note states (firms.json {what}_src): every field
    it lists must have a recorded source (challenge-proof audit, E1)."""
    fields = f.get(what + "_src")
    assert fields, f"{f['name']}: {what} states figures with no {what}_src"
    dates = []
    for prod, x in fields:
        c = cite(f, x, prod)
        assert c, f"{f['name']}: {what} states {prod or ''} {x}, which has no recorded source"
        dates += c["o"]
    return max(dates)


def panel_cell(k, f, T=None):
    T = _strings(T)
    p = f["compare_product"]; name = html.escape(f["name"])
    # No standing beside a name: not a review rank (the ranking only chooses which firms troid covers, firms.json
    # _criterion) and not "reference" for the firm troid verified first (the owner's independence stance, 29-30 Sep
    # 2026). The dated review count below stays: it is the criterion's own figure, with its read date.
    rank = RANK.get(f["name"])
    head = name
    # One rule for every firm, the reference firm included: how many of the compare's rules are filled and how many
    # have a recorded source; a firm's own one-line summary (panel_summary), where it has one, sits above the count.
    n = sum(1 for x in FIELDS if p.get(x) is not None); m = sum(1 for x in FIELDS if sourced(f, x, p))
    count = T("index.firms.filled", n=n, total=len(FIELDS), m=m) if n else T("index.firms.pending")
    v = f'<div class="v" style="font-size:14px;margin:4px 0;color:var(--dim)">{count}</div>'
    if f.get("panel_summary"):
        v = (f'<div class="v" style="font-size:14px;margin:4px 0">{html.escape(T.data(f["panel_summary"]))}</div>\n      '
             f'<div class="s">{T("index.firms.summary_src", date=_panel_read(f, "panel_summary"))}</div>\n      ' + v)
    notes = []
    if rank: notes.append(T("index.firms.reviews", n=rank[1]["reviews"], rating=rank[1]["rating"], date=FIRMS["_external_ranking_snapshot"]["date"]))
    if f.get("panel_note"):
        notes.append(html.escape(T.data(f["panel_note"]))
                     + (" " + T("index.firms.note_src", date=_panel_read(f, "panel_note")) if re.search(r"\d", f["panel_note"]) else ""))
    note = f'\n      <div class="s">{" ".join(notes)}</div>' if notes else ""
    link = ""
    if link_live(f):
        # the link, disclosed; no pitch and no code beside it (the owner, 2026-11-24: a code stays inside the link's
        # address where the firm puts it there, and is never printed as text)
        bits = [f'<a href="{html.escape(f["affiliate_url"])}" rel="sponsored noopener">{T("index.firms.challenges", firm=name)}</a>',
                T("index.firms.affiliate")]
        hold = " data-avail-link" if site_build.features_on(T) else ""       # i18n.js hides it in a country the firm excludes
        inner = f'\n      <div class="s aff" style="margin-top:8px"{hold}>{" · ".join(bits)}</div>'
        if (f.get("required_disclaimer") or "").strip():                # the firm's own wording, beside its link (2d)
            inner += f'\n      <div class="s req"{hold}>{required_span(T, f)}</div>'
        # shown only where the visitor's country allows it (geo.json; plan 5.3), else the message
        link = "\n      " + geo.wrap(T, k, inner + "\n      ", msg_cls="s geono", sep="\n      ")
    return f'    <div class="cell"{site_build.avail_attr(T)(k)}>\n      <div class="k">{head}</div>\n      {v}{note}{link}\n    </div>'


def firms_panel_html(T=None):
    T = _strings(T)
    return ('  <div class="read" style="grid-template-columns:repeat(auto-fit,minmax(220px,1fr))">\n'
            + "\n".join(panel_cell(k, FIRMS[k], T) for k in ORDER) + "\n  </div>")


def desk_aff_html(T=None):
    """The affiliate line by the desk (the owner, 2026-10-01): one element, a direct child of the desk's grid, that CSS
    places under the result on a phone and under the Your risk card from 1100 px, never inside the verdict, readout or
    working. It holds a line per firm whose link is live; the desk's script shows only the selected firm's (deskAff in
    index.html) and hides the whole element for a firm with none, so it reads the same in every state. The link and
    "affiliate link" are 13px; the firm's required wording sits under its link; no code is printed (the owner,
    2026-11-24). Each firm's sentence, link and wording
    show only where the visitor's country allows the link (geo.json; plan 5.3), and the message in their place where
    it doesn't, or where the country can't be read."""
    T = _strings(T)
    first = next((k for k in ORDER if any(((FIRMS[k].get("calc") or {}).get("products") or {}).values())), None)
    rows = []
    for k in ORDER:
        f = FIRMS[k]
        if not link_live(f):
            continue
        bits = [T("desk2.aff.link", url=html.escape(f["affiliate_url"]), firm=html.escape(f["name"])), T("desk2.aff.funded")]
        req = (f'\n      <p class="req">{required_span(T, f)}</p>' if (f.get("required_disclaimer") or "").strip() else "")
        inner = f'\n      <p class="aw">{T("desk2.aff.why")}</p>\n      <p class="al">{" · ".join(bits)}</p>{req}\n    '
        rows.append(f'  <div data-aff="{k}"{"" if k == first else " hidden"}>\n    {geo.wrap(T, k, inner, sep=chr(10) + "    ")}\n  </div>')
    if not rows:
        return ""
    shown = first is not None and link_live(FIRMS[first])
    return f'<div class="affl" id="affl"{"" if shown else " hidden"}>\n' + "\n".join(rows) + "\n</div>"


def profiles_js(T=None):
    """The calculator's data: every listed firm's products with basis, drawdown, lock, hwm, fee, leverage. null = pending.
    Product labels are shown as text, so they pass through T.data(); rule-source names ('c') stay as recorded."""
    T = _strings(T)
    out = {}
    for k in ORDER:
        f = FIRMS[k]; c = f.get("calc") or {}; prods = f.get("products") or {}
        products = {}
        for pk, pc in (c.get("products") or {}).items():
            src = prods.get(pk) or {}
            dp = pc.get("daily_pct", src.get("daily_pct")); mp = pc.get("max_pct", src.get("max_pct"))
            if dp is None or mp is None:
                continue                                   # a product without both limits is not offered
            products[pk] = {"label": T.data(pc["label"]) if "label" in pc else pk, "d": dp, "m": mp,
                            "basis": pc.get("daily_basis", c.get("daily_basis")),
                            "dd": pc["drawdown"] if "drawdown" in pc else c.get("drawdown"),
                            "locks": pc.get("locks_at_initial_after_pct", c.get("locks_at_initial_after_pct")),
                            "hwm": pc.get("hwm_basis", c.get("hwm_basis")),
                            "fee": pc.get("fee_per_side_pct", c.get("fee_per_side_pct")),
                            "lev": pc.get("max_leverage", c.get("max_leverage")),
                            "levb": None if "max_leverage" in pc else [dict({k: v for k, v in b.items() if k != "cite"}, pv=cite(f, b["cite"]))
                                                                        for b in (c.get("lev_bands") or [])] or None,
                            "pv": {"d": cite(f, "daily_pct", pk, fallback=False), "m": cite(f, "max_pct", pk, fallback=False),
                                   "basis": cite(f, "daily_basis", pk, fallback="daily_basis" not in pc),
                                   "dd": cite(f, "drawdown", pk, fallback="drawdown" not in pc),
                                   "locks": cite(f, "locks_at_initial_after_pct", pk, fallback="locks_at_initial_after_pct" not in pc),
                                   "hwm": cite(f, "hwm_basis", pk, fallback="hwm_basis" not in pc),
                                   "fee": cite(f, "fee_per_side_pct", pk, fallback="fee_per_side_pct" not in pc),
                                   "lev": cite(f, "max_leverage", pk, fallback="max_leverage" not in pc)}}
            on = pc.get("lev_platforms", c.get("lev_platforms"))
            if on:                                         # the platforms the cap is for, where the firm's others allow more
                products[pk]["levp"] = on
        if products:
            out[k] = {"name": f["name"], "products": products}
            if f.get("reset_clock"):                        # the calendar strip's "before the reset" (calendar.js)
                out[k]["reset"] = {"time": f["reset_clock"]["time"], "tz": f["reset_clock"]["tz"]}
    ascii_ = site_text._english(T)                  # English exactly as before; other scripts written as themselves
    return ("<script>var FIRMS=" + json.dumps(out, separators=(",", ":"), ensure_ascii=ascii_) + ";var PROV_TAIL="
            + json.dumps(T("prov.tail"), ensure_ascii=ascii_)
            + ";</script>")


def crossover_html(T=None):
    """The landing page's crossover stat, DERIVED from the reference firm's compare product, with its provenance
    line. Only the initial-balance basis has this closed form: Q(1 − max% + daily%)."""
    T = _strings(T)
    f = reference_firm(); p = f["compare_product"]; pk = p["key"]; c = f.get("calc") or {}
    basis = ((c.get("products") or {}).get(pk) or {}).get("daily_basis", c.get("daily_basis"))
    assert basis == "initial", f"{f['name']} {pk}: the crossover stat's formula needs an initial-balance daily basis, got {basis}"
    q, d, m = 100_000, p["daily_pct"], p["max_pct"]
    x = round(q * (1 - m / 100 + d / 100))
    gap, day = q - x, q * d / 100
    by, order, dates = {}, [], set()
    for field, lab in (("daily_pct", "index.crossover.lab_daily"), ("max_pct", "index.crossover.lab_max"),
                       ("drawdown_type", "index.crossover.lab_static"), ("daily_basis", "index.crossover.lab_basis")):
        ct = cite(f, field, pk)
        assert ct, f"{f['name']} {pk}: the crossover stat uses {field}, which has no recorded source"
        if ct["c"] not in by:
            by[ct["c"]] = {"labs": [], "o": ct["o"]}; order.append(ct["c"])
        by[ct["c"]]["labs"].append(T(lab)); dates.update(ct["o"])
    srcs = " · ".join(T("index.js.prov_src_read", rules=_join(T, "index.js.list_comma", by[s]["labs"]), source=s,
                        dates=_join(T, "index.js.list_and", by[s]["o"])) if by[s]["o"] else
                      T("index.js.prov_src", rules=_join(T, "index.js.list_comma", by[s]["labs"]), source=s)
                      for s in order)
    label = T.data(p["label"])
    pv = T("index.crossover.prov", firm=f["name"], product=label, dates=_join(T, "index.js.list_and", sorted(dates)), sources=srcs,
           tail=T("prov.tail"), formula=T("index.crossover.formula", quota=f"${q:,}", max=m, daily=d))
    para = T("index.crossover.p_half" if gap * 2 == day else "index.crossover.p_share", quota=f"${q // 1000}k",
             product=html.escape(label), max=m, daily=d, gap=f"${gap:,}", share=f"{gap / day:.0%}")
    return (f'  <div class="stat"><div class="n">${x:,}</div>\n'
            f'    <p>{para}</p>\n'
            f'    <div class="prov">{pv}</div></div>')


def affiliate_notices_html(T=None):
    """/terms, "Affiliate notices": each listed firm's required sentence with the firm's name, generated so that a firm
    leaving the list takes its notice with it."""
    T = _strings(T)
    return "\n".join(f'<p><b>{html.escape(FIRMS[k]["name"])}</b>: {required_span(T, FIRMS[k])}</p>'
                     for k in ORDER if (FIRMS[k].get("required_disclaimer") or "").strip())


def why_these(T=None):
    """The desk's "why these 3?" note (2a): how many firms troid compares and which is the reference, from firms.json."""
    T = _strings(T)
    return T("index.why3.p", n=len(ORDER), firm=html.escape(reference_firm()["name"]), others=len(ORDER) - 1)


def _lev_caps(f, T):
    """(product label, cap) for each product the desk offers: the product's own cap, or the highest of the firm's
    bands; None where no cap, or no source for it, is recorded."""
    c = f.get("calc") or {}; prods = f.get("products") or {}; caps = []
    for pk, pc in (c.get("products") or {}).items():
        src = prods.get(pk) or {}
        if pc.get("daily_pct", src.get("daily_pct")) is None or pc.get("max_pct", src.get("max_pct")) is None:
            continue                                   # not offered on the desk (profiles_js)
        label = T.data(pc["label"]) if "label" in pc else pk
        bands = c.get("lev_bands") or []
        if "max_leverage" in pc or not bands:
            lev = pc.get("max_leverage", c.get("max_leverage"))
            ct = cite(f, "max_leverage", pk, fallback="max_leverage" not in pc)
            caps.append((label, lev if lev is not None and ct else None, ct["o"] if ct else []))
        else:
            cts = [cite(f, b["cite"]) for b in bands]
            caps.append((label, max(b["lev"] for b in bands) if all(cts) else None, [d for ct in cts if ct for d in ct["o"]]))
    return caps


def lev_first(T=None):
    """The leverage note's first sentence (2c): the firms whose every recorded cap is 5×, which is why 5× is the default
    (min(5, the product's cap)); then each firm, or product, with no recorded cap. Only caps firms.json records with a
    source, never one from memory: a firm with some products unrecorded is named with them."""
    T = _strings(T)
    five, pend, read = [], [], []
    for k in ORDER:
        name = html.escape(FIRMS[k]["name"]); caps = _lev_caps(FIRMS[k], T)
        known = [c for _, c, _ in caps if c is not None]
        missing = [html.escape(lab) for lab, c, _ in caps if c is None]
        if known and max(known) == 5:
            five.append(name); read += [d for _, c, ds in caps if c is not None for d in ds]
        if missing:
            pend.append(name if not known else T("index.lev.firm_product", firm=name, product=_join(T, "index.js.list_and", missing)))
    out = [T("index.lev.first_one" if len(five) == 1 else "index.lev.first_many", firms=_join(T, "index.js.list_and", five),
             date=max(read))] if five else []
    if pend:
        out.append(T("index.lev.pending", firms=_join(T, "index.js.list_and", pend)))
    return " ".join(out)


# The desk's glossary (glossary v2 handoff): every field label and every readout figure is a term that opens one of
# these. Fields carry a fixed example; the readout's carry a live line the desk's script writes from its own result
# (.gx, data-live), whose numbers i18n_equiv.py checks are all in that result or its inputs.
GLOSS_FIELDS = ["firm", "challenge", "quota", "equity", "daystart", "hirollover", "hwm", "side", "entry", "stop", "target_r",
                "risk_pct", "cap_pct", "leverage", "mode"]
GLOSS_READOUT = ["verdict", "binding", "room", "size", "margin", "risk", "fees", "stopd", "budget", "left", "breakers", "daily",
                 "floor", "liq"]


def term(tid, text):
    """A label or readout figure that opens glossary.{tid}: a dotted underline, reachable by Tab, described by the note."""
    return (f'<button type="button" class="term" data-tip="g-{tid}" aria-describedby="g-{tid}">{text}</button>')


def glossary_html(T=None, desk2=False):
    """Every glossary note the desk opens, in T's language. "Also called" stays in English in every language: those are
    the words on the firms' dashboards. A firm-specific example takes its firm, product and figure from firms.json, the
    reference firm's compare product, with the date troid read the rule. The redesigned desk (desk2) adds the Asset field's
    note, and Entry's example says where the live price is."""
    T = _strings(T)
    en = i18n.english()
    f = reference_firm(); p = f["compare_product"]; pk = p["key"]
    firm = html.escape(f["name"]); product = T.data(p["label"])
    ct = cite(f, "target_pct", pk)
    assert ct and ct["o"], f"{f['name']} {pk}: the Challenge example states a target, which has no recorded source"
    num = lambda x: f"{x:g}"
    kw = {"firm": {"firm": firm},
          "challenge": {"firm": firm, "product": product, "target": num(p["target_pct"]), "date": max(ct["o"])},
          "crossover": {"firm": firm, "product": product, "max": num(p["max_pct"]), "daily": num(p["daily_pct"]),
                        "x": f"${round(100_000 * (1 - p['max_pct'] / 100 + p['daily_pct'] / 100)):,}"}}
    label = lambda k: f'<span class="gk">{T(k)}</span> '

    def block(tid):
        g, out = f"glossary.{tid}", [f"<p>{T(f'glossary.{tid}.what')}</p>"]
        if desk2 and tid in DEFAULTS:              # a setting the desk starts with a value: say whose value it is
            out.append(f"<p>{T('glossary.default')}</p>")
        if tid == "leverage":
            first = lev_first(T)
            if first:
                out.append(f"<p>{first}</p>")
        if f"{g}.note" in en:
            out.append(f"<p>{T(f'{g}.note')}</p>")
        if f"{g}.also" in en:
            out.append(f'<p>{label("glossary.also_label")}<span lang="en" translate="no">{html.escape(en[f"{g}.also"])}</span></p>')
        if f"{g}.ex" in en:
            chip = f" {T('glossary.entry.chip')}" if desk2 and tid == "entry" else ""
            out.append(f"<p>{label('glossary.ex_label')}{T(f'{g}.ex', **kw.get(tid, {}))}{chip}</p>")
        if f"{g}.live" in en:
            out.append(f'<p class="gnow" hidden>{label("glossary.now_label")}<span class="gx" id="gx-{tid}" data-live="{T.attr(f"{g}.live")}"'
                       + (f' data-pending="{T.attr(f"{g}.pending")}"' if f"{g}.pending" in en else "") + "></span></p>")
        if f"{g}.formula" in en:
            out.append(f"<p><code>{T(f'{g}.formula')}</code></p>")
        if tid == "binding":                       # the crossover belongs with the limit it swaps
            out.append(f"<p>{T('glossary.crossover.what')}</p><p>{label('glossary.ex_label')}{T('glossary.crossover.ex', **kw['crossover'])}</p>"
                       f"<p><code>{T('glossary.crossover.formula')}</code></p>")
        return f'<div class="pop gl" id="g-{tid}" role="tooltip" hidden>{"".join(out)}</div>'
    return "\n  ".join(block(t) for t in (["asset"] if desk2 else []) + GLOSS_FIELDS + GLOSS_READOUT)


DEFAULTS = ["target_r", "risk_pct", "cap_pct", "leverage", "mode"]   # settings with a starting value; entry and stop start empty
TIERS = {"Major Crypto Assets": "major", "Minor Crypto Assets": "minor", "Traditional Trading Pairs": "tradfi"}


def _src(f, sid):
    """A firm's provenance source as the desk cites it: the document (without the firm's name in front), its
    URL and the date troid read it."""
    s = f["provenance"]["sources"][sid]
    doc = s["doc"][len(f["name"]) + 1:] if s["doc"].startswith(f["name"] + " ") else s["doc"]
    return {"doc": doc, "url": s["url"], "date": s["read_on"]}


def desk2_context(T):
    """What the desk's template gets for its redesigned parts (partials/_desk2.html; ticker v2 handoff, section E): the
    Asset field's options, grouped as firms.json _asset_universe groups them; DESK2DATA for web/public/desk2.js, which
    firms list each asset, as what and on which page read when, each firm's hold limit with its source, the tape's
    symbols (a tapped symbol opens the desk with it selected), and the tape's stocks no firm lists; the glossary with
    the Asset note."""
    T = _strings(T)
    raw = json.loads((site_build.ROOT / "firms.json").read_text())
    uni, tape = raw["_asset_universe"], raw["_ticker_universe"]
    tv = {s["sym"]: s["tv"] for g in tape["groups"] for s in g["symbols"]}
    names = {}
    assets, opts = {}, []
    for g in uni["groups"]:
        o = []
        for s in g["symbols"]:
            sym = s["sym"]
            name = T(f"ticker.sym.{sym}") if g["group"] == "commodities" else sym
            names[sym] = name
            listed = {}
            for fk, l in s["listed_by"].items():
                f = FIRMS[fk]
                tier = next((v for k, v in TIERS.items() if f"({k})" in l["as_listed"]), None)
                listed[fk] = {"as": l["as_listed"], **_src(f, l["src"]), "tier": tier,
                              "tier_name": next((k for k in TIERS if f"({k})" in l["as_listed"]), None)}
            assets[sym] = {"name": name, "group": g["group"], "tv": tv.get(sym), "listed": listed}
            o.append(f'<option value="{sym}">{html.escape(name)}</option>')
        label = T.attr("desk2.group." + g["group"])
        opts.append(f'<optgroup label="{label}">' + "".join(o) + "</optgroup>")
    hold = {}
    for fk in ORDER:
        f = FIRMS[fk]
        fld = f["provenance"].get("fields", {}).get("hold_cap")
        src = None
        if fld and fld.get("src"):
            srcs = [_src(f, s) for s in fld["src"]]
            sec = fld.get("section") or srcs[0]["doc"]
            sec = (sec[len(f["name"]) + 1:] if sec.startswith(f["name"] + " ") else sec).replace(" \u2014 ", ": ")
            src = {"doc": sec, "url": srcs[0]["url"], "date": max(s["date"] for s in srcs)}
        hold[fk] = {"days": f.get("hold_cap_days"), "src": src}
    unnamed = {}
    for fk, note in uni.get("_unnamed", {}).items():
        m = re.search(r"\((\w+_\d{4})\)", note)
        if m and m.group(1) in FIRMS[fk]["provenance"]["sources"]:
            unnamed[fk] = _src(FIRMS[fk], m.group(1))
    data = {"assets": assets, "hold": hold, "unnamed": unnamed, "names": {k: FIRMS[k]["name"] for k in ORDER},
            "tape_only": {sym: tv[sym] for sym in uni.get("not_listed", {}) if sym in tv}, "default": "BTC"}
    return {"asset_options": "".join(opts), "desk2_data": json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/"),
            "glossary": glossary_html(T, desk2=True)}


def _calendar_read():
    """The date troid last read the agencies' release schedules for the calendar strip (calendar.json), for /sources."""
    p = site_build.PUB / "calendar.json"
    return json.loads(p.read_text()).get("read", "") if p.exists() else ""


def desk_rules_read():
    """{'from', 'to'}: the first and the last date troid last read a rule the desk sizes with, for the "Rules read" line
    under the desk (calculator audit, 2026-09-29; a different claim from the audit's). The rules are, for every product
    the desk offers, its daily and max loss, the daily basis, the drawdown type (with its lock and high-water-mark basis
    where it trails), the fee and the leverage cap or each band of caps, each cited as the desk cites it; a rule read
    twice counts at its latest read. A pending rule has no value and an unsourced one no date, so neither moves the
    range. audit/provenance.py derives the same range from firms.json by its own rules; verify_claims.py holds the two
    equal."""
    dates = []
    for k, f in FIRMS.items():
        c = f.get("calc") if isinstance(f, dict) else None
        for pk, pc in ((c or {}).get("products") or {}).items():
            pr = (f.get("products") or {}).get(pk) or {}
            if pr.get("daily_pct") is None or pr.get("max_pct") is None:
                continue

            def val(x):
                return pc[x] if x in pc else c.get(x)
            cites = [cite(f, "daily_pct", pk, fallback=False), cite(f, "max_pct", pk, fallback=False)]
            fields = ["daily_basis", "drawdown", "fee_per_side_pct"]
            if val("drawdown") == "trailing":
                fields += ["locks_at_initial_after_pct", "hwm_basis"]
            cites += [cite(f, x, pk, fallback=x not in pc) for x in fields if val(x) is not None]
            if "max_leverage" not in pc and c.get("lev_bands"):
                cites += [cite(f, b["cite"], pk) for b in c["lev_bands"]]
            elif val("max_leverage") is not None:
                cites.append(cite(f, "max_leverage", pk, fallback="max_leverage" not in pc))
            dates += [max(x["o"]) for x in cites if x and x["o"]]
    return {"from": min(dates), "to": max(dates)} if dates else None


AUDIT_REPO = "https://github.com/kunjancollective/troid/blob/main/"


def desk_audit(T):
    """The calculator audit's line under the desk as the build writes it, so a reader or a crawler without the script
    sees it: web/public/audit.json's date (ISO, as the "Rules read" line has its dates until audit.js runs), its count
    in the page's number format, and the link to its report; None when the file is missing or doesn't hold together by
    audit.js's own rules, and the line stays hidden until the script finds one that does. audit.js brings the line up
    to the latest /audit.json on load, so a week merged after the build shows at once; the daily build catches the page
    up. verify_claims.py holds the line to the report it links."""
    p = site_build.PUB / "audit.json"
    try:
        a = json.loads(p.read_text())
    except (OSError, ValueError):
        return None
    if not isinstance(a, dict):
        return None
    n = lambda v: isinstance(v, int) and not isinstance(v, bool) and v >= 0
    d, week = str(a.get("date", "")), str(a.get("week", ""))
    try:
        ok = bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", d)) and bool(dt.date.fromisoformat(d))
    except ValueError:
        ok = False
    if not (ok and re.fullmatch(r"\d{4}-W\d{2}", week) and re.fullmatch(r"[0-9a-f]{40}", str(a.get("commit", "")))
            and all(n(a.get(k)) for k in ("checks", "passed", "failed")) and a["checks"] >= 1
            and a["checks"] == a["passed"] + a["failed"] and a.get("report") == f"audit/reports/{week}.md"):
        return None
    count = a["failed"] or a["passed"]
    return {"failed": a["failed"], "date": d, "n": jsnum.Intl(T.lang).num(count), "href": html.escape(AUDIT_REPO + a["report"])}


def ref_price():
    """The reference firm's compare product and its fee, with the date troid read the fee (the FAQ's "Is a challenge
    worth buying?"; challenge-proof audit, B1: the FAQ said $799, the 2-Step's, beside the 1-Step troid compares)."""
    f = reference_firm(); p = f["compare_product"]; c = cite(f, "price", p.get("key"))
    assert c, "the reference firm's price has no recorded source"
    # the level whose fee is recorded (the price's cite names it: "$100,000 account, fee $999"), as the crossover uses
    return {"fee": p["price"], "firm": html.escape(f["name"]), "quota": "$100,000",
            "product": html.escape(p["label"]), "date": max(c["o"])}


def rules_src(T, fields, derived=None):
    """A tier line for text that states the reference firm's rules (challenge-proof audit, E1): each field's recorded
    source in firms.json, the section and the date troid read it, and, where the text computes dollars from them, the
    arithmetic (DERIVED). A field with no recorded source stops the build: a rule troid can't source isn't stated."""
    T = _strings(T)
    f = reference_firm(); key = f["compare_product"].get("key"); seen = {}
    for x in fields:
        c = cite(f, x, key)
        assert c, f"{f['name']} {x}: no recorded source for a rule a page states"
        seen.setdefault(c["c"], set()).update(c["o"])
    docs = "; ".join(f"{sec} (read {max(ds)})" for sec, ds in seen.items())
    kw = {"firm": html.escape(f["name"]), "docs": html.escape(docs)}
    return T("tier.rules_derived", derived=T(derived), **kw) if derived else T("tier.rules", **kw)


def template_context(T):
    """The generated fragments the static page templates embed, in T's language (site_build.py), and the reference
    firm's name for the sentence under the firms panel (a firm's name comes from firms.json, never from en.json)."""
    return {"firms_panel": firms_panel_html(T), "profiles_js": profiles_js(T), "crossover": crossover_html(T),
            "reference_firm": html.escape(reference_firm()["name"]), "why_these": why_these(T), "lev_first": lev_first(T),
            "affiliate_notices": affiliate_notices_html(T), "desk_aff": desk_aff_html(T), "n_firms": len(ORDER), "term": term, "ref_price": ref_price(),
            "ranking": FIRMS["_external_ranking_snapshot"], "calendar_read": _calendar_read(), "rules_read": desk_rules_read(), "desk_audit": desk_audit(T),
            "rules_src": lambda fields, derived=None: rules_src(T, fields, derived), **desk2_context(T)}
