#!/usr/bin/env python3
"""troid's page of each compared firm's rules, /firms/<slug> (launch handoff 2026-09-26, 5.2 A), as the build writes it.

  python web/test_firm_pages.py

- One page per firm on troid's compare (firms.json compare_product), at /firms/<key with - for _>, in the sitemap and
  llms.txt; /firms itself goes to troid's compare, not permanently (a list of firms may live there one day).
- The rules section is troid's compare column for that firm, row for row, without its sizing block (whose "from your
  inputs" would be untrue on a page with no inputs) and without its foot. A partner firm's page says troid is its affiliate, near the top, and
  under that line carries troid's one link to the firm while the link is live (the owner's brief, 2026-11-24): the
  desk's sentence, the same for every firm, "affiliate link" beside it, rel="sponsored", the firm's required wording
  word for word, inside the country wrapper, and no discount code.
- Each other product the desk sizes: a figure shows only beside a source recorded for that product (never the firm-wide
  one, which would credit one product's source to another), and equals firms.json; anything else is held, with no figure.
- The funded stage, the margin limit, payouts and their review, identity checks, challenges bought earlier and the
  countries, where a source is recorded, a rule of the whole firm with no product in its source line; every conflict between the firm's own documents
  under its own heading; every rule change troid logged, with its date.
- The layout of 2026-12-29 (BRAND.md, "A firm's page"): "On this page" links every section and every rule in sentences; those
  rules are lists whose words are firms.json's, every one and in order; the margin limit carries the steps the firm lists, for
  the products it lists them for; a conflict gives each document a line and troid's own figure the last; what changed is
  newest first, the days before the latest folded. (How a value sits on its line is web/test_compare_static.py's, in Chromium.)
- claim_check finds nothing on any of them. The words are the generic firm.* strings: no firm's name is in en.json.
- troid's compare links each firm's name to its page.
Reads files only. Spends nothing, calls no one.
"""
import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backtest"))
import claim_check  # noqa: E402
import gen_compare  # noqa: E402
import i18n  # noqa: E402
import site_build  # noqa: E402

fails, n = [], 0


def ok(name, cond, info=""):
    global n
    n += 1
    print(("ok   " if cond else "FAIL ") + name + ("" if cond else f"  {str(info)[:500]}"))
    if not cond:
        fails.append(name)


def section(s, sid):
    m = re.search(rf'<section class="fr" id="{sid}">(.*?)</section>', s, re.S)
    return m.group(1) if m else ""


def words(h):
    """What a reader reads in a piece of the page: the tags dropped, never a space put in for one, white space as one space."""
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", h))).strip()


def boxes(more):
    """The rules in sentences: {id: (name, its text's HTML, its steps' HTML, its source line)}, in the page's order."""
    return {i: (words(h), t, st, html.unescape(pv)) for i, h, t, st, pv in re.findall(
        r'<div class="r rl" id="([a-z-]+)"><h3>(.*?)</h3>\n<div class="tx">(.*?)</div>(.*?)<div class="pv">(.*?)</div></div>', more, re.S)}


F = gen_compare.FIRMS
T = i18n.Strings("en")
EN = json.loads((ROOT / "web" / "i18n" / "en.json").read_text())
V = json.loads((ROOT / "web" / "vercel.json").read_text())
SITEMAP = (site_build.PUB / "sitemap.xml").read_text()
LLMS = (site_build.PUB / "llms.txt").read_text()
COMPARE = (site_build.PUB / "compare.html").read_text()

ok("one page per firm on troid's compare, each at /firms/<slug>",
   sorted(site_build.FIRM_PAGES.values()) == sorted(gen_compare.ORDER)
   and all(pg == "firms/" + k.replace("_", "-") for pg, k in site_build.FIRM_PAGES.items()), site_build.FIRM_PAGES)
ok("/firms goes to troid's compare, not permanently",
   any(r["source"] == "/firms" and r["destination"] == "/compare" and r["permanent"] is False for r in V["redirects"]), V["redirects"])
