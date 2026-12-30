#!/usr/bin/env python3
"""levels.py's tests. Each definition on bars drawn by hand; then, on the 20 stored series: RESULTS.md's trades made again
from the engine, no level changed by a later bar, and a second reading of every definition that says the same.

  python backtest/studies/test_levels.py
Reads files only.
"""
from __future__ import annotations

import contextlib
import glob
import io
import json
import math
import os
import random
import sys
import time
from bisect import bisect_left, bisect_right
from collections import Counter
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


DRAWN = {}                                                      # every series below, for the second reading too


def run(rows, **kw):
    e, did = L.Engine(**kw), []
    DRAWN[tuple(rows)] = None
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


def drawn(rows):
    """The leg a view's Fibonacci levels are measured on: its way, its two bars and its 0.382. The same bars upside down must
    give the same leg upside down: if not, both are returned."""
    a, b = ([(x["leg"], x["bars"], round(x["price"], 9)) for x in pick(view(r), "fibonacci")[:1]] for r in (rows, mirrored(rows)))
    return a if a == [({"up": "down", "down": "up"}[way], t, round(300.0 - p, 9)) for way, t, p in b] else (a, b)


def spiked(n=60, **k):
    """drawn() of a flat series with a few bars that trade out to a price: b20=110.0 is bar 20, to 110."""
    return drawn(flat(n, spikes={int(b[1:]): p for b, p in k.items()}))


def counted(rows):
    """The names of a view's wave counts. The same bars upside down must have the same: if not, both are returned."""
    a, b = ([x["name"] for x in pick(view(r), "elliott")] for r in (rows, mirrored(rows)))
    return a if a == b else (a, b)


def leg_down(a, z, high, low):
    return [("down", [at(a), at(z)], round(low + .382 * (high - low), 9))]


def leg_up(a, z, low, high):
    return [("up", [at(a), at(z)], round(high - .382 * (high - low), 9))]


def refused(f):
    try:
        f()
        return None
    except ValueError as x:
        return str(x)


