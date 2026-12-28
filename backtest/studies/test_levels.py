#!/usr/bin/env python3
"""levels.py's tests. Each definition on bars drawn by hand; then, on the 20 stored series: RESULTS.md's trades made again
from the engine, no level changed by a later bar, and every level right by the bars it names.

  python backtest/studies/test_levels.py
Reads files only.
"""
from __future__ import annotations

import contextlib
import glob
import io
import math
import os
import random
import sys
from multiprocessing import Pool
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import levels as L  # noqa: E402

R = {}                                                         # the research's own load(), sim() and stat()
exec((HERE / "sweep_test.py").read_text().split("random.seed(1)")[0], R)
FILES = [f for f in sorted(glob.glob(str(HERE.parent / "data" / "*USDT_4h.csv"))) if "PAXG" not in f]
TESTS = ["hunt: prior day", "hunt: prior week", "hunt: equal highs/lows", "bounce off support/resistance",
         "break of support/resistance"]
fails, n = [], 0


def ok(name, cond, info=""):
    global n
    n += 1
    print(("ok   " if cond else "FAIL ") + name + ("" if cond else f"  {str(info)[:600]}"))
    if not cond:
        fails.append(name)


# ---- bars drawn by hand -----------------------------------------------------------------------------------------------
MON = 1704067200                                               # Monday 1 January 2024, 00:00 UTC


def flat(count, p=100.0, spikes=None):
    """Bars that go nowhere, 1 wide, so ATR is exactly 1.0 fourteen bars after the last spike. spikes: {bar: price}, a wick
    to that price: a swing, and nothing else is one."""
    s = spikes or {}
    return [(p, max(p + 0.5, s.get(k, p)), min(p - 0.5, s.get(k, p)), p) for k in range(count)]


def leg(*prices, step=1.0):
    """Straight legs from price to price, `step` a bar."""
    out, p = [], prices[0]
    for q in prices[1:]:
        while p != q:
            c = p + math.copysign(min(step, abs(q - p)), q - p)
            out.append((p, max(p, c) + 0.1, min(p, c) - 0.1, c))
            p = c
    return out


def at(k):
    return MON + k * L.BAR


def run(rows, **kw):
    e, did = L.Engine(**kw), []
    for k, x in enumerate(rows):
        did += e.add((at(k), *x))
    return e, did


def view(rows):
    return run(rows)[0].levels()


def last(rows, *events):
    """What the last bar did."""
    return [x for x in run(rows)[1] if x["t"] == at(len(rows) - 1) and (not events or x["event"] in events)]


def pick(v, *kinds):
    return [x for x in v["levels"] if x["kind"] in kinds]


def mirrored(rows, about=300.0):
    return [(about - o, about - lo, about - h, about - c) for o, h, lo, c in rows]


def refused(f):
    try:
        f()
        return None
    except ValueError as x:
        return str(x)