names = [F[k]["name"] for k in gen_compare.ORDER]
firm_keys = {k: v for k, v in EN.items() if k.startswith("firm.")}
ok(f"the page's words are the generic firm.* strings ({len(firm_keys)}): no firm named in en.json",
   firm_keys and not [k for k, v in firm_keys.items() if any(nm in v for nm in names)], [k for k, v in firm_keys.items() if any(nm in v for nm in names)])

# how a rule's text is cut into a list (gen_compare.rule_items): only where a sentence, or a part of a list in one, ends
for what, text, want in (
    ("a sentence to an entry, never cut inside brackets, quotes or a clause number",
     'A step is 50% (s.2; s.3. See both). It says "yes. No" once. Terms 9.1 and 9.2 hold.',
     [("", ["A step is 50% (s.2; s.3. See both)."]), ("", ['It says "yes. No" once.']), ("", ["Terms 9.1 and 9.2 hold."])]),
    ("what a sentence lists after a colon goes under it", "Instant: one a month; 5% profit from the second. It resets at 16:00; ask.",
     [("Instant:", ["one a month;", "5% profit from the second."]), ("", ["It resets at 16:00; ask."])]),
    ("a bare list gives each part an entry", "hedging; bots, scripts; signals", [("", ["hedging;"]), ("", ["bots, scripts;"]), ("", ["signals"])]),
    ("a sentence of several clauses stays whole: none is read without the one it depends on",
     "The plan is old; its article says so; but it is still sold. Ask.", [("", ["The plan is old; its article says so; but it is still sold."]), ("", ["Ask."])]),
    ("troid's name and an address may open a sentence in small letters", "It says 5. troid shows 5. brightfunded.com says 6.",
     [("", ["It says 5."]), ("", ["troid shows 5."]), ("", ["brightfunded.com says 6."])]),
    ("an abbreviation ends no sentence", "U.S. Residents pay a fee, e.g. The larger one.", [("", ["U.S. Residents pay a fee, e.g. The larger one."])]),
    ("a script with no space after its full stop", "每次付款前都会审核。可以申诉一次。", [("", ["每次付款前都会审核。"]), ("", ["可以申诉一次。"])]),
):
    got = gen_compare.rule_items(text)
    ok(f"a rule's text as a list: {what}", got == want, got)