def by_hand():
    zone = ("support", "resistance", "zone")
    # swings
    e = run(flat(10, spikes={3: 104.0}))[0]
    known = [run(flat(k + 1, spikes={3: 104.0}))[0].last_high for k in (5, 6)]
    ok("a swing high is known at the close of the third bar after it, not before", known == [None, (3, 104.0)] and e.last_high == (3, 104.0), known)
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
    first = lambda *p: [(x["lo"], x["hi"]) for x in pick(view(flat(70, spikes={20 + 5 * k: x for k, x in enumerate(p)})), *zone)]  # noqa: E731
    got = (first(104.0, 104.25, 104.5, 104.625, 104.75), first(104.0, 104.125, 104.375, 104.5625), first(104.25, 104.5, 104.75, 104.0),
           first(104.0, 104.25, 104.5, 104.75), first(104.0, 104.75, 104.25, 104.5), first(104.2, 104.4, 104.6, 104.0))
    ok("of zones that share swings, the one with most is drawn; then the narrower; then the one touched last; then the lower",
       got == ([(104.25, 104.75)], [(104.0, 104.375)], [(104.0, 104.5)], [(104.25, 104.75)], [(104.0, 104.5)], [(104.0, 104.4)]), got)
    two = pick(view(flat(70, spikes={12: 96.0, 17: 95.75, 22: 95.5, 27: 104.0, 32: 104.25, 37: 104.5})), *zone)
    ok("two zones, the lower first", [(x["kind"], x["lo"]) for x in two] == [("support", 95.5), ("resistance", 104.0)], two)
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
    d, days = L.Engine(), []
    for k, x in enumerate(flat(10)):                                    # from a day's 4th bar on: its 3 bars are no prior day
        d.add((at(k + 3), *x))
        days.append(d.prior_day is not None)
    ok("a day or week seen only in part has no high or low", days == [False] * 9 + [True] and e.prior_week is None and "prior week high" not in {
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
    r = flat(200, spikes={140: 101.0, 150: 101.0, 170: 101.5})   # two equal highs; bar 170 trades through them and the week's high
    up, down = run(r)[0], run(mirrored(r))[0]
    ok("a week's level and equal levels are matched too, on either side", all(
        [say(k, a, b, name=name) for k, a, b in ((170, x, x), (173, x, quiet), (173, y, x), (174, x, x))] == ["both", "one", "one", "neither"]
        for x, y, side in ((up, down, "high"), (down, up, "low")) for name in (f"prior week {side}", f"equal {side}s")))
    ok("no answer where their bars don't reach", say(201, btc, btc) is None and say(125, btc, btc) is None
       and say(126, btc, btc) == "neither")

    # Fibonacci
    f = pick(view(flat(60, spikes={20: 90.0, 30: 110.0})), "fibonacci")
    ok("Fibonacci back from the later end: 0.382, 0.5, 0.618, 0.786 of the way, with its two bars",
       [(x["name"], round(x["price"], 9), x["leg"], x["bars"]) for x in f]
       == [("0.382", 102.36, "up", [at(20), at(30)]), ("0.5", 100.0, "up", [at(20), at(30)]),
           ("0.618", 97.64, "up", [at(20), at(30)]), ("0.786", 94.28, "up", [at(20), at(30)])], f)
    f = pick(view(flat(60, spikes={20: 110.0, 30: 90.0})), "fibonacci")
    ok("a down leg retraces up", [(round(x["price"], 9), x["leg"]) for x in f] == [(97.64, "down"), (100.0, "down"), (102.36, "down"),
                                                                                   (105.72, "down")], f)
    ok("none before both swings are known", not pick(view(flat(33, spikes={20: 90.0, 30: 110.0})), "fibonacci"))
    f = spiked(400, b20=110.0, b30=90.0)
    ok("a leg stands at least until a newer swing, however old", f == leg_down(20, 30, 110.0, 90.0), f)
    f = spiked(b20=110.0, b30=88.0, b40=90.0)
    ok("the leg runs to the real low or high between the two swings, where the later one stopped short of it",
       f == leg_down(20, 30, 110.0, 88.0), f)
    f = spiked(b20=90.0, b30=88.0, b32=88.0, b40=110.0)
    ok("and from the real one, where price went past the first swing before the second, in no swing of its own (a tie)",
       f == leg_up(32, 40, 88.0, 110.0), f)
    f = spiked(b20=90.0, b26=114.0, b32=88.0, b34=88.0, b40=110.0)
    ok("past both, it runs from the one that came first, so it can turn round", f == leg_down(26, 34, 114.0, 88.0), f)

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
    ok("a wave count that passes the three rules, its points on the bars' own highs and lows, wrong below wave 4's end",
       len(w) == 1 and w[0]["name"] == "wave 5 under way" and [round(x, 9) for x in w[0]["points"]] == [99.9, 110.1, 104.9, 125.1, 114.9]
       and w[0]["invalidation"] == w[0]["points"][-1] and w[0]["alignment"] is False, w)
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
    end = w[0]["invalidation"]
    ok("drawn until price, by a wick too, trades past the end of wave 4", len(pick(view(late + [(120.0, 120.1, end, 119.0)]), "elliott")) == 1
       and not any(pick(view(late + [(120.0, 120.1, x, 119.0)]), "elliott") for x in (end - 0.01, 110.0)))
    dip = lambda low: pick(view(head + leg(100.0, 110.0, 105.0, 115.0) + [(115.0, 115.1, low, 115.0)] + leg(  # noqa: E731
        115.0, 125.0, 118.0, 122.0)), "elliott")
    ok("nor if a wick went back past the end of wave 2 during wave 3, where no close made it a turn", dip(105.0) and not dip(104.8)
       and not dip(99.0))
    w = count(110.0, 105.0, 125.0, 115.0, 135.0, 130.0)
    ok("five waves done, wrong beyond wave 5's end", len(w) == 1 and w[0]["name"] == "five waves done"
       and w[0]["invalidation"] == 135.1, w)
    done = head + leg(100.0, 110.0, 105.0, 125.0, 115.0, 135.0, 130.0)
    ok("and not drawn once a wick has gone past it", pick(view(done + [(130.0, 135.0, 129.9, 131.0)]), "elliott")
       and not pick(view(done + [(130.0, 135.2, 129.9, 131.0)]), "elliott"))
    ok("not drawn when wave 3 is the shortest of the three", not count(116.0, 110.0, 125.0, 120.0, 140.0, 134.0)
       and count(116.0, 110.0, 127.0, 120.0, 140.0, 134.0))
    down = pick(view(mirrored(head + leg(100.0, 110.0, 105.0, 125.0, 115.0, 120.0))), "elliott")
    ok("a count down is the mirror", len(down) == 1 and down[0]["leg"] == "down" and abs(down[0]["invalidation"] - 185.1) < 1e-9, down)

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
    t = [L.targets(1, 94.0, 93.0, lv), L.targets(-1, 105.0, 106.0, lv)]                # the next open is back through the zone
    ok("a zone the next open has fallen back through is met first, whatever the chart called it at the close before",
       [(x["tp1"]["price"], x["tp1"]["levels"][0]["kind"]) for x in t] == [(95.0, "support"), (104.4, "resistance")], t)
    thin = lambda p: L.targets(1, 100.0, 99.0, dict(atr=1.0, levels=[mk("resistance", lo=p, hi=p)]))["study"]  # noqa: E731
    ok("no study if TP1 pays less than 1R after fees, or if there is no TP1", not thin(101.05) and thin(101.1)
       and not L.targets(1, 100.0, 99.0, dict(atr=1.0, levels=[]))["study"])
    ok("liquidity alone, where asked", (lambda x: (x["tp1"]["price"], x["tp2"]))(L.targets(1, 100.0, 99.0, lv, zones=False)) == (102.0, None))

    # what it refuses
    b = [(at(k), *x) for k, x in enumerate(flat(5))]
    bad = {"none at all": [], "a gap": b[:3] + b[4:], "a repeat": b[:3] + b[2:], "the wrong order": b[::-1],
           "a high below the close": [(at(0), 100.0, 100.5, 99.5, 101.0)], "a low above the open": [(at(0), 100.0, 101.0, 100.5, 100.8)],
           "a high below the open": [(at(0), 100.0, 99.75, 99.0, 99.5)], "a low above the close": [(at(0), 100.0, 101.0, 99.5, 99.0)],
           "a zero price": [(at(0), 0.0, 1.0, 0.0, 1.0)],
           "a bar off the 4-hour grid": [(at(0) + 60, 100.0, 101.0, 99.0, 100.0)]}
    for k, price in enumerate(("open", "high", "low", "close")):  # nan compares false, so one test of the four can miss it
        for what in ("nan", "inf"):
            q = [100.0, 100.5, 99.5, 100.0]
            q[k] = float(what)
            bad[f"{what} {price}"] = [(at(0), *q)]
    ok("bad bars are refused, not patched: " + ", ".join(bad), all(refused(lambda x=x: L.levels(x)) for x in bad.values()))
    e, words = run(flat(5))[0], L.Engine()
    said = [refused(lambda x=x: e.add((at(5), *x))) for x in ((100.0, 100.5, 99.5, None), (100.0, 100.5, 99.5, "n/a"), (100.0, 100.5, 99.5))]
    for x in b[:3]:
        words.add((x[0], *map(str, x[1:])))
    ok("prices sent as text are read as numbers; a price that is none is refused, and nothing of its bar is kept", all(said)
       and "not a 4-hour candle" in said[0] and words.bars == b[:3] and len(e.bars) == len(e.tr) == 5, (said, words.bars))
    ok("a bar that has not closed is refused, up to its last second",
       "not closed" in (refused(lambda: L.levels(b, clock=lambda: at(5) - 1)) or "") and L.levels(b, clock=lambda: at(5))["t"] == at(4))
    now = int(time.time() + 1) // L.BAR * L.BAR                 # the bar trading now; in its last second, the next one
    one = lambda t: [(t, 100.0, 100.5, 99.5, 100.0)]  # noqa: E731
    ok("the clock is the machine's own, now, unless one is given: Engine's and levels()'",
       (L.Engine.__init__.__defaults__, L.levels.__defaults__) == ((0, time.time), (time.time,)))
    ok("and it is asked", all("not closed" in (refused(f) or "") for f in (
        lambda: L.levels(one(now)), lambda: L.Engine().add(one(now)[0]))) and not L.Engine().add(one(now - 2 * L.BAR)[0])
       and L.levels(one(now - 2 * L.BAR))["t"] == now - 2 * L.BAR)


def edges():
    """The exact edge of each rule, ties, and which bars are named: found by breaking the engine 1,869 ways, one at a time, and
    asking which breakages nothing noticed (2026-12-28). Those left, 119, say the same as the engine on every bar tried. The
    Fibonacci leg and the fifth-wave rule, changed on 2026-12-30, were broken 775 ways more, each also for one direction only:
    those nothing notices say the same on every stored bar."""
    zone, three = ("support", "resistance", "zone"), {20: 104.0, 25: 104.25, 30: 104.5}
    kinds = lambda rows: [(x["kind"], x["was"], x["changed"]) for x in pick(view(rows), *zone)]  # noqa: E731
    # swings, days and weeks
    one = lambda k: run(flat(10, spikes={3: 104.0}), swings_from=k)[0].last_high  # noqa: E731
    ok("swings_from: the swing at that bar counts, one before it doesn't", (one(3), one(4)) == ((3, 104.0), None))
    q = {x["name"]: x["bars"] for x in pick(view(flat(18)), "liquidity") if "day" in x["name"]}
    ok("of bars that tie for the day's high or low, the first is named", q == {"prior day high": [at(12)], "prior day low": [at(12)]}, q)
    e, seen = L.Engine(), []
    for k, x in enumerate(flat(45)):
        e.add((at(k + 1), *x))
        seen += [(k, x["name"]) for x in pick(e.levels(), "liquidity") if "week" in x["name"]]
    ok("a week that lacks one bar has no high or low, nor at its own last close", not seen and len(e.bars) == 45, seen)

    # hunts
    hunts = lambda *x: [y["name"] for y in last(flat(17) + [x], "hunt")]  # noqa: E731
    ok("a bar that opens or closes on the level itself did not hunt it, above or below", (hunts(100.0, 101.0, 99.75, 100.5), hunts(
        100.5, 101.0, 99.75, 100.0), hunts(100.0, 101.0, 99.75, 100.0), hunts(100.0, 100.25, 99.0, 99.5), hunts(99.5, 100.25, 99.0, 100.0), hunts(
            100.0, 100.25, 99.0, 100.0)) == ([], [], ["prior day high"], [], [], ["prior day low"]))
    two = flat(60, spikes={12: 108.25, 17: 108.0, 22: 104.25, 27: 104.0})
    h, g = (last(two + [x], "hunt") for x in ((107.0, 109.0, 103.0, 103.75), (100.0, 109.0, 99.75, 107.5)))
    equal = lambda y: [x["price"] for x in y if x["name"] == "equal highs"]  # noqa: E731
    ok("of two levels of equal highs the one nearest the close is the one that can be hunted", (equal(h), equal(g)) == ([], [108.25]), (h, g))
    tie = [[x["price"] for x in last(rows, "hunt") if x["name"][:5] == "equal"] for rows in (
        two + [(100.0, 109.0, 99.75, 106.25)], mirrored(two + [(100.0, 109.0, 99.75, 106.25)]))]
    ok("of two as near, the lower, as the tests took it", tie == [[], [191.75]], tie)

    # equal highs
    h = last(flat(60, spikes={20: 104.5, 30: 104.0}) + [(100.0, 105.0, 90.0, 101.0)], "hunt")           # ATR 2.0
    ok("equal highs exactly 0.25 ATR apart are one level", [(x["price"], x["bars"]) for x in h if x["name"] == "equal highs"]
       == [(104.5, [at(20), at(30)])], h)
    h, g = (last(flat(60, spikes={12: 110.0, 16: 104.5, 20: 104.25, 30: 104.0, 38: 102.0}) + [(100.0, x, 99.5, 101.0)], "hunt") for x in (
        104.5, 104.6))                                                    # the swing at 104.5 only touched, then traded through
    ok("a hunt of equal highs names the swings within 0.25 ATR of the level that it traded through, and no other",
       [[(x["price"], x["bars"]) for x in y if x["name"] == "equal highs"] for y in (h, g)] == [[(104.25, [at(20), at(30)])], [(
           104.25, [at(16), at(20), at(30)])]], (h, g))
    e, did = run(flat(17, spikes={13: 101.0, 16: 101.5}))
    q = [(x["name"], x["t"], x["taken"]) for x in did if x["event"] == "hunt"]
    e, did = run(flat(100, spikes={44: 101.0, 50: 101.5}))
    q += [(x["name"], x["t"], x["taken"]) for x in did if x["event"] == "hunt" and "week" in x["name"]]
    ok("a hunt says when an earlier bar of the same day or week had already traded through its level", q == [("prior day high", at(16), at(13)), (
        "prior week high", at(44), None), ("prior week high", at(50), at(44))], q)
    twice = run(flat(200, spikes={170: 101.0, 171: 101.5, 180: 102.0}))[0]
    name = lambda k: L.shared(dict(t=at(k), name="prior day high"), twice, twice)["BTC"]  # noqa: E731
    ok("every hunt is remembered, and the latest of the four bars is named",
       [name(k) for k in (170, 172, 174, 175, 181)] == [at(170), at(171), at(171), False, at(180)])
    btc = run(flat(200, spikes={170: 101.0}))[0]
    say = lambda k, a, b: L.shared(dict(t=at(k), name="prior day high"), a, b)  # noqa: E731
    ok("no answer when one of the two has no bars, or is a bar behind", say(170, L.Engine(), btc) == dict(BTC=None, ETH=at(170), shared=None)
       and say(170, btc, L.Engine())["shared"] is None and say(200, btc, btc)["shared"] is None and say(199, btc, btc)["shared"] == "neither")

    # zones, bounces, breaks
    r = flat(60, spikes=three)
    on, past = r + [(100.0, 107.0, 92.0, 105.0)], r + [(100.0, 107.0, 92.0, 105.01)]                    # ATR 2.0
    what = lambda rows: (len(last(rows, "break")), [k for k, *_ in kinds(rows)])  # noqa: E731
    ok("a close exactly 0.25 ATR beyond a zone is not beyond it, above or below", what(on) == what(mirrored(on)) == (0, ["zone"])
       and what(past) == (1, ["support"]) and what(mirrored(past)) == (1, ["resistance"]), (what(on), what(past)))
    up = flat(40, spikes=three)
    ok("price on a zone's edge is inside it, and a zone that is only a zone says why", all([(x["kind"], x["why"], x["was"], x[
        "changed"]) for x in pick(view(rows), *zone)] == [("zone", why, None, None)] for rows, why in (
            (up + [(100.0, 105.0, 99.5, 104.0)], "price is inside it"), (mirrored(up + [(100.0, 105.0, 99.5, 104.0)]), "price is inside it"),
            (up + [(100.0, 105.0, 99.5, 104.6)], "still resistance: price is past it by less than 0.25 ATR"),
            (mirrored(up + [(100.0, 105.0, 99.5, 104.6)]), "still support: price is past it by less than 0.25 ATR"))))
    back = up + [(100.0, 107.0, 99.5, 106.0)] + flat(5, 106.0) + [(106.0, 106.5, 104.0, 104.3)]
    ok("a zone price has come back into keeps no old role", kinds(back) == [("zone", None, None)], kinds(back))
    under = [(100.0, 101.0, {20: 99.8, 25: 99.75, 30: 99.78}.get(k, 99.9), 100.0) for k in range(60)]
    ok("a zone just under price is support, though price never closed 0.25 ATR above it", kinds(under) == [("support", None, None)])
    ok("zones share no swing: seven within 0.5 ATR are one", [len(x["bars"]) for x in pick(view(
        flat(70, spikes={12 + 5 * k: 104.0 + k / 16 for k in range(7)})), *zone)] == [7])
    a, b = last(up + [(100.0, 107.0, 99.5, 106.0)], "break"), last(up + [(100.0, 104.25, 99.5, 100.0)], "bounce")
    c = last(flat(40, spikes={20: 104.0, 25: 104.25}) + leg(100.0, 108.0) + flat(30, 108.0, {10: 104.5}) + [(108.0, 108.5, 104.25, 107.0)],
             "bounce")
    ok("a break and a bounce name the swings that made the zone, highs and lows alike",
       [x["bars"] for x in a + b + c] == [[at(20), at(25), at(30)]] * 2 + [[at(20), at(25), at(58)]], a + b + c)
    inside = [(104.0, 104.5 if k == 5 else 104.3, 103.3, 104.0) for k in range(12)] + [(104.0, 107.0, 103.5, 106.0)]
    rows = flat(30, spikes={20: 104.0, 25: 104.25}) + inside            # under it until bar 29, then inside, the third swing too
    ok("a zone's role is read from its first swing on", [x["turned"] for x in last(rows, "break")] == [True]
       and kinds(rows) == [("support", "resistance", at(42))], (last(rows), kinds(rows)))
    hover = [(104.0, {5: 104.375, 10: 104.5}.get(k, 104.2), 103.2, 104.0) for k in range(15)] + [(104.0, 107.0, 103.5, 106.0)]
    ok("from that swing's own bar, and no further back", kinds(flat(21, spikes={20: 104.25}) + hover) == [("support", "resistance", at(36))]
       and kinds(flat(20) + [(104.0, 104.25, 103.5, 104.0)] + hover) == [("support", None, None)])
    out = up + [(100.0, 105.0, 99.5, 104.75)]                            # past it, by too little to change its role
    say = lambda c: [(x["name"], x["turned"]) for x in last(out + [(104.75, 107.0, 104.25, c)], "bounce")]  # noqa: E731
    ok("a bounce says of its zone what the view does: only a zone while its role is the other one, turned by the bar that changes it",
       (say(104.8), say(106.0)) == ([("zone", False)], [("support", True)]) and kinds(out + [(104.75, 107.0, 104.25, 104.8)])
       == [("zone", None, None)] and kinds(out + [(104.75, 107.0, 104.25, 106.0)]) == [("support", "resistance", at(41))], (say(104.8), say(106.0)))
    clear = out + [(104.75, 107.0, 104.625, 106.0)]
    ok("a second close further on, by a bar that stays clear of the zone, changes the role with no event",
       not last(clear, "bounce", "break") and kinds(clear) == [("support", "resistance", at(41))], (last(clear), kinds(clear)))

    near = lambda n, **bars: [bars.get(f"b{k}") or (103.8, {20: 104.0, 30: 104.25, 35: 104.5}.get(k, 103.9), 102.9, 103.8)  # noqa: E731
                              for k in range(n)]                          # closes just under the zone: no role from any of them
    above, fell = dict(b24=(103.8, 106.2, 103.7, 106.0), b25=(106.0, 106.1, 102.9, 103.8)), (103.8, 103.9, 102.5, 103.0)
    a = near(45, b44=(103.8, 104.2, 102.9, 103.8))
    b = near(46, **above, b45=(103.8, 104.2, 102.5, 103.0))
    says = lambda rows: ([(x["name"], x["turned"]) for x in last(rows, "bounce")], [k for k in kinds(rows)])  # noqa: E731
    ok("a zone no close has given a role takes the side price is on, in the bounce as in the view",
       says(a) == ([("resistance", False)], [("resistance", None, None)]), says(a))
    ok("a close beyond a zone after its first swing gave it a role that the bounce can turn",
       says(b) == ([("resistance", True)], [("resistance", "support", at(45))]), says(b))
    ok("a role change counts from the bar that makes the third swing known, not from the one before",
       (kinds(near(39, **above, b38=fell)), kinds(near(39, **above, b37=fell)))
       == ([("resistance", "support", at(38))], [("resistance", None, None)]))
    half = flat(60, 103.25, three)                                        # a zone exactly 0.5 ATR wide, a quarter above the highs
    touch = lambda h_, c_: [x["event"] for x in last(half + [(103.25, h_, h_ - 1.0, c_)], "bounce")]  # noqa: E731
    low = [x["event"] for x in last(mirrored(half + [(103.25, 104.0, 103.0, 103.25)]), "bounce")]
    ok("a zone exactly 0.5 ATR wide is one, a touch of its edge enters it, and a close on its edge has not left it",
       (touch(104.0, 103.25), touch(103.875, 103.25), touch(104.25, 104.0), low) == (["bounce"], [], [], ["bounce"]), (touch(104.0, 103.25), low))
    edge = up + [(100.0, 105.0, 99.5, 104.5), (104.5, 106.5, 104.25, 106.0)]                 # the close before is on the zone's top
    ok("from its edge price comes from inside: a break, not a bounce, above and below",
       [[x["event"] for x in run(r)[1] if x["t"] == at(41) and "lo" in x] for r in (edge, mirrored(edge))] == [["break"], ["break"]])
    both = [x["event"] for x in run(flat(48, spikes=three) + [(100.0, 104.25, 99.75, 100.0)])[1] if x["t"] == at(48)]
    ok("one bar's hunts come before its bounce", both == ["hunt", "bounce"], both)

    ok("and none for a bounce, a break or a name no hunt has", all("no hunt's level" in (refused(lambda x=x: L.shared(dict(  # noqa: E731
        t=at(170), name=x), btc, btc)) or "") for x in ("support", "resistance", "zone", "prior day")))

    # Fibonacci and the tools that need volume
    other = lambda rows, **bars: drawn([bars.get(f"b{k}", x) for k, x in enumerate(rows)])  # noqa: E731  b30=(open, high, low, close)
    fall, wide, top = flat(60, spikes={20: 110.0, 40: 90.0}), (100.0, 115.0, 85.0, 100.0), (100.0, 115.0, 99.5, 100.0)
    f = other(flat(50), b30=wide), other(fall, b30=wide, b32=wide), other(fall, b28=top, b30=wide)
    ok("no Fibonacci from one bar that is both swings, nor from one between them that was last at both ends", f == ([], [], []), f)
    f = other(fall, b30=wide, b32=top)
    ok("a bar that was at both ends is one of them if price came back to the other", f == leg_up(30, 32, 85.0, 115.0), f)
    f = spiked(b20=110.0, b30=90.0, b40=90.0), spiked(b20=110.0, b30=110.0, b32=110.0, b40=90.0)
    ok("a point level with a swing, above or below, does not take its place", f == (leg_down(20, 40, 110.0, 90.0),) * 2, f)
    hair = 2 ** -14                                                      # under a millionth of these prices
    f = spiked(b20=110.0, b30=90.0 - hair, b40=90.0), spiked(b20=110.0, b30=110.0 + hair, b32=110.0 + hair, b40=90.0)
    ok("one past it by a hair does, and of two that tie the last",
       f == (leg_down(20, 30, 110.0, 90.0 - hair), leg_down(32, 40, 110.0 + hair, 90.0)), f)
    f = spiked(b20=110.0, b21=88.0, b40=90.0), spiked(b20=110.0, b39=112.0, b40=90.0, b42=112.0)
    ok("the bars right beside the two swings are between them", f == (leg_down(20, 21, 110.0, 88.0), leg_down(39, 40, 112.0, 90.0)), f)
    f = other(fall, b20=(105.0, 110.0, 80.0, 82.0)), other(fall, b40=(112.0, 115.0, 90.0, 92.0), b42=top)
    ok("a swing's own bar gives its swing and nothing more, however it opened or closed", f == (leg_down(20, 40, 110.0, 90.0),) * 2, f)
    f = (spiked(400, b20=110.0, b30=88.0, b300=90.0), spiked(400, b20=110.0, b30=112.0, b32=112.0, b300=90.0), drawn(
        flat(45, spikes={20: 101.0, 30: 99.0}) + [(100.0, 105.0, 95.0, 100.0)] * 15 + flat(3, 120.0)))
    ok("a leg stands past a newer swing that stops short of its end, however long it is, however small, and wherever price has gone since",
       f == (leg_down(20, 30, 110.0, 88.0), leg_down(32, 300, 112.0, 90.0), leg_down(20, 30, 101.0, 99.0)), f)
    rise = lambda low: flat(30, spikes={20: 101.0}) + leg(100.0, 110.0) + flat(20, 110.0, {8: low})  # noqa: E731
    e, f = run(rise(105.0))[0], (drawn(rise(105.0)), drawn(rise(101.0)))
    ok("a last swing high under the last swing low, or level with it: the leg is the real one between them", e.last_high == (20, 101.0)
       and e.last_low == (48, 105.0) and f == (leg_up(29, 47, 99.5, 110.5),) * 2, (e.last_high, e.last_low, f))
    v = lambda **k: [(x["name"], x["bars"]) for x in view(flat(60, **k))["levels"] if "status" in x]  # noqa: E731
    ok("the tools that need volume name their anchors", v(spikes={20: 90.0, 30: 110.0}) == [("from the last swing high", [at(30)]), (
        "from the last swing low", [at(20)]), ("between the last swing high and low", [at(20), at(30)])]
       and [x for _, x in v(spikes={20: 110.0, 30: 90.0})] == [[at(20)], [at(30)], [at(20), at(30)]])

    # order blocks
    block = lambda rows: [x["bars"] for x in pick(view(rows), "order block")]  # noqa: E731
    base = flat(40, spikes={30: 104.0}) + [(100.0, 100.5, 99.5, 100.25), (100.25, 100.75, 98.5, 99.0)]
    rise, beyond = (99.0, 102.5, 98.75, 102.0), (102.0, 105.0, 101.5, 104.5)
    ok("a close on the swing is not beyond it", not block(base + [rise, (102.0, 105.0, 101.5, 104.0)]))
    ok("neither a doji nor the bar that closes beyond is the opposite candle", block(base + [(99.0, 99.5, 98.75, 99.0), (
        99.0, 105.0, 98.75, 104.5)]) == block(base + [rise, (105.0, 105.2, 104.4, 104.5)]) == [[at(30), at(41), at(43)]])
    seq = base + [rise, beyond] + flat(10, 104.5, {4: 108.0}) + [(104.5, 105.0, 103.0, 103.5), (103.5, 109.0, 103.4, 108.5)]
    ok("two can stand at once", [x[1] for x in block(seq)] == [at(41), at(54)], block(seq))
    twice = base + [rise, beyond] + flat(8, 104.5, {3: 107.0}) + [(104.5, 108.0, 104.4, 107.5)]
    ok("the same candle before a close beyond the next swing too is one block", block(twice) == [[at(30), at(41), at(43)]], block(twice))
    fall, up_ = (100.5, 100.5, 99.5, 100.0), (100.0, 105.5, 99.75, 105.0)
    old = lambda n: block(flat(30, spikes={20: 104.0}) + [fall] + flat(n) + [up_])  # noqa: E731
    ok("the opposite candle is looked for 179 bars back, no further", (old(178), old(179)) == ([[at(20), at(30), at(209)]], []), old(178))
    ok("and it can be the first bar of all, but never the breaking bar", block([fall] + flat(20, spikes={7: 104.0}) + [up_])
       == [[at(8), at(0), at(21)]] and not block(flat(20, spikes={8: 104.0}) + [(105.0, 105.25, 99.0, 104.5)]))
    late = flat(41, spikes={30: 104.0, 40: 106.0}) + base[40:] + [(99.0, 105.0, 98.75, 104.5)]
    ok("the swing is the one known before the bar, also when the bar's own close confirms a newer one", block(late)
       == [[at(30), at(42), at(43)]], block(late))

    # waves
    ok("exactly 3 ATR back is a turn", run(flat(20) + [(100.0, 100.5, 85.5, 94.5)])[0].turns == [(14, 100.5)])      # ATR 2.0
    a = leg(120.0, 100.0, 110.0) + [(110.0, 110.1, 109.9, 110.0)] + leg(110.0, 104.0)
    b = leg(120.0, 100.0, 110.0) + [(110.0, 110.05, 100.5, 108.0), (108.0, 108.1, 100.5, 108.0), (108.0, 108.1, 100.6, 101.0)] + leg(101.0, 116.0)
    ok("of bars that tie for a wave's end, the first is named", (run(a)[0].turns[-1], run(b)[0].turns[-1]) == ((29, 110.1), (30, 100.5)))
    wide = leg(120.0, 100.0, 109.0) + [(109.0, 110.1, 99.95, 110.0)] + leg(110.0, 104.0, 112.0)
    fall = leg(120.0, 100.0, 110.0) + [(110.0, 110.05, 101.0, 102.0)] + leg(102.0, 112.0)
    ok("the next wave starts after the bar that ended this one, and the bar that turned it can hold its end", [x[1] for x in run(wide)[
        0].turns[-2:]] == [110.1, 103.9] and run(fall)[0].turns[-1] == (30, 101.0), (run(wide)[0].turns, run(fall)[0].turns))
    w = lambda *p: counted([(o, max(o, c) + 0.125, min(o, c) - 0.125, c) for o, _, _, c in leg(120.0, 100.0, *p)])  # noqa: E731
    ok("a wave that ends where it may not pass, or a third no longer than the first, is no count; once the fifth is done, the third may"
       " be level with one of the two or shorter, never shorter than both",
       (w(110.0, 100.0, 125.0, 115.0, 120.0), w(110.0, 105.0, 125.0, 110.25, 120.0), w(110.0, 105.0, 115.0, 111.0, 116.0),
        w(115.0, 110.0, 120.0, 116.0, 128.0, 123.0), w(110.0, 105.0, 115.0, 111.0, 125.0, 120.0),
        w(115.0, 110.0, 120.0, 116.0, 126.0, 121.0), w(115.0, 110.0, 120.0, 116.0, 122.0, 117.0)) == ([], [], [], [], *[["five waves done"]] * 3))
    top = leg(120.0, 100.0, 129.0) + [(129.0, 130.1, 101.0, 130.0), (130.0, 130.05, 110.0, 112.0)] + leg(112.0, 150.0, 135.0, 141.0)
    ok("the bar that ended a wave can have traded past the end of the next one: which came first inside a bar is not known",
       [(x["name"], x["points"][1:3]) for x in pick(view(top), "elliott")] == [("wave 5 under way", [130.1, 110.0])], view(top)["levels"])
    fifth = lambda *p: counted(leg(120.0, 100.0, 110.0, 105.0, 125.0, *p))  # noqa: E731
    ok("five waves done are left out if the fifth ended short of the third or level with it, up or down; one still under way is drawn", (
        fifth(115.0, 122.0), fifth(115.0, 122.0, 117.0), fifth(115.0, 125.0, 119.0), fifth(115.0, 125.0 + hair, 119.0))
        == (["wave 5 under way"], [], [], ["five waves done"]))
    rows, whole = leg(120.0, 100.0, 110.0, 105.0, 125.0, 115.0, 135.0, 130.0), dict(kind="elliott", name="five waves done", leg="up", points=[
        99.9, 110.1, 104.9, 125.1, 114.9, 135.1], bars=[at(k) for k in (19, 29, 34, 54, 64, 84)], invalidation=135.1, alignment=False)
    f = [[{k: [round(p, 9) for p in v] if k == "points" else v for k, v in x.items()} for x in pick(view(r), "elliott")]
         for r in (rows, mirrored(rows))]
    ok("a finished count says its points, their bars, its way and where it is wrong, never adds to the alignment, and says no more", f == [
        [whole], [dict(whole, leg="down", points=[round(300.0 - p, 9) for p in whole["points"]], invalidation=300.0 - 135.1)]], f)
    gone = lambda *p, x: counted(leg(120.0, 100.0, *p) + [(p[-1], *x), (x[2], x[2] + 0.1, x[2] - 0.1, x[2])])  # noqa: E731
    ok("a count that has gone stays gone while no wave ends", gone(110.0, 105.0, 125.0, 115.0, 120.0, x=(120.1, 110.0, 119.0))
       == gone(110.0, 105.0, 125.0, 115.0, 135.0, 130.0, x=(135.2, 129.9, 131.0)) == [])

    peak = leg(120.0, 100.0, 110.0, 105.0, 125.0, 115.0, 135.0)
    f = [counted(peak + b) for b in ([], [(135.0, 135.05, 114.0, 134.0)], [(135.0, 135.05, 114.0, 134.0), (134.0, 134.1, 119.9, 120.0)])]
    ok("price past the end of wave 4 before a close has confirmed the end of wave 5: no count, then five waves done",
       f == [["wave 5 under way"], [], ["five waves done"]], f)

    # targets
    at_ = lambda *p: dict(atr=1.0, levels=[dict(kind="resistance", lo=x, hi=x) for x in p])  # noqa: E731
    two = lambda p: L.targets(1, 100.0, 99.0, at_(102.0, p))["tp2"]  # noqa: E731
    ok("targets 0.25 ATR apart are one, further apart two", two(102.25) is None and two(102.26)["price"] == 102.26)
    t = L.targets(1, 100.0, 99.0, at_(102.0, 104.0, 104.2, 106.0))
    ok("each names its own levels", [[x["lo"] for x in t[k]["levels"]] for k in ("tp1", "tp2")] == [[102.0], [104.0, 104.2]], t)
    low, bare = dict(kind="liquidity", name="prior day low", side="low", price=101.5, taken=None), dict(kind="zone", lo=103.0, hi=103.4)
    tp1 = lambda *lv: L.targets(1, 100.0, 99.0, dict(atr=1.0, levels=list(lv)))["tp1"]["price"]  # noqa: E731
    ok("a low above a long's entry is no target, nor a level at the entry; a zone without a role is one",
       tp1(low, bare) == tp1(dict(kind="resistance", lo=100.0, hi=100.4), bare) == 103.0)
    t = L.targets(1, 100.0, 99.0, at_(100.6, 104.0))
    ok("a study is judged by TP1 alone", (t["tp1"]["price"], t["tp2"]["price"], t["study"]) == (100.6, 104.0, False), t)
    free = L.targets(1, 100.0, 99.0, at_(101.0), fee=0.0)
    ok("exactly 1R after fees is a study, and the fee is the caller's", free["study"] and free["tp1"]["pays"] == 1.0
       and not L.targets(1, 100.0, 99.0, at_(101.0))["study"])
    says = lambda d, stop, *p: (lambda x: (x["study"], x["why"]))(L.targets(d, 100.0, stop, at_(*p)))  # noqa: E731
    close = "the stop is within 0.2% of the entry, or already passed"
    ok("no study with a stop within 0.2% of the entry, at it or already passed: the tests took no such trade", [says(1, x, 102.0) for x in (
        99.79, 99.81, 100.0, 100.5)] == [(True, None)] + [(False, close)] * 3 and says(-1, 99.5, 98.0) == (False, close)
       and [L.targets(1, 1000.0, x, at_(1010.0))["study"] for x in (998.0, 997.99)] == [False, True])
    ok("and it says why", (says(1, 99.0, 100.6), says(1, 99.0, 99.5)) == ((False, "TP1 pays less than 1R after fees"), (False, "no opposing level")))
    e, did = run(flat(40) + [(100.0, 100.0, 0.9, 6.0)] + [(6.0, 6.5, 5.75, 6.0)] * 3 + [(6.0, 6.5, 0.8, 6.0)])     # a 94% fall, then a hunt
    t = L.targets(1, 6.0, did[0]["stop"], e.levels())
    ok("a crash can put a hunt's stop below zero: no study, not an error", did[0]["event"] == "hunt" and did[0]["stop"] < 0
       and (t["study"], t["why"]) == (False, "the stop is not above zero") and says(1, 0.0, 250.0) == (False, "the stop is not above zero")
       and says(1, 0.5, 250.0) == (True, None), (did, t))
    nan = float("nan")
    ok("a missing entry, stop or fee, an entry of 0, a fee below 0, or a direction neither up nor down, is refused, never a study", all(
        "no trade to aim" in (refused(lambda x=x: L.targets(*x[:3], at_(102.0), fee=x[3])) or "") for x in (
            (1, nan, 99.0, 0.0), (1, 100.0, nan, 0.0), (1, 100.0, 99.0, nan), (-1, 0.0, 1.0, 0.0), (1, 100.0, 99.0, -0.5),
            (0, 100.0, 99.0, 0.0), (2, 100.0, 99.0, 0.0))))


# ---- the stored bars --------------------------------------------------------------------------------------------------
def test_of(e):
    if e["event"] == "hunt":
        return TESTS[["prior day", "prior week", "equal"].index(e["name"].rsplit(" ", 1)[0])]
    return TESTS[3 if e["event"] == "bounce" else 4]


class Plain:
    """The definitions read a second time, plain and slow: each level worked out from the bars at every call, nothing carried from
    one bar to the next. It follows an engine written from the handoff's table by someone who had not seen levels.py
    (2026-12-28). Its Fibonacci leg and fifth-wave line follow the owner's two choices of 2026-12-30, by the hand that changed
    levels.py: a third writing, by someone who knew the owner's words and two of the engine's choices (the leg can turn round, and
    a swing bar's other side doesn't count), agreed with both but where one bar is both swings and on a fifth wave level with the
    third. The two must say the same of a bar: every level right, and none missing."""

    def __init__(self, b):
        self.b, n = b, len(b)
        self.H, self.Lo, self.C = ([x[f] for x in b] for f in (2, 3, 4))
        self.tr = [0.0] + [max(b[j][2], b[j - 1][4]) - min(b[j][3], b[j - 1][4]) for j in range(1, n)]
        self.atr = [None] * 14 + [sum(self.tr[k - 13:k + 1]) / 14 for k in range(14, n)]
        around = lambda j: [x for x in range(j - 3, j + 4) if x != j]  # noqa: E731
        self.ups = [j for j in range(3, n - 3) if all(b[j][2] > b[x][2] for x in around(j))]          # known at bar j + 3
        self.downs = [j for j in range(3, n - 3) if all(b[j][3] < b[x][3] for x in around(j))]
        self.turns, start, up = [], 14, True                             # waves: (bar, price, the bar it is known at)
        for i in range(15, n):
            f, best = (self.H, max) if up else (self.Lo, min)
            x = best(range(start, i + 1), key=f.__getitem__) if start <= i else i
            if self.atr[i] and x < i and abs(f[x] - self.C[i]) >= 3 * self.atr[i] and (f[x] > self.C[i]) == up:
                self.turns.append((x, f[x], i))
                start, up = x + 1, not up

    def known(self, k, high, last):
        """The swings of one side on the last bars that are known at bar k."""
        q = self.ups if high else self.downs
        return q[bisect_left(q, k - last + 1):bisect_right(q, k - 3)]

    def times(self, js):
        return [self.b[j][0] for j in js]

    def points(self, k):
        return sorted([(self.H[j], j, "high") for j in self.known(k, True, 180)] + [(self.Lo[j], j, "low") for j in self.known(
            k, False, 180)])

    def role(self, lo, hi, first, k):
        now = turned = None
        for m in range(max(first, 14), k + 1):
            new = 1 if self.C[m] > hi + .25 * self.atr[m] else -1 if self.C[m] < lo - .25 * self.atr[m] else now
            now, turned = new, m if now and new != now else turned
        return now, turned

    def zones(self, k):
        left, out, c, wide = self.points(k), [], self.C[k], .5 * self.atr[k]
        while True:
            may = [(z - a + 1, round((left[a][0] - left[z][0]) / c, 9), max(j for _, j, _ in left[a:z + 1]), -a, a, z) for a in range(len(left))
                   for z in range(a + 2, len(left)) if left[z][0] <= left[a][0] + wide]
            if not may:
                return out
            *_, a, z = max(may)
            js, lo, hi, left = sorted(j for _, j, _ in left[a:z + 1]), left[a][0], left[z][0], left[:a] + left[z + 1:]
            now, turned = self.role(lo, hi, js[0], k)
            zone = dict(kind="support" if hi < c else "resistance" if lo > c else "zone", lo=lo, hi=hi, bars=self.times(js), was=None,
                        changed=None)
            if lo <= c <= hi:
                zone["why"] = "price is inside it"
            elif now and (now > 0) != (c > hi):
                zone.update(kind="zone", why=f"still {('', 'support', 'resistance')[now]}: price is past it by less than 0.25 ATR")
            elif turned and turned >= js[2] + 3:
                zone.update(was="resistance" if now > 0 else "support", changed=self.b[turned][0])
            out.append(zone)

    def prior(self, k, unit, t):
        """The day (6 bars) or week (42, from Monday) before the one that t falls in, and the bars since. None if not all there."""
        first = (t - 345600) // unit * unit + 345600 if unit > 86400 else t // unit * unit
        z = k + 1 - max(0, (self.b[k][0] + 14400 - first) // 14400)                                 # its first bar, or the next bar
        return (range(z - unit // 14400, z), range(z, k + 1)) if z >= unit // 14400 else None

    def unbroken(self, k, high, upto):
        f, s = (self.H, 1) if high else (self.Lo, -1)
        return sorted(((f[j], j) for j in self.known(k, high, 120) if all((f[x] - f[j]) * s <= 0 for x in range(j + 1, upto + 1))),
                      reverse=not high)

    def liquidity(self, k):
        out, near = [], .25 * self.atr[k]
        for name, unit in (("day", 86400), ("week", 604800)):
            for side, f, best, s in (("high", self.H, max, 1), ("low", self.Lo, min, -1)):
                before, since = self.prior(k, unit, self.b[k][0] + 14400) or ((), ())
                if before:
                    j = best(before, key=f.__getitem__)
                    taken = next((self.b[x][0] for x in since if (f[x] - f[j]) * s > 0), None)
                    out.append(dict(kind="liquidity", name=f"prior {name} {side}", side=side, price=f[j], bars=self.times([j]), taken=taken))
        for side in ("high", "low"):
            q = self.unbroken(k, side == "high", k)
            while len(q) > 1:
                level = q[1][0]
                made = [x for x in q if abs(x[0] - level) <= near] if abs(level - q[0][0]) <= near else []
                if made:
                    out.append(dict(kind="liquidity", name=f"equal {side}s", side=side, price=level, taken=None, bars=self.times(
                        sorted(j for _, j in made))))
                q = [x for x in q if x not in made] if made else q[1:]
        return out

    def fibonacci(self, k):
        up, down = self.known(k, True, k + 1)[-1:], self.known(k, False, k + 1)[-1:]
        if not up or not down:
            return []
        inside = [j for j in range(k) if min(up + down) < j < max(up + down)][::-1]       # the last first: of a tie, it is named
        high, low = max(self.H[j] for j in up + inside), min(self.Lo[j] for j in down + inside)
        top, bottom = next(j for j in up + inside if self.H[j] == high), next(j for j in down + inside if self.Lo[j] == low)
        return [dict(kind="fibonacci", name=str(r), price=high - r * (high - low) if top > bottom else low + r * (high - low), leg=(
            "down", "up")[top > bottom], bars=self.times(sorted((top, bottom)))) for r in (.382, .5, .618, .786) if top != bottom]

    def blocks(self, k):
        out, C, O = {}, self.C, [x[1] for x in self.b[:k + 1]]
        for high, s in ((True, 1), (False, -1)):
            f = self.H if high else self.Lo
            for i in range(max(1, k - 178), k + 1):
                swing = self.known(i - 1, high, i)[-1:]
                if not swing or (C[i] - f[swing[0]]) * s <= 0 or any((C[x] - f[swing[0]]) * s > 0 for x in range(swing[0] + 1, i)):
                    continue
                m = next((x for x in range(i - 1, max(-1, i - 180), -1) if (C[x] - O[x]) * s < 0), None)
                if m is None or m <= k - 180 or (m, s) in out:
                    continue
                if not any(C[x] < self.Lo[m] if s > 0 else C[x] > self.H[m] for x in range(m + 1, k + 1)):
                    out[m, s] = dict(kind="order block", name="bullish" if s > 0 else "bearish", lo=self.Lo[m], hi=self.H[m],
                                     bars=self.times([swing[0], m, i]))
        return list(out.values())

    def elliott(self, k):
        known = [x for x in self.turns if x[2] <= k]
        for n, name in ((5, "wave 5 under way"), (6, "five waves done")):
            js, p = [x[0] for x in known[-n:]], [x[1] for x in known[-n:]]
            if len(js) < n:
                break
            s = 1 if p[1] > p[0] else -1
            one, _, three, *more = [abs(z - a) for a, z in zip(p, p[1:])]
            if (p[2] - p[0]) * s <= 0 or (p[4] - p[1]) * s <= 0 or (three <= one if n == 5 else three < min(one, more[1])):
                continue
            if n == 6 and max(p[3] * s, p[5] * s) == p[3] * s:                   # the fifth never got past the third
                continue
            ends = [(a, z, (self.Lo, min) if (m % 2 == 0) == (s > 0) else (self.H, max)) for m, (a, z) in enumerate(zip(js, js[1:] + [k]))]
            if any(best(f[a:z + 1]) != f[a] for a, z, (f, best) in ends):    # no wave goes back past the end of the one before
                continue
            return [dict(kind="elliott", name=name, points=p, leg="up" if s > 0 else "down", bars=self.times(js), alignment=False,
                         invalidation=p[-1])]
        return []

    def volume(self, k):
        up, down = self.known(k, True, k + 1)[-1:], self.known(k, False, k + 1)[-1:]
        named = [("anchored VWAP", "from the last swing high", up), ("anchored VWAP", "from the last swing low", down)]
        both = [("point of control", "between the last swing high and low", sorted(up + down))] if up and down else []
        return [dict(kind=a, name=b, status="needs volume", bars=self.times(js)) for a, b, js in named + both if js]

    def levels(self, k):
        out = [self.zones, self.liquidity, self.fibonacci, self.blocks, self.elliott, self.volume] if self.atr[k] else []
        return dict(t=self.b[k][0], close=self.C[k], atr=self.atr[k], levels=[x for part in out for x in part(k)])

    def events(self, k):
        t, o, h, lo_, c = self.b[k]
        a, did, pc = self.atr[k], [], self.C[k - 1]
        if not a:
            return did
        for name, unit in (("prior day", 86400), ("prior week", 604800), ("equal", 0)):
            hit = []
            for high, s in ((True, 1), (False, -1)):
                f, best, taken = *((self.H, max) if high else (self.Lo, min)), None
                if unit:
                    before, since = self.prior(k, unit, t) or ((), ())
                    j = best(before, key=f.__getitem__) if before else None
                    price, js = (f[j], [j]) if before else (None, [])
                    taken = next((self.b[x][0] for x in since[:-1] if (f[x] - price) * s > 0), None)
                else:
                    q = sorted(self.unbroken(k, high, k - 1))
                    pairs = [(z if high else y)[0] for y, z in zip(q, q[1:]) if z[0] - y[0] <= .25 * a]
                    price = min(pairs, key=lambda p: abs(p - c), default=None)
                    js = [] if price is None else sorted(j for p, j in q if abs(p - price) <= .25 * a and (f[k] - p) * s > 0)
                if price is not None and (h > price > c and o < price if high else lo_ < price < c and o > price):
                    hit.append(dict(event="hunt", name=name + (" high" if high else " low") + "s" * (not unit), direction=-s, price=price,
                                    bars=self.times(js), taken=taken, t=t, stop=h + .1 * a if high else lo_ - .1 * a))
            did += hit if len(hit) == 1 else []
        P = self.points(k)
        for x in range(len(P)):
            run = [q for q in P[x:] if q[0] <= P[x][0] + .5 * a]
            lo, hi, js = run[0][0], run[-1][0], sorted(j for p, j, _ in P if run[0][0] <= p <= run[-1][0])
            s = 1 if c > hi else -1 if c < lo else 0
            came = 1 if pc > hi else -1 if pc < lo else 0
            touched = lo_ <= hi if s > 0 else h >= lo
            far = c > hi + .25 * a or c < lo - .25 * a
            event = "bounce" if s and came == s and touched else "break" if s and came != s and far else None
            if len(run) > 2 and event:
                now, turned = self.role(lo, hi, js[0], k)
                name = "zone" if now and now != s else "support" if s > 0 else "resistance"
                return did + [dict(event=event, name=name, direction=s, lo=lo, hi=hi, turned=turned == k, bars=self.times(js), t=t,
                                   stop=lo - .5 * a if s > 0 else hi + .5 * a)]
        return did


def plain_targets(s, entry, stop, view, zones):
    """The next two opposing levels, read a second time: (TP1, its reward in R, TP2, whether it is a study)."""
    ahead = [x["price"] for x in view["levels"] if x["kind"] == "liquidity" and x["side"] == ("high" if s > 0 else "low") and not x["taken"]]
    ahead += [x["lo" if s > 0 else "hi"] for x in view["levels"] if zones and x["kind"] in ("support", "resistance", "zone")]
    ahead, tps = sorted((p for p in ahead if p * s > entry * s), key=lambda p: p * s), []
    while ahead:
        tps, ahead = tps + ahead[:1], [p for p in ahead if abs(p - ahead[0]) > .25 * view["atr"]]
    far = (entry - stop) * s > .002 * entry and stop > 0
    pays = (abs(tps[0] - entry) - .0008 * entry) / abs(entry - stop) if tps and far else None
    return dict(tp1=tps[0], pays=pays, tp2=(tps + [None])[1], study=pays >= 1) if pays is not None else dict(
        tp1=None, pays=None, tp2=None, study=False)


def differ(t, plain):
    """The engine's targets against the second reading's: None, or both."""
    one, two = t["tp1"] or {}, t["tp2"] or {}
    said = dict(tp1=one.get("price"), pays=one.get("pays"), tp2=two.get("price"), study=t["study"])
    return None if all(x == y or (x and y and math.isclose(x, y, rel_tol=1e-9)) for x, y in zip(said.values(), plain.values())) else (said, plain)


def same(a, b):
    """Two answers about one bar, whatever order their levels are listed in: None, or what only one of them says."""
    if [a[1][x] for x in ("t", "close", "atr")] != [b[1][x] for x in ("t", "close", "atr")]:
        return "time, close or ATR"
    one, two = ([json.dumps(x, sort_keys=True) for x in e + v["levels"]] for e, v in (a, b))
    return None if sorted(one) == sorted(two) else dict(engine=[x for x in one if x not in two], plain=[x for x in two if x not in one])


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
    rng = random.Random(Path(f).name)                                    # the same bars wherever the folder is
    cuts = sorted(rng.sample(range(300, len(b) - 1), 8))
    e, said, fault, seen, still, plain = L.Engine(), {}, None, 0, 0, Plain(b)
    for i, x in enumerate(b):
        did = e.add(x)
        if i in cuts:
            said[i] = (did, e.levels())
        if (i < 60 or i % 23 == 0) and not fault:
            seen += 1
            v = e.levels()
            still += v["atr"] == 0
            fault = same((did, v), (plain.events(i), plain.levels(i)))
            for ev, zones in ((ev, zones) for ev in did for zones in (True, False) if i + 1 < len(b)):
                trade = ev["direction"], b[i + 1][1], ev["stop"], v
                fault = fault or differ(L.targets(*trade, zones=zones), plain_targets(*trade, zones))
            fault = fault and (Path(f).name, x[0], fault)
    moved = []
    for i in cuts:
        fresh = L.Engine()
        for x in b[:i + 1]:
            did = fresh.add(x)
        if (did, fresh.levels()) != said[i] or L.levels(b[i - 2000 if i > 2000 else 0:i + 1])["atr"] != said[i][1]["atr"]:
            moved.append((Path(f).name, b[i][0]))
    return own, moved, fault, seen, len(cuts), still


def majors():
    """BTC and ETH, read a second time: what each hunted in the four bars up to every hunt by either, and to the 4 bars after it."""
    engines, own, starts, ends, seen, wrong = [], [], [], [], Counter(), []
    for name in ("BTC", "ETH"):
        b = R["load"](next(f for f in FILES if Path(f).name.startswith(name)))
        e, plain = L.Engine(), Plain(b)
        for x in b:
            e.add(x)
        engines.append(e)
        own.append({(v["name"], v["t"]) for i in range(14, len(b)) for v in plain.events(i) if v["event"] == "hunt"})
        starts.append(b[126][0])
        ends.append(b[-1][0])
    for name, t in sorted({(name, t + k * L.BAR) for q in own for name, t in q for k in range(5)}):
        if max(starts) <= t <= min(ends):
            did = [next((t - k * L.BAR for k in range(4) if (name, t - k * L.BAR) in q), False) for q in own]
            answer = ("neither", "one", "both")[sum(x is not False for x in did)]
            seen[name.rsplit(" ", 1)[0], answer] += 1
            if L.shared(dict(t=t, name=name), *engines) != dict(BTC=did[0], ETH=did[1], shared=answer):
                wrong.append((name, t, did))
    return seen, wrong


def read_twice():
    wrong = []
    for rows in DRAWN:
        b = [(at(k), *x) for k, x in enumerate(rows)]
        e, plain, k = L.Engine(), Plain(b), len(b) - 1
        did = [e.add(x) for x in b][-1]
        fault = same((did, e.levels()), (plain.events(k), plain.levels(k)))
        wrong += [(len(b), fault)] if fault else []
    ok(f"a second reading of the definitions says the same of the last bar of the {len(DRAWN)} series drawn by hand", not wrong, wrong)


def on_stored_bars():
    dot = [x for x in R["load"](next(f for f in FILES if "DOT" in f)) if x[0] <= 1695312000][-700:]         # 2023-09-21 16:00
    ok("of DOT's two zones 0.019 wide with 5 swings each, the lower is drawn: a float's last digit is no narrower zone",
       (4.205, 4.224) in {(z["lo"], z["hi"]) for z in pick(L.levels(dot), "support", "resistance", "zone")})
    with Pool(os.cpu_count()) as pool:
        pair = pool.apply_async(majors)
        got = pool.map(asset, FILES, chunksize=1)
        seen, wrong = pair.get()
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
    ok(f"a second reading of the definitions says the same of {sum(g[3] for g in got):,} bars: every level and event, and none"
       f" missing ({sum(g[5] for g in got)} of them with an ATR of 0, where TRX's and XRP's gaps were filled)",
       not any(g[2] for g in got), [g[2] for g in got if g[2]])
    ok(f"and gives the same {sum(seen.values()):,} answers on BTC and ETH, every hunt by either among them: "
       + ", ".join(f"{sum(v for (_, y), v in seen.items() if y == x):,} {x}" for x in ("both", "one", "neither")), not wrong and all(
           seen[k, x] for k in ("prior day", "prior week", "equal") for x in ("both", "one", "neither")), (seen, wrong[:3]))


if __name__ == "__main__":
    by_hand()
    edges()
    read_twice()
    on_stored_bars()
    print(f"\n{n - len(fails)} of {n} checks passed" + (f"; FAILED: {fails}" if fails else ""))
    sys.exit(1 if fails else 0)