def by_hand():
    zone = ("support", "resistance", "zone")
    # swings
    e, _ = run(flat(10, spikes={3: 104.0}))
    early, _ = run(flat(6, spikes={3: 104.0}))
    ok("a swing high is known 3 bars later, not before", early.last_high is None and e.last_high == (3, 104.0),
       (early.last_high, e.last_high))
    ok("a swing low the same, and a tie within the 3 bars is no swing",
       run(flat(10, spikes={3: 96.0}))[0].last_low == (3, 96.0)
       and run(flat(12, spikes={3: 104.0, 6: 104.0}))[0].last_high is None
       and run(flat(12, spikes={3: 104.0, 7: 104.0}))[0].last_high == (7, 104.0))
    # ATR: true ranges 1..14, one of them a gap
    rows, p = [(100.0, 100.5, 99.5, 100.0)], 100.0
    for k in range(1, 15):
        rows.append((p, p + k, p, p) if k != 14 else (p + 13.0, p + 14.0, p + 13.0, p + 13.5))
    ok("ATR is the mean of the last 14 true ranges, gaps in it, from the 15th bar",
       run(rows[:-1])[0].levels()["atr"] is None and abs(view(rows)["atr"] - 7.5) < 1e-12, view(rows)["atr"])

    # support, resistance
    three = {20: 104.0, 25: 104.25, 30: 104.5}
    v = view(flat(60, spikes=three))
    z = pick(v, *zone)
    ok("resistance: 3 swings within 0.5 ATR above price, with the 3 bars that made it", v["atr"] == 1.0 and len(z) == 1
       and (z[0]["kind"], z[0]["lo"], z[0]["hi"], z[0]["bars"]) == ("resistance", 104.0, 104.5, [at(20), at(25), at(30)]), z)
    ok("two swings are no zone, nor three spread over more than 0.5 ATR",
       not pick(view(flat(60, spikes={20: 104.0, 25: 104.25})), *zone)
       and not pick(view(flat(60, spikes={**three, 30: 104.51})), *zone))
    s = pick(view(flat(60, spikes={20: 96.0, 25: 95.75, 30: 95.5})), *zone)
    ok("support: the same below price", len(s) == 1 and (s[0]["kind"], s[0]["lo"], s[0]["hi"]) == ("support", 95.5, 96.0), s)
    flip = lambda *more: pick(view(flat(40, spikes={20: 104.0, 25: 104.25, **{30: x for x in more}}) + leg(  # noqa: E731
        100.0, 108.0) + flat(30, 108.0, {10: 104.5})), "support")
    ok("a zone holds swing highs and lows alike", [len(x["bars"]) for x in flip()] == [3], flip())
    first = lambda *p: [(x["lo"], x["hi"], len(x["bars"])) for x in pick(view(flat(  # noqa: E731
        70, spikes={20 + 5 * k: x for k, x in enumerate(p)})), *zone)]
    ok("of zones that share swings, the one with most is drawn; then the narrower; then the one touched last",
       (first(104.0, 104.25, 104.5, 104.625, 104.75), first(104.0, 104.375, 104.5, 104.625), first(104.0, 104.25, 104.5, 104.75),
        first(104.75, 104.5, 104.25, 104.0))
       == ([(104.25, 104.75, 4)], [(104.375, 104.625, 3)], [(104.25, 104.75, 3)], [(104.0, 104.5, 3)]),
       (first(104.0, 104.25, 104.5, 104.625, 104.75), first(104.0, 104.375, 104.5, 104.625)))
    ok("a swing leaves the zone after 180 bars", len(pick(view(flat(200, spikes=three)), *zone)) == 1
       and not pick(view(flat(201, spikes=three)), *zone))
    up = flat(40, spikes=three) + [(100.0, 105.0, 99.5, 104.6)]
    ok("price just past a zone has not changed its role: neither support nor resistance",
       [x["kind"] for x in pick(view(up), *zone)] == ["zone"]
       and [x["kind"] for x in pick(view(flat(40, spikes=three) + [(100.0, 105.0, 99.5, 104.25)]), *zone)] == ["zone"])
    e, did = run(up[:-1] + [(100.0, 107.0, 99.5, 106.0)] + flat(20, 106.0))
    z = pick(e.levels(), *zone)
    ok("role change: a close more than 0.25 ATR beyond turns resistance into support, from that bar", len(z) == 1
       and (z[0]["kind"], z[0]["was"], z[0]["changed"]) == ("support", "resistance", at(40)), z)
    ok("a close beyond two swings is no change of role: there was no zone yet; beyond three it is",
       ([x["was"] for x in flip()], [x["changed"] for x in flip()], [x["was"] for x in flip(104.125)]) == ([None], [None], ["resistance"]),
       (flip(), flip(104.125)))
    late = pick(view(flat(40, spikes={20: 104.0, 25: 104.25}) + [(100.0, 104.7, 99.9, 104.65)] + [(104.65, 104.75, 104.55, 104.65)] * 3
                     + [(104.65, 108.1, 104.5, 108.0)] + flat(10, 108.0)), "support")
    ok("nor is one at the bar that makes the third swing, which nobody knows of for 3 bars", [(x["bars"][2], x["was"]) for x in late]
       == [(at(44), None)], late)
    edge = lambda more: run(flat(40, spikes=three) + [(100.0, 107.0, 99.5, 104.5 + 0.25 * e.atrs[40] + more)])  # noqa: E731
    ok("a close exactly 0.25 ATR beyond is not further than 0.25 ATR: no break, no change of role",
       not [x for x in edge(0.0)[1] if x["event"] == "break"] and [x["kind"] for x in pick(edge(0.0)[0].levels(), *zone)] == ["zone"]
       and [x["turned"] for x in edge(1e-9)[1] if x["event"] == "break"] == [True])
    b = [x for x in did if x["event"] == "break"]
    ok("that bar's break: its zone, its side, its stop 0.5 ATR past the far side", len(b) == 1 and b[0]["turned"]
       and (b[0]["name"], b[0]["direction"], b[0]["lo"], b[0]["hi"], b[0]["t"]) == ("support", 1, 104.0, 104.5, at(40))
       and b[0]["stop"] == 104.0 - 0.5 * e.atrs[40], b)
    dip = flat(20, 106.0) + [(106.0, 106.5, 104.0, 104.25), (104.25, 106.5, 104.0, 106.0)]
    _, did = run(flat(40, spikes=three) + [(100.0, 107.0, 99.5, 106.0)] + dip)
    ok("a dip into support and back out is a break as tested, but turns nothing",
       [(x["event"], x["turned"], x["t"]) for x in did if x["event"] != "hunt"][-1] == ("break", False, at(62)), did)
    e, did = run(flat(40, spikes=three) + [(100.0, 104.25, 99.5, 100.0)])
    ok("a bounce: into the zone and closed back out, the stop 0.5 ATR past the far side", [
        (x["event"], x["name"], x["direction"], x["stop"]) for x in did if x["event"] == "bounce"][-1:]
       == [("bounce", "resistance", -1, 104.5 + 0.5 * e.atrs[-1])], did)

    # liquidity: 18 bars are Monday to Wednesday; bar 18 opens Thursday
    day = flat(18, spikes={14: 103.0, 16: 97.0})
    q = {x["name"]: x for x in pick(view(day), "liquidity")}
    ok("at a day's last close the prior day is the day just ended: its high and low, and the bars that made them",
       (q["prior day high"]["price"], q["prior day high"]["bars"]) == (103.0, [at(14)])
       and (q["prior day low"]["price"], q["prior day low"]["bars"]) == (97.0, [at(16)]) and "prior week high" not in q, q)
    e, h = run(day + [(100.0, 103.4, 99.5, 101.0)])[0], last(day + [(100.0, 103.4, 99.5, 101.0)], "hunt")
    ok("a hunt: through the prior day's high and closed back inside, the stop 0.1 ATR past the wick",
       [(x["name"], x["direction"], x["price"], x["bars"], x["stop"]) for x in h]
       == [("prior day high", -1, 103.0, [at(14)], 103.4 + 0.1 * e.atrs[-1])], h)
    ok("and that high is marked taken by that bar", {x["name"]: x["taken"] for x in pick(e.levels(), "liquidity")}
       == {"prior day high": at(18), "prior day low": None}, e.levels())
    no = [(100.0, 103.4, 96.8, 101.0), (103.2, 103.4, 99.5, 101.0), (100.0, 103.4, 99.5, 103.1), (100.0, 103.0, 99.5, 101.0)]
    ok("no hunt when both sides were taken, the open was past it, the close stayed past it, or price only touched it",
       not any(last(day + [x]) for x in no), [last(day + [x]) for x in no])
    week = flat(42, spikes={5: 108.0, 9: 92.0})
    q = {x["name"]: x for x in pick(view(week + flat(3)), "liquidity")}
    ok("the prior week runs Monday to Sunday, UTC", (q["prior week high"]["bars"], q["prior week low"]["bars"], q["prior week high"][
        "price"], q["prior week low"]["price"]) == ([at(5)], [at(9)], 108.0, 92.0)
       and "prior week high" not in {x["name"] for x in pick(view(week[:41]), "liquidity")}, q)
    h = last(week + flat(3) + [(100.0, 100.5, 91.0, 99.0)])
    ok("a hunt of the prior week's low", ("prior week low", 1, 92.0) in [(x["name"], x["direction"], x["price"]) for x in h], h)
    part = [(at(k + 3), *x) for k, x in enumerate(flat(40, spikes={2: 109.0}))]
    e = L.Engine()
    for x in part:
        e.add(x)
    ok("a day or week seen only in part has no high or low", e.prior_week is None and "prior week high" not in {
        x["name"] for x in pick(e.levels(), "liquidity")})

    eq = flat(60, spikes={20: 104.25, 30: 104.0})
    q = [x for x in pick(view(eq), "liquidity") if "equal" in x["name"]]
    ok("equal highs: 2 unbroken swings within 0.25 ATR, the level at the outer one",
       [(x["name"], x["side"], x["price"], x["bars"]) for x in q] == [("equal highs", "high", 104.25, [at(20), at(30)])], q)
    gone = [flat(60, spikes={20: 104.26, 30: 104.0}), flat(60, spikes={20: 104.25, 30: 104.0, 40: 110.0}),
            flat(141, spikes={20: 104.25, 30: 104.0}), flat(60, spikes={20: 104.0, 30: 104.25})]
    ok("none when they are further apart, when a later bar traded through one (the second high itself, if higher), or when one is"
       " 120 bars old",
       not any("equal" in x["name"] for r in gone for x in pick(view(r), "liquidity"))
       and any("equal" in x["name"] for x in pick(view(gone[2][:140]), "liquidity")))
    q = pick(view(flat(80, spikes={20: 107.125, 25: 107.0, 30: 104.75, 35: 104.5, 40: 104.25, 45: 104.0})), "liquidity")
    ok("a swing belongs to one level", [(x["price"], len(x["bars"])) for x in q if x["name"] == "equal highs"]
       == [(104.25, 3), (107.125, 2)], q)
    h = last(eq + [(100.0, 104.5, 99.5, 101.0)], "hunt")
    ok("a hunt of equal highs", [(x["name"], x["direction"], x["price"], x["bars"]) for x in h if "equal" in x["name"]]
       == [("equal highs", -1, 104.25, [at(20), at(30)])], h)
    low = [x for x in pick(view(mirrored(eq)), "liquidity") if "equal" in x["name"]]
    ok("equal lows are the mirror of equal highs", [(x["name"], x["side"], x["price"]) for x in low] == [("equal lows", "low", 195.75)], low)

    # BTC and ETH
    btc = run(flat(200, spikes={170: 101.0}))[0]                 # bar 170 trades through the flat day before it
    ok("(BTC hunted its prior day's high once, at bar 170)", btc.hunts["prior day high"] == [at(170)], btc.hunts)
    hunt = lambda k, name="prior day high": dict(t=at(k), name=name)  # noqa: E731
    quiet = run(flat(200))[0]
    say = lambda k, a, b, **kw: L.shared(hunt(k, **kw), a, b)["shared"]  # noqa: E731
    ok("BTC and ETH: both, one or neither, in the same bar or the 3 before it",
       (say(170, btc, btc), say(170, btc, quiet), say(173, quiet, btc), say(174, btc, btc), say(169, btc, btc))
       == ("both", "one", "one", "neither", "neither"))
    ok("only a hunt of the matching level counts, and it names the bar", say(170, btc, btc, name="prior day low") == "neither"
       and L.shared(hunt(172), btc, quiet) == dict(BTC=at(170), ETH=False, shared="one"))
    ok("no answer where their bars don't reach", say(201, btc, btc) is None and say(125, btc, btc) is None
       and say(126, btc, btc) == "neither")

    # Fibonacci
    f = pick(view(flat(60, spikes={20: 90.0, 30: 110.0})), "fibonacci")
    ok("Fibonacci back from the later swing: 0.382, 0.5, 0.618, 0.786 of the way, with its two bars",
       [(x["name"], round(x["price"], 9), x["leg"], x["bars"]) for x in f]
       == [("0.382", 102.36, "up", [at(20), at(30)]), ("0.5", 100.0, "up", [at(20), at(30)]),
           ("0.618", 97.64, "up", [at(20), at(30)]), ("0.786", 94.28, "up", [at(20), at(30)])], f)
    f = pick(view(flat(60, spikes={20: 110.0, 30: 90.0})), "fibonacci")
    ok("a down leg retraces up", [(round(x["price"], 9), x["leg"]) for x in f] == [(97.64, "down"), (100.0, "down"), (102.36, "down"),
                                                                                   (105.72, "down")], f)
    ok("none before both swings are known", not pick(view(flat(33, spikes={20: 90.0, 30: 110.0})), "fibonacci"))

    # order blocks: a swing high at 104, a pullback, its last bearish candle, then a close above 104
    base = flat(40, spikes={30: 104.0})
    back = [(100.0, 100.5, 99.5, 100.25), (100.25, 100.75, 98.5, 99.0), (99.0, 102.5, 98.75, 102.0)]
    v = view(base + back + [(102.0, 105.0, 101.5, 104.5)])
    o = pick(v, "order block")
    ok("order block: the last opposite candle before the close beyond the previous swing, high to low",
       [(x["name"], x["lo"], x["hi"], x["bars"]) for x in o] == [("bullish", 98.5, 100.75, [at(30), at(41), at(43)])], o)
    ok("none without that close: a wick through the swing is not enough",
       not pick(view(base + back + [(102.0, 105.0, 101.5, 103.9)]), "order block"))
    seq = base + back + [(102.0, 105.0, 101.5, 104.5)]
    ok("a wick through it leaves it, a close through it cancels it",
       len(pick(view(seq + [(104.5, 104.6, 98.0, 98.5)]), "order block")) == 1
       and not pick(view(seq + [(104.5, 104.6, 98.0, 98.4)]), "order block"))
    o = pick(view(mirrored(seq)), "order block")
    ok("a bearish one is the mirror", [(x["name"], x["lo"], x["hi"]) for x in o] == [("bearish", 199.25, 201.5)], o)
    ok("only the first close beyond a swing makes one", [x["bars"] for x in pick(view(seq + [(104.5, 104.75, 104.0, 104.25), (
        104.25, 106.0, 104.0, 105.5)]), "order block")] == [[at(30), at(41), at(43)]])
    ok("it stands 180 bars", len(pick(view(seq + flat(177, 104.5)), "order block")) == 1
       and not pick(view(seq + flat(178, 104.5)), "order block"))
    o = pick(view(flat(29) + [(100.0, 100.5, 98.0, 99.0)] + flat(10, spikes={0: 104.0}) + [(100.0, 105.0, 99.5, 104.5)]), "order block")
    ok("the last opposite candle, before the swing if there has been none since", [(x["lo"], x["bars"]) for x in o]
       == [(98.0, [at(30), at(29), at(40)])], o)
    ok("none if a bar has closed through it before price closes beyond the swing", not pick(view(base + back[:2] + [(98.0, 98.5, 97.5, 98.25), (
        98.25, 105.0, 98.0, 104.5)]), "order block") and pick(view(base + back[:2] + [(98.0, 98.75, 97.5, 98.5), (
            98.5, 105.0, 98.0, 104.5)]), "order block"))

    # Elliott: down to 100, then 1 up to 110, 2 to 105, 3 to 125, 4 to 115, 5 under way
    head = leg(120.0, 100.0)
    count = lambda *p: pick(view(head + leg(100.0, *p)), "elliott")  # noqa: E731
    w = count(110.0, 105.0, 125.0, 115.0, 120.0)
    ok("a wave count that passes the three rules, its points on the bars' own highs and lows, wrong below wave 1's end",
       len(w) == 1 and w[0]["name"] == "wave 5 under way" and [round(x, 9) for x in w[0]["points"]] == [99.9, 110.1, 104.9, 125.1, 114.9]
       and w[0]["invalidation"] == 110.1 and w[0]["alignment"] is False, w)
    # each beside a twin that keeps the rule and is drawn, so nothing else keeps it off the chart
    ok("not drawn when wave 2 passes the start of wave 1", not count(110.0, 99.0, 125.0, 115.0, 120.0)
       and count(110.0, 101.0, 125.0, 115.0, 120.0))
    ok("not drawn when wave 3 is shorter than wave 1 with wave 5 unfinished", not count(120.0, 112.0, 131.0, 123.0, 128.0)
       and count(120.0, 112.0, 133.0, 123.0, 128.0))
    ok("not drawn when wave 4 enters wave 1", not count(110.0, 105.0, 125.0, 109.0, 120.0)
       and count(110.0, 105.0, 125.0, 111.0, 120.0))
    wick = lambda low: pick(view(head + leg(100.0, 110.0, 105.0, 125.0, 113.0) + [(113.0, 113.1, low, 113.0)] + leg(  # noqa: E731
        113.0, 120.0)), "elliott")
    ok("nor if it enters by a wick alone", not wick(110.0) and wick(110.2))
    e = run(head + leg(100.0, 110.0))[0]
    a = lambda c: run(head + leg(100.0, 110.0) + [(110.0, 110.05, 105.0, c)])[0]  # noqa: E731
    back3 = 110.1 - 3 * a(106.0).atrs[-1]
    ok("a leg has turned once price closes 3 ATR back from its extreme, not before", a(back3 + 1e-9).turns == e.turns
       and a(back3 - 1e-9).turns == e.turns + [(len(head) + 9, 110.1)], (e.turns, back3))
    e = run(head + leg(100.0, 110.0) + [(110.0, 110.05, 104.0, 108.0), (108.0, 108.05, 104.5, 104.75)] + leg(104.75, 112.75))[0]
    ok("the next leg starts from its real extreme, a wick before the turn was known", [x[1] for x in e.turns[-2:]] == [110.1, 104.0], e.turns)
    late = head + leg(100.0, 110.0, 105.0, 125.0, 115.0, 120.0)
    ok("not drawn once price has traded past the invalidation, by a wick too",
       len(pick(view(late + [(120.0, 120.1, 110.2, 119.0)]), "elliott")) == 1
       and not pick(view(late + [(120.0, 120.1, 110.0, 119.0)]), "elliott"))
    w = count(110.0, 105.0, 125.0, 115.0, 135.0, 130.0)
    ok("five waves done, wrong beyond wave 5's end", len(w) == 1 and w[0]["name"] == "five waves done"
       and w[0]["invalidation"] == 135.1, w)
    ok("not drawn when wave 3 is the shortest of the three", not count(116.0, 110.0, 125.0, 120.0, 140.0, 134.0)
       and count(116.0, 110.0, 127.0, 120.0, 140.0, 134.0))
    down = pick(view(mirrored(head + leg(100.0, 110.0, 105.0, 125.0, 115.0, 120.0))), "elliott")
    ok("a count down is the mirror", len(down) == 1 and down[0]["leg"] == "down" and abs(down[0]["invalidation"] - 189.9) < 1e-9, down)

    v = view(flat(60, spikes={20: 90.0, 30: 110.0}))
    ok("anchored VWAP and point of control say what they need", [(x["kind"], x["status"]) for x in v["levels"] if "status" in x]
       == [("anchored VWAP", "needs volume")] * 2 + [("point of control", "needs volume")])

    # targets
    mk = lambda kind, **kw: dict(kind=kind, **kw)  # noqa: E731
    lv = dict(atr=1.0, levels=[
        mk("liquidity", name="prior day high", side="high", price=101.5, taken=1), mk("liquidity", name="prior week high",
           side="high", price=102.0, taken=None), mk("liquidity", name="prior day low", side="low", price=97.0, taken=None),
        mk("resistance", lo=102.2, hi=102.6), mk("resistance", lo=104.0, hi=104.4), mk("support", lo=95.0, hi=95.5),
        mk("fibonacci", name="0.5", price=100.5), mk("order block", name="bearish", lo=101.0, hi=101.2)])
    t = L.targets(1, 100.0, 99.0, lv)
    ok("TP1 and TP2: the next two opposing levels, a level already taken left out, two within 0.25 ATR counted once",
       (t["tp1"]["price"], len(t["tp1"]["levels"]), t["tp2"]["price"], t["study"]) == (102.0, 2, 104.0, True), t)
    ok("what a target pays is the reward in R less both fees in R", abs(t["tp1"]["pays"] - (2.0 - 0.08)) < 1e-12, t["tp1"]["pays"])
    t = L.targets(-1, 100.0, 101.0, lv)
    ok("the mirror below: a zone's near edge is its high", (t["tp1"]["price"], t["tp2"]["price"]) == (97.0, 95.5), t)
    thin = lambda p: L.targets(1, 100.0, 99.0, dict(atr=1.0, levels=[mk("resistance", lo=p, hi=p)]))["study"]  # noqa: E731
    ok("no study if TP1 pays less than 1R after fees, or if there is no TP1", not thin(101.05) and thin(101.1)
       and not L.targets(1, 100.0, 99.0, dict(atr=1.0, levels=[]))["study"])
    ok("a stop on the wrong side is refused", refused(lambda: L.targets(1, 100.0, 100.5, lv)))

    # what it refuses
    b = [(at(k), *x) for k, x in enumerate(flat(5))]
    bad = {"none at all": [], "a gap": b[:3] + b[4:], "a repeat": b[:3] + b[2:], "the wrong order": b[::-1],
           "a high below the close": [(at(0), 100.0, 100.5, 99.5, 101.0)], "a zero price": [(at(0), 0.0, 1.0, 0.0, 1.0)],
           "a bar off the 4-hour grid": [(at(0) + 60, 100.0, 101.0, 99.0, 100.0)]}
    for k, price in enumerate(("open", "high", "low", "close")):  # nan compares false, so one test of the four can miss it
        for what in ("nan", "inf"):
            q = [100.0, 100.5, 99.5, 100.0]
            q[k] = float(what)
            bad[f"{what} {price}"] = [(at(0), *q)]
    ok("bad bars are refused, not patched: " + ", ".join(bad), all(refused(lambda x=x: L.levels(x)) for x in bad.values()))
    ok("a bar that has not closed is refused, up to its last second",
       "not closed" in (refused(lambda: L.levels(b, clock=lambda: at(5) - 1)) or "") and L.levels(b, clock=lambda: at(5))["t"] == at(4))