for page, k in site_build.FIRM_PAGES.items():
    f = F[k]
    path = site_build.out_path("en", page)
    ok(f"{page}: written", path.exists(), path)
    if not path.exists():
        continue
    s = path.read_text()
    FT = site_build.page_T(T, page)
    url = site_build.BASE_URL + site_build.page_url("en", page)
    ok(f"{page}: its title and h1 name the firm, from firms.json", f"<title>{FT(page + '.meta.title')}</title>" in s
       and f["name"] in FT(page + ".meta.title") and re.search(rf"<h1>{re.escape(f['name'])}'s rules</h1>", s) is not None)
    ok(f"{page}: in the sitemap and llms.txt", f"<loc>{url}</loc>" in SITEMAP and f"]({url}): " in LLMS)

    # the rules: the compare column, without its sizing block and its foot
    rows, foot = gen_compare.static_column(gen_compare.js_data(k, f, FT), FT)
    K_ = gen_compare._Kit(FT)
    i, j = rows.index(K_.sec(K_.J["sec_sizing"])), rows.index(K_.sec(K_.J["sec_cost"]))
    rules = section(s, "rules")
    ok(f"{page}: the rules are troid's compare column for {f['name']}, row for row, without the sizing block",
       f'<div class="rows">{rows[:i] + rows[j:]}</div>' in rules and K_.J["sec_sizing"] not in rules and "From your inputs" not in s)
    ok(f"{page}: every rule's value is the compare's, with its provenance line",
       all(m in rules for m in re.findall(r'<div class="r"><div class="rt">.*?</div>(?:<div class="pv">.*?</div>)?</div>', rows[:i])))
    # troid's link (the owner's brief, 2026-11-24): one, labelled, under the disclosure, only while the link is live
    url = html.escape(f.get("affiliate_url") or "")
    codes = [x for x in (f.get("affiliate_code"), (f.get("affiliate_agreement") or {}).get("customer_code")) if x]
    shown = s.replace(url, "") if url else s                # a code that is part of the link's address is not a shown code
    ok(f"{page}: no discount code shown, and not the compare column's foot", not any(c in shown for c in codes) and foot[:40] not in s,
       [c for c in codes if c in shown])
    if gen_compare.link_live(f):
        m = re.search(r'<div class="affl" id="affl">\n<div data-geo="' + k + r'">(.*?)</div>\n<div class="geono" data-geo-no="' + k + '">', s, re.S)
        block = m.group(1) if m else ""
        ok(f"{page}: one link to the firm, labelled an affiliate link, sponsored, in its country wrapper",
           bool(m) and s.count(url) == 1 and f'<a href="{url}" rel="sponsored noopener" target="_blank">' in block
           and T("index.firms.affiliate") in block, s.count(url))
        ok(f"{page}: the same sentence as the desk's and every firm's, naming no firm",
           f'<p class="aw">{T("desk2.aff.why")}</p>' in block and f["name"] not in T("desk2.aff.why"))
        req = (f.get("required_disclaimer") or "").strip()
        ok(f"{page}: " + ("the firm's required wording under the link, word for word" if req else "no required wording: none recorded"),
           (html.escape(req, quote=False) in block or req in block) if req else 'class="req"' not in block)
        ok(f"{page}: the link sits under the disclosure and above the rules",
           s.index(FT(f"{page}.disclosure")) < s.index('id="affl"') < s.index('id="rules"'))
    else:
        ok(f"{page}: no link: the firm's link is not live", 'id="affl"' not in s and (not url or url not in s))
    disc = FT(f"{page}.disclosure")
    ok(f"{page}: " + ("says troid is its affiliate, near the top" if f.get("affiliate_url") else "no affiliate line: not a partner"),
       (disc in s and s.index(disc) < s.index('id="rules"')) if f.get("affiliate_url") else disc not in s)

    # the other products: a figure only beside that product's own source
    prod = section(s, "products")
    cp = f["compare_product"]["key"]
    shown, held, waits = 0, 0, []
    for pk, meta in ((f.get("calc") or {}).get("products") or {}).items():
        label = html.escape(T.data(meta.get("label") or pk)).replace('"', "&quot;")
        if pk == cp:
            ok(f"{page}: the compare product ({pk}) isn't repeated among the other products",
               f'<div class="r sec">{label}</div>' not in prod)
            continue
        vals = (f.get("products") or {}).get(pk) or {}
        for x, lab, unit in gen_compare.PRODUCT_FIELDS:
            v, c = vals.get(x), gen_compare.cite(f, x, pk, fallback=False)
            if x in vals and v is None and c:          # a rule the firm gives for its other products only
                waits.append((label, x, K_.J[lab], c))
                continue
            if not isinstance(v, (int, float, str)) or isinstance(v, bool) or v == "":
                continue
            if c:
                shown += 1
                val = html.escape(T.data(v)) if isinstance(v, str) else f"{v}{unit}"
                ok(f"{page}: {pk} {x} = {val}, beside the source recorded for {pk} (read {', '.join(c['o'])})",
                   re.search(re.escape(f'<span class="l">{K_.J[lab]}</span><span class="v">{val}</span></div><div class="pv">Computed from {html.escape(f["name"])} {label} rules as published on ') + ".*?" + re.escape(html.escape(c["c"]).replace("&#x27;", "'")), prod) is not None)
            else:
                held += 1
    if held:
        ok(f"{page}: {held} figure(s) with no source for their product held, none shown", prod.count(T("firm.products.held")) == held)
    # a product's own rows: from its name to the next one's
    own = lambda label: prod.partition(f'<div class="r sec">{label}</div>')[2].partition('<div class="r sec">')[0]   # noqa: E731
    for label, x, lab, c in waits:
        ok(f"{page}: {html.unescape(label)}: {lab} is pending, with where troid looked and when, and no figure",
           own(label).count(f'<span class="l">{lab}</span>') == 1
           and f'<span class="l">{lab}</span><span class="v">{K_.P}</span></div><div class="pv">Not stated for this product in {f["name"]}\'s documents, read {" and ".join(c["o"])}: {c["c"]}.</div></div>'
               in html.unescape(own(label)), own(label)[-600:])
    ok(f"{page}: a pending rule in the product rows for each one recorded so ({len(waits)}), and nowhere else", prod.count(K_.P) == len(waits), prod.count(K_.P))
    if k == "bitfunded":
        ok("firms/bitfunded: the Instant's split is held, though the firm-wide split has a source (80%, not the Instant's 60%)",
           re.search(r'Instant</div>.*?<span class="l">' + re.escape(K_.J["row_split"]) + r'</span><span class="v"><span class="pend">', prod, re.S) is not None)
        # Flex, written out from the home page's Flex tab (read 2026-12-29), not read from firms.json
        flex = {label: [words(x) for x in re.findall(r'<div class="rt"><span class="l">.*?</span><span class="v">.*?</span></div>', own(label))] for label in ("Flex · S1", "Flex · S2", "Funded · after Flex")}
        ok("firms/bitfunded: Flex's stages and its funded account, row for row: its own limits, and pending where no document names it",
           flex == {"Flex · S1": ["daily loss4%", "max loss4%", "target4%", "min days0", "leverage cap5×", "refundpending"], "Flex · S2": ["daily loss4%", "max loss4%", "target8%", "min days0", "leverage cap5×"],
                    "Funded · after Flex": ["daily loss4%", "max loss4%", "leverage cap5×", "profit splitpending"]}, flex)

    # the funded stage, the rules no compare row holds, the countries, the conflicts, the changes
    more = section(s, "more")
    rl = boxes(more)
    ok(f"{page}: each rule in sentences is a box with its name, its text and its source line ({len(rl)})", len(rl) == more.count('class="r rl"'), list(rl))
    for x, lab, sid in (("trader_stage_rule", "trader_stage", "funded-stage"), ("concentration_limit", "margin", "margin-limit"), ("max_leverage", "leverage", "leverage"), ("hold_counted", "hold", "hold-limit"), ("opposite_positions", "opposite", "opposite-positions"), ("payouts_note", "payouts", "payouts"), ("payout_review", "review", "payout-review"), ("kyc", "kyc", "identity-checks"), ("earlier_challenges", "earlier", "earlier-challenges"), ("prohibited_strategies", "prohibited", "banned-strategies")):
        c, got = gen_compare.cite(f, x), rl.get(sid)
        if not (c and isinstance(f.get(x), str)):                       # a firm's leverage in one figure has its own row in the compare's column
            ok(f"{page}: no {lab} row: none recorded in sentences with a source", got is None and T("firm.more." + lab) not in [b[0] for b in rl.values()])
            continue
        firmwide = f["provenance"]["fields"][x].get("scope") == "firm"
        ok(f"{page}: {lab}: firms.json's own words, every one and in order, with its source and read date" + (", for the whole firm: no product in the line" if firmwide else ""),
           bool(got) and got[0] == T("firm.more." + lab) and words(got[1]) == f[x] and got[3].startswith(f"Computed from {f['name']} " + ("" if firmwide else T.data(f["compare_product"]["label"]) + " ") + "rules as published on ")
           and html.unescape(c["c"]) in got[3] and all(d in got[3] for d in c["o"]), got)
        long = len(f[x]) > 200 and len(gen_compare.rule_items(f[x])) > 1
        ok(f"{page}: {lab}: " + ("a list, a sentence to a line" if long else "short: one paragraph"), bool(got) and got[1].startswith("<ul><li>" if long else "<p>"), got and got[1][:80])
    # every row, by its label and in this order: a row lost, moved or mislabelled shows here. Written out, not read from en.json
    want = {"bitfunded": ["Funded stage", "Margin limit", "How the hold limit is counted", "Payouts", "Payout review", "Identity checks", "Challenges bought earlier", "Banned strategies", "Countries"],
            "brightfunded": ["Funded stage", "Banned strategies", "Countries"],
            "crypto_fund_trader": ["Funded stage", "Leverage by platform and account size", "Opposite positions"]}.get(k, [])
    labels = [b[0] for b in rl.values()]
    ok(f"{page}: the rules no compare row holds, in order: {', '.join(want) or 'none'}", labels == want, labels)
    if k == "brightfunded":      # written out: its Terms list five of them and its help centre Pakistan too (read 2026-12-29)
        ok("firms/brightfunded: the countries, Pakistan among them, with both documents named, for the whole firm",
           words(rl["countries"][1]) == "excluded: CU, IR, KP, PK, SY, VN" and rl["countries"][3].startswith("Computed from BrightFunded rules as published on ")
           and "Terms and Conditions s.2: restricted jurisdictions; help centre: 'What countries are restricted at BrightFunded?' (which adds Pakistan)" in rl["countries"][3], rl["countries"])
    if k == "bitfunded":
        ok("firms/bitfunded: the hold limit is counted in exact hours, as its FAQ says", words(rl["hold-limit"][1]) == "in exact hours")
        # one product's payouts under that product's name: Instant's never read as the 2-Step's, or the other way round
        ok("firms/bitfunded: payouts: what the 2-Step, 1-Step and Express get, what Instant gets, and what troid applies to Flex, each under its own name",
           [(lead, len(parts)) for lead, parts in gen_compare.rule_items(f["payouts_note"])[:3]] == [("2-Step, 1-Step and Express:", 2), ("Instant:", 2), ("Flex:", 2)]
           and "<li>Flex: <ul><li>at most 2 per 30 days on one challenge and 5 across challenges;</li>" in rl["payouts"][1] and "limits name no product, so troid applies them to Flex).</li></ul></li>" in rl["payouts"][1]
           and "<li>Instant: <ul><li>one a month from the start " in rl["payouts"][1] and "<li>the first at any time with no minimum profit, 5% profit required from the second payout onward.</li></ul></li>" in rl["payouts"][1], rl["payouts"][1][:600])
        # the margin limit's steps: written out from the firm's page (Restricted Trading Practices s.2, read 2026-12-28), and held to firms.json at every whole percent
        st = rl["margin-limit"][2]
        head = [words(x) for x in re.findall(r'<th scope="col">(.*?)</th>', st)]
        steps = [[words(x) for x in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", tr)] for tr in re.findall(r"<tr>(.*?)</tr>", st.partition("<tbody>")[2], re.S)]
        ok("firms/bitfunded: the margin limit's steps, range by range, as the firm lists them for the 2-Step & 1-Step and for Instant",
           head == ["margin in use", "1-Step and 2-Step", "Instant"] and steps == [["55–64%", "none listed", "50%"], ["65–74%", "50%", "55%"], ["75–89%", "60%", "60%"], ["90–95%", "65%", "65%"], ["96–100%", "70%", "70%"]], (head, steps))
        lad = f["concentration_penalty_ladder"]
        shows = lambda m, col: next((r[col] for r in steps if int(r[0].split("–")[0]) <= m <= int(r[0].split("–")[1][:-1])), "none listed")   # noqa: E731
        ok("firms/bitfunded: at every whole percent each product's column shows the step firms.json records for it",
           all(shows(m, col) == next((f"{p}%" for a, p in reversed(lad[pk]) if m >= a), "none listed") for m in range(101) for pk, col in (("1step", 1), ("2step_s1", 1), ("2step_s2", 1), ("instant", 2))))
        ok("firms/bitfunded: the products with no steps recorded are named, and given none",
           "No steps recorded for Flex, Express, Funded after 1-Step, Funded after Express, Funded after 2-Step and Funded after Flex: ask Bitfunded which apply." in words(st)
           and not [p for p in ("flex_s1", "flex_s2", "express", "trader_1step", "trader_express", "trader_2step", "trader_flex") if isinstance(lad.get(p), list)], words(st))
        ok("firms/bitfunded: none of them is credited to one product", "Computed from Bitfunded rules as published on" in more and not re.search(r"Computed from Bitfunded (?!rules)", more))
        ok("firms/bitfunded: Instant's one-pair rule is in the consistency row, not pending, read 2026-12-28",
           re.search(r'<span class="l">' + re.escape(K_.J["row_consistency_rule"]) + r'</span><span class="v">None on the 1-Step\. On Instant, no single pair can make up 60% or more of net profit in a payout period[^<]*</span></div><div class="pv">[^<]*2026-12-28', s) is not None)
        ok("firms/bitfunded: a clause that depends on another isn't cut from it", "<li>but " not in s and "<li>its " not in s)
    if not isinstance(f.get("concentration_penalty_ladder"), dict):
        ok(f"{page}: no steps of a margin limit: none recorded", 'class="steps"' not in s)
    # "On this page": every section and every rule in sentences, once, in the page's order, by its own heading; under the
    # affiliate disclosure and link, above the rules
    toc = re.search(r'<div class="toc" role="navigation" aria-labelledby="toc-h">(.*?)</div>', s, re.S)
    links = re.findall(r'<a href="#([a-z-]+)">(.*?)</a>', toc[1]) if toc else []
    parts = re.findall(r'<(?:section class="fr"|div class="r rl") id="([a-z-]+)">\s*<h[23]>(.*?)</h[23]>', s, re.S)
    ok(f"{page}: \"On this page\" links its {len(parts)} parts, in order, each by its own heading",
       len(links) > 3 and [(i, words(t)) for i, t in links] == [(i, words(t)) for i, t in parts] and all(s.count(f' id="{i}"') == 1 for i, _ in links),
       ([i for i, _ in links], [i for i, _ in parts]))
    ok(f"{page}: that list sits above the rules, under the disclosure and troid's link",
       bool(toc) and (not f.get("affiliate_url") or s.index(FT(f"{page}.disclosure")) < toc.start()) and ('id="affl"' not in s or s.index('id="affl"') < toc.start()) and toc.start() < s.index('<section class="fr" id="rules">'))
    ok(f"{page}: the opening line doesn't claim to be everything troid holds", "Every rule" not in s and "The rules troid has recorded for " + html.escape(f["name"]) in s)
    cf = f.get("_conflicts_found") or []
    if cf:
        con = section(s, "conflicts")
        ok(f"{page}: its {len(cf)} conflicts under their own heading, each with what troid shows",
           f"<h2>{T('compare.conflicts.h', firm=html.escape(f['name']), n=len(cf))}</h2>" in con and con.count("<li>") == len(cf))
        lis = re.findall(r"<li>(.*?)</li>", con, re.S)
        lines = [(words(re.search(r"<strong>(.*?)</strong>", li, re.S)[1]), [words(x) for x in re.findall(r'<span class="sd">(.*?</b>)</span>', li, re.S)], words(re.search(r'<span class="sh">(.*?)</span>', li, re.S)[1])) for li in lis]
        ok(f"{page}: each conflict is its topic, a line for each document with what it says, then what troid shows",
           [(t, len(sd), sh) for t, sd, sh in lines] == [(c["topic"], len(c["sides"]), T("compare.conflicts.troid", what=c["troid"])) for c in cf]
           and all(x.startswith(sd["doc"] + " (") and x.endswith("): " + sd["says"]) for (_, sds, _), c in zip(lines, cf) for x, sd in zip(sds, c["sides"])), lines)
        if f.get("reference"):
            ok("troid's compare carries the same conflicts for its reference firm, line for line", all(f"<li>{li}</li>" in COMPARE for li in lis))
        if k == "bitfunded":      # the one logged on 2026-12-28, whole: a side lost, or troid showing the looser figure, reads wrong here
            pay = [html.unescape(re.sub(r"<[^>]+>", "", li)) for li in re.findall(r"<li>(.*?)</li>", con, re.S) if "How often Instant Funding pays out" in li]
            ok("firms/bitfunded: how often Instant pays out: the FAQ's one a month, the help centre's two in 30 days, and troid's one a month, the stricter",
               len(pay) == 1 and all(w in pay[0] for w in ("'one payout a month from the start'", "'a maximum of two (2) payouts every 30 days using same Challenge', with no exception for Instant", "one a month: the stricter", "ask Bitfunded")), pay)
        if k == "brightfunded":      # the one logged on 2026-12-29, whole, as above
            pk = [words(li) for li in lis if "Pakistan" in li]
            ok("firms/brightfunded: Pakistan: not in the Terms' list, in the help centre's, who may go on trading said, and troid shows it as excluded, the stricter",
               len(pk) == 1 and all(w in pk[0] for w in ("not listed. It bars Cuba, Iran, North Korea, Syria and Vietnam", "'currently not permitted to purchase Challenges or register with BrightFunded'",
                                                         "'Traders from Pakistan who already have an active account may continue trading'", "troid shows Pakistan as excluded: the stricter")), pk)
    else:
        ok(f"{page}: no conflicts logged, no conflicts section", 'id="conflicts"' not in s)
    ch = section(s, "changes")
    rc = f.get("rule_changes") or []
    log = [(d, words(t)) for d, t in re.findall(r'<li class="e"><span class="d">(.*?)</span> <div class="tx">(.*?)</div></li>', ch, re.S)]
    newest = sorted(rc, key=lambda c: c["date"], reverse=True)
    ok(f"{page}: every rule change troid logged ({len(rc)}), newest first, each with its date and every word of it",
       log == [(c["date"], re.sub(r"\s+", " ", c["found"]).strip()) for c in newest] if rc else T("firm.changes.none") in ch, [d for d, _ in log])
    earlier = [c for c in newest if c["date"] != newest[0]["date"]]
    fold = re.search(r'<details class="older"><summary>(.*?)</summary>(.*?)</details>', ch, re.S)
    ok(f"{page}: " + (f"the latest day's entries open, the {len(earlier)} before it folded under their count" if earlier else "one day's entries: nothing folded"),
       bool(fold) and fold[1] == T("firm.changes.earlier", n=len(earlier)) and fold[2].count('<li class="e">') == len(earlier) and newest[0]["date"] not in re.findall(r'<span class="d">(.*?)</span>', fold[2])
       if earlier else fold is None)
    if k == "bitfunded":
        ok("firms/bitfunded: the log says which breach disqualifies by itself, and that any other one may",
           "only a breach of the daily or maximum loss disqualifies an account automatically, and for any other breach Bitfunded may (7.3)" in words(ch) and "the margin limit counts every open position together, not one trade or correlated trades" in words(ch), ch[:300])

    # the claim check, and troid's compare linking the page
    found = claim_check.e1_page(page, claim_check.allow_list())
    ok(f"{page}: claim_check finds nothing (every figure with its tier and source)", not found, found)
    ok(f"{page}: troid's compare links {f['name']}'s name to it", f'<a href="/{page}" style="color:inherit">{html.escape(f["name"])}</a>' in COMPARE)

print(f"\n{n - len(fails)} of {n} checks passed" + (f"; FAILED: {fails}" if fails else ""))
sys.exit(1 if fails else 0)