# ---- the stored bars --------------------------------------------------------------------------------------------------
def test_of(e):
    if e["event"] == "hunt":
        return TESTS[["prior day", "prior week", "equal"].index(e["name"].rsplit(" ", 1)[0])]
    return TESTS[3 if e["event"] == "bounce" else 4]


def right(v, b, k, i_of):
    """Every level of this view checked against the bars it names and nothing after bar k. The first fault, or None."""
    H, Lo, C, atr = (lambda j: b[j][2]), (lambda j: b[j][3]), (lambda j: b[j][4]), v["atr"]
    hi_swing = lambda j: 3 <= j <= k - 3 and all(H(j) > H(x) for x in range(j - 3, j + 4) if x != j)  # noqa: E731
    lo_swing = lambda j: 3 <= j <= k - 3 and all(Lo(j) < Lo(x) for x in range(j - 3, j + 4) if x != j)  # noqa: E731
    tr = [max(H(j), C(j - 1)) - min(Lo(j), C(j - 1)) for j in range(k - 13, k + 1)]
    if abs(sum(tr) / 14 - atr) > 1e-9 * atr or v["t"] != b[k][0] or v["close"] != C(k):
        return "atr, time or close"
    used, c, near = [], C(k), 1 + 1e-12
    every = [(H(j), j) for j in range(k - 179, k - 2) if hi_swing(j)] + [(Lo(j), j) for j in range(k - 179, k - 2) if lo_swing(j)]
    for x in v["levels"]:
        if any(i_of[t] > k for t in x["bars"]):
            return "a bar after the view", x
        js = [i_of[t] for t in x["bars"]]
        if x["kind"] in ("support", "resistance", "zone"):
            sw = sorted(s for s in every if s[1] in js and x["lo"] <= s[0] <= x["hi"])
            used += sw
            if len(sw) < 3 or len(sw) != len(js) or (sw[0][0], sw[-1][0]) != (x["lo"], x["hi"]) or x["hi"] - x["lo"] > .5 * atr * near:
                return "zone", x
            if (x["kind"] == "support" and not x["hi"] < c) or (x["kind"] == "resistance" and not x["lo"] > c):
                return "side", x
            if x["changed"]:
                m = i_of[x["changed"]]
                s = 1 if x["kind"] == "support" else -1
                a = sum(max(H(j), C(j - 1)) - min(Lo(j), C(j - 1)) for j in range(m - 13, m + 1)) / 14
                edge = x["hi"] if s > 0 else x["lo"]
                if (C(m) - edge) * s <= .25 * a / near or (C(m - 1) - edge) * s > .25 * a * 1.5 or m < js[2] + 3:
                    return "role change", x
        elif x["kind"] == "liquidity" and "prior" in x["name"]:
            unit = 86400 if "day" in x["name"] else 604800
            now = b[k][0] + 14400 - 345600 * ("week" in x["name"])       # weeks from Monday: 1970-01-05
            span = [j for j in range(max(0, k - 90), k + 1) if (b[j][0] - 345600 * ("week" in x["name"])) // unit == now // unit - 1]
            f, best = (H, max) if x["side"] == "high" else (Lo, min)
            after = [j for j in range(span[-1] + 1, k + 1) if (f(j) - x["price"]) * (1 if x["side"] == "high" else -1) > 0]
            if x["price"] != best(map(f, span)) or f(js[0]) != x["price"] or js[0] not in span or len(span) != unit // 14400:
                return "prior day or week", x
            if x["taken"] != (b[after[0]][0] if after else None):
                return "taken", x
        elif x["kind"] == "liquidity":
            f, s, sw = (H, 1, hi_swing) if x["side"] == "high" else (Lo, -1, lo_swing)
            if len(js) < 2 or x["price"] not in map(f, js) or min(js) <= k - 120 or not all(sw(j) for j in js):
                return "equal", x
            if any(abs(f(j) - x["price"]) > .25 * atr * near for j in js) or any((f(m) - f(j)) * s > 0 for j in js for m in range(j + 1, k + 1)):
                return "equal, spread or broken", x
        elif x["kind"] == "fibonacci":
            a, z = js
            up = x["leg"] == "up"
            if not (lo_swing(a) and hi_swing(z) if up else hi_swing(a) and lo_swing(z)):
                return "fibonacci swings", x
            if any(hi_swing(j) for j in range(max(js) + 1, k - 2)) or any(lo_swing(j) for j in range(max(js) + 1, k - 2)):
                return "fibonacci, not the last swings", x
            top, bottom = (H(z), Lo(a)) if up else (H(a), Lo(z))
            r = float(x["name"])
            if abs(x["price"] - (top - r * (top - bottom) if up else bottom + r * (top - bottom))) > 1e-9 * top:
                return "fibonacci price", x
        elif x["kind"] == "order block":
            swing, m, z = js
            s = 1 if x["name"] == "bullish" else -1
            p = H(swing) if s > 0 else Lo(swing)
            if not (hi_swing if s > 0 else lo_swing)(swing) or (C(z) - p) * s <= 0 or any((C(j) - p) * s > 0 for j in range(swing + 1, z)):
                return "order block, the close beyond the swing", x
            if (x["lo"], x["hi"]) != (Lo(m), H(m)) or (C(m) - b[m][1]) * s >= 0 or any((C(j) - b[j][1]) * s < 0 for j in range(m + 1, z)):
                return "order block, the last opposite candle", x
            if any((C(j) < x["lo"]) if s > 0 else (C(j) > x["hi"]) for j in range(m + 1, k + 1)):
                return "order block, closed through", x
        elif x["kind"] == "elliott":
            p, s = x["points"], 1 if x["leg"] == "up" else -1
            if p != [(H(j) if (m % 2 == 1) == (s > 0) else Lo(j)) for m, j in enumerate(js)]:
                return "elliott points", x
            for a, z, m in zip(js, js[1:], range(9)):                    # each turn is the true extreme of its leg
                f, best = (H, max) if (m % 2 == 0) == (s > 0) else (Lo, min)
                if best(map(f, range(a + 1, z + 1))) != f(z):
                    return "elliott, not the extreme", x
            w = [abs(z - a) for a, z in zip(p, p[1:])]
            if (p[2] - p[0]) * s <= 0 or (p[4] - p[1]) * s <= 0 or w[2] == min(w[0], w[2], *w[4:]):
                return "elliott rules", x
    left = sorted(s for s in every if s not in used)
    if any(left[a + 2][0] - left[a][0] <= .5 * atr / near for a in range(len(left) - 2)):
        return "a zone was missed", left
    return None


def asset(f):
    b = R["load"](f)
    # RESULTS.md: decisions from bar 200 to the last but one, one position at a time, the research's exits
    own, busy, e = {k: [] for k in TESTS}, dict.fromkeys(TESTS, 0), L.Engine(swings_from=197)
    for i, x in enumerate(b[:-1]):
        for v in e.add(x):
            k = test_of(v)
            q = R["sim"](b, i + 1, v["direction"], v["stop"]) if i >= 200 else None
            if q and i >= busy[k]:
                own[k].append((v["t"], q[0]))
                busy[k] = q[1]
    # no look-ahead: what the engine said at a bar, kept while it reads on to the end, against engines that never saw more
    rng = random.Random(f)
    cuts = sorted(rng.sample(range(300, len(b) - 1), 8))
    e, said, fault, seen, i_of = L.Engine(), {}, None, 0, {x[0]: j for j, x in enumerate(b)}
    for i, x in enumerate(b):
        did = e.add(x)
        if i in cuts:
            said[i] = (did, e.levels())
        if i >= 300 and i % 23 == 0 and not fault:
            v = e.levels()
            seen += 1
            fault = v["atr"] and right(v, b, i, i_of)
            fault = fault and (Path(f).name, x[0], fault)
    moved = []
    for i in cuts:
        fresh = L.Engine()
        for x in b[:i + 1]:
            did = fresh.add(x)
        if (did, fresh.levels()) != said[i] or L.levels(b[i - 2000 if i > 2000 else 0:i + 1])["atr"] != said[i][1]["atr"]:
            moved.append((Path(f).name, b[i][0]))
    return own, moved, fault, seen, len(cuts)


def on_stored_bars():
    with Pool(os.cpu_count()) as pool:
        got = pool.map(asset, FILES, chunksize=1)
    ok("20 assets", len(FILES) == 20, FILES)
    record = (HERE / "RESULTS.md").read_text().splitlines()
    for k in TESTS:
        T = [x for own, *_ in got for x in own[k]]
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            R["stat"](T, k)
            R["stat"]([x for x in T if x[0] < 1735689600], "   2021-2024")
            R["stat"]([x for x in T if x[0] >= 1735689600], "   2025-2026")
            print("    assets positive", sum(sum(r for _, r in own[k]) > 0 for own, *_ in got), "of", len(FILES))
        a = next(j for j, x in enumerate(record) if x.startswith(k))
        want = [record[a], *record[a + 2:a + 5]]                          # the random entries' line is not the engine's
        ok(f"RESULTS.md made again from the engine: {k}, {len(T):,} trades, both periods, assets positive",
           out.getvalue().splitlines() == want, (out.getvalue().splitlines(), want))
    ok(f"no later bar changes a level or an event: {sum(g[4] for g in got)} views across the assets, kept while the engine read to"
       " the end, equal those of engines that never saw more", not any(g[1] for g in got), [g[1] for g in got if g[1]])
    ok(f"every level is right by the bars it names, and no zone is missed, in {sum(g[3] for g in got):,} views",
       not any(g[2] for g in got), [g[2] for g in got if g[2]])


if __name__ == "__main__":
    by_hand()
    on_stored_bars()
    print(f"\n{n - len(fails)} of {n} checks passed" + (f"; FAILED: {fails}" if fails else ""))
    sys.exit(1 if fails else 0)
