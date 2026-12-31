#!/usr/bin/env python3
"""study.py's, study_test.py's and later_test.py's tests, by DESIGN.md. Every rule on bars drawn by hand, longs and shorts alike; what follows a
study against a second reading; the looks on stored bars before 2025, none of them followed; and the tests' figures on made-up prices.

  python backtest/studies/test_study.py
Reads files only. No result of the rules on any year is computed here: IDEAS.csv is held to what the one run printed.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import random
import re
import statistics
import sys
import tempfile
import time
from collections import Counter, defaultdict
from contextlib import redirect_stderr, redirect_stdout
from multiprocessing import Pool
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import levels as L  # noqa: E402
import study as S  # noqa: E402
import study_test as H  # noqa: E402
import later_test as N  # noqa: E402

fails, n = [], 0
MON = 1704067200                                               # Monday 1 January 2024, 00:00 UTC
QUIET = (100.0, 100.4, 99.6, 100.0)
SOME = ("BTC", "ETH", "DOGE", "LINK")                          # the assets the stored-bar checks run on


def ok(name, cond, info=""):
    global n
    n += 1
    print(("ok   " if cond else "FAIL ") + name + ("" if cond else f"  {str(info)[:600]}"))
    if not cond:
        fails.append(name)


def bars(rows, first=0):
    return [(MON + (first + k) * L.BAR, *map(float, r)) for k, r in enumerate(rows)]


def over(rows, about=200.0):
    """The same bars upside down."""
    return [(about - o, about - lo, about - h, about - c) for o, h, lo, c in rows]


# ---- look(): a chart whose levels and events are given ----------------------------------------------------------------
class Chart:
    """What look() reads of an engine: its bars, its levels, its hunts."""

    def __init__(self, rows, levels=(), atr=1.0, hunts=None):
        self.bars, self.hunts, self.view = bars(rows), hunts or {}, dict(levels=list(levels), atr=atr)

    def levels(self):
        return dict(self.view, t=self.bars[-1][0], close=self.bars[-1][4])


def hunt(price=99.0, stop=98.5, name="prior day low", way=1, t=0):
    return dict(event="hunt", name=name, direction=way, price=price, stop=stop, t=t, taken=None, bars=[])


def zone(kind="bounce", lo=98.4, hi=99.0, stop=97.9, way=1):
    return dict(event=kind, name="support" if way > 0 else "resistance", direction=way, lo=lo, hi=hi, stop=stop, t=0, bars=[], turned=False)


def pool(price, side="high", taken=None, name="prior week high"):
    return dict(kind="liquidity", name=name, side=side, price=price, taken=taken, bars=[])


def area(kind, lo, hi):
    return dict(kind=kind, lo=lo, hi=hi, bars=[], was=None, changed=None)


AIM = [pool(103.0), pool(105.0, name="equal highs")]


def seen(events=((0, [hunt()]),), rows=None, levels=AIM, atr=1.0, before=None, btc=None, eth=None):
    """look() at a chart of quiet bars. events: (bars before bar 0, what that bar did). rows: the last bars, instead of quiet ones. A short
    is the same upside down: if it doesn't come out so, both are returned."""
    full = [QUIET] * ((S.WARM if before is None else before) + 1)
    if rows:
        full[-len(rows):] = rows
    did = [[] for _ in range(S.BACK)]
    for k, e in events:
        did[-1 - k] = e
    a = S.look(Chart(full, levels, atr), did, btc or Chart([]), eth or Chart([]))
    turn = {"low": "high", "high": "low", "support": "resistance", "resistance": "support", "bullish": "bearish", "bearish": "bullish",
            "up": "down", "down": "up"}

    def flip(v):
        w = dict(v)
        for k in ("price", "stop"):
            if w.get(k) is not None:
                w[k] = 200.0 - w[k]
        if "lo" in w:
            w["lo"], w["hi"] = 200.0 - v["hi"], 200.0 - v["lo"]
        if "direction" in w:
            w["direction"] = -w["direction"]
        for k in ("side", "leg", "kind", "name"):
            w[k] = turn.get(w[k], w[k]) if k in w else None
        return {k: x for k, x in w.items() if x is not None or k == "taken"}
    if btc is None:
        b = S.look(Chart(over(full), [flip(v) for v in levels], atr), [[flip(v) for v in d] for d in did], Chart([]), Chart([]))
        same = a["why"] == b["why"] and (a["why"] or (a["side"] == -b["side"] and a["parts"] == b["parts"] and a["count"] == b["count"] and all(
            x is y is None or abs(x + y - 200.0) < 1e-9 for x, y in ((a[k], b[k]) for k in ("price", "stop", "level", "tp1", "tp2")))
            and abs(a["risk"] - b["risk"]) < 1e-9))
        if not same:
            return dict(why=f"a short is not the same: {a} {b}", parts={}, count=None)
    return a


def looks():
    q = seen()
    ok("a hunt of the prior day's low is a long from bar 0's close, its stop the hunt's, TP1 and TP2 the next two levels",
       [q.get(k) for k in ("why", "side", "price", "stop", "tp1", "tp2", "back")] == [None, 1, 100.0, 98.5, 103.0, 105.0, 0], q)
    ok("its fees in R: 0.08% of the price over the distance to the stop",
       abs(q["fee"] - 0.0008 * 100 / 1.5) < 1e-12 and abs(q["risk"] - 1.5) < 1e-12)
    ok("a look needs 500 bars before its own", seen(before=S.WARM - 1)["why"] == "too few bars" and S.WARM == 500 and not seen(before=S.WARM)["why"])
    nothing = (100.0,) * 4
    flat = [seen(rows=[nothing] + [QUIET] * k)["why"] for k in (0, 13, 14)]
    ok("no look with a flat bar among the last 14, bar 0 among them", flat == ["a flat bar in the last 14"] * 2 + [None], flat)
    wick = lambda r, k: S.readable(bars([QUIET] * S.WARM + [r] + [QUIET] * k), S.WARM + k)  # noqa: E731
    odd = [wick((100.0, 200.1, 99.6, 100.0), k) for k in (0, 83, 84)] + [wick((100.0, 200.0, 99.6, 100.0), 5), wick((90.0, 199.9, 89.0, 100.0), 5)]
    ok("no look with a wick past twice the body's top among the last 84; exactly twice is none, and the body's higher end counts",
       odd == ["a freak bar in the last 84"] * 2 + [None] * 3, odd)
    later = bars([QUIET] * (S.WARM + 1) + [nothing, (100.0, 300.0, 40.0, 100.0)])
    ok("a bar after bar 0 is never asked", S.readable(later, S.WARM) is None and S.readable(later, S.WARM + 1) == "a flat bar in the last 14")
    low = [S.freak((0, 100.0, 101.0, x, c)) for x, c in ((49.9, 100.0), (50.0, 100.0), (49.0, 90.0), (44.0, 90.0))]
    ok("nor with one to under half the body's bottom", low == [True, False, False, True], low)
    ok("nothing in the last six bars: nothing happened", seen(events=())["why"] == "nothing happened")
    got = [seen(events=((k, [hunt()]),)).get("back") for k in range(6)]
    ok("each of the last six bars can make it, bar 0 among them", got == list(range(6)), got)
    q = seen(events=((1, [hunt(stop=98.0)]), (3, [hunt(stop=98.5)])))
    ok("the newest that did something decides", q.get("stop") == 98.0 and q["back"] == 1, q)
    q = seen(events=((1, [hunt(price=100.5)]), (3, [hunt()])))
    ok("an older one is not tried when the newest leads to none", q["why"] == "back past its level", q)
    q = seen(events=((0, [hunt(), zone(way=-1, lo=101.0, hi=102.0, stop=102.5)]),))
    ok("two events of one bar that point both ways are none", q["why"] == "both ways on one bar", q)
    q = seen(events=((0, [hunt(stop=98.5), zone(stop=97.9), hunt(price=98.8, stop=98.4, name="prior week low")]),))
    ok("two that point the same way are one study, with the stop farthest from the price",
       q["why"] is None and q["stop"] == 97.9 and len(q["events"]) == 3, q)
    dip = lambda x: (100.0, 100.4, x, 100.0)  # noqa: E731
    last = [QUIET, dip(98.5), QUIET], [QUIET, QUIET, dip(98.5)], [QUIET, QUIET, dip(98.51)], [dip(98.0), QUIET, QUIET]
    got = [seen(events=((2, [hunt()]),), rows=r)["why"] for r in last]
    ok("none if a bar after the event bar traded at its stop; the event bar's own low is not asked",
       got == ["its stop has traded"] * 2 + [None] * 2, got)
    got = [seen(events=((1, [e]),))["why"] for e in (hunt(price=100.0), hunt(price=99.99), zone(hi=100.0), zone(hi=99.99))]
    ok("none if the price is back at its level: a hunt's level, a zone's far side", got == ["back past its level", None] * 2, got)
    ok("with two events the price must be past both", seen(events=((1, [hunt(), zone(hi=100.2)]),))["why"] == "back past its level")
    pays = lambda x: seen(levels=[pool(x)])  # noqa: E731
    edge = 100.0 + 1.5 + 0.08
    ok("none if TP1 pays less than 1R after fees",
       (pays(edge - 0.001)["why"], pays(edge + 0.001)["why"]) == ("TP1 pays less than 1R after fees", None))
    ok("none without an opposing level, or with the stop within 0.2% of the price", seen(levels=[])["why"] == "no opposing level"
       and seen(events=((0, [hunt(price=99.9, stop=99.81)]),))["why"].startswith("the stop is within 0.2%"))
    ok("a level already taken is no target", seen(levels=[pool(103.0, taken=5), pool(105.0)]).get("tp1") == 105.0)
    ok("no second target is fine", (pays(103.0)["why"], pays(103.0)["tp2"]) == (None, None))
    wild, level, two = (100.0, 201.0, 99.6, 100.0), hunt(price=100.0), [hunt(), zone(way=-1, lo=101.0, hi=102.0, stop=102.5)]
    got = [S.readable(bars([nothing] * 20), 19), seen(rows=[wild, nothing])["why"], seen(events=(), rows=[wild])["why"],
           seen(events=((1, two),), rows=[dip(98.5)])["why"], seen(events=((1, [level]),), rows=[dip(98.5)])["why"],
           seen(events=((0, [level]),), levels=[])["why"]]
    ok("where two reasons hold, the first in DESIGN.md's order is logged", got == ["too few bars", "a flat bar in the last 14",
       "a freak bar in the last 84", "both ways on one bar", "its stop has traded", "back past its level"], got)


def counted():
    """The eight parts, one at a time, on the study of looks(): stop 98.5, price 100, TP1 103."""
    P = S.PARTS
    say = lambda part, levels=(), aim=AIM, **k: seen(levels=[*aim, *levels], **k)["parts"].get(part, "no study")  # noqa: E731
    for e, x in ((hunt(), 0), (zone(), 1), (zone("break"), 1)):
        ok(f"{P[0]}: a {e['event']} alone {'agrees' if x else 'says nothing'}", say(P[0], events=((0, [e]),)) == x)
    ok(f"{P[0]}: a hunt and a bounce on one bar agree", say(P[0], events=((0, [hunt(), zone()]),)) == 1)
    got = [say(P[0], [area(*a)]) for a in (("support", 97.0, 98.5), ("support", 97.0, 98.49), ("support", 99.0, 99.5), ("zone", 99.0, 99.5),
                                           ("resistance", 99.0, 99.5))]
    ok(f"{P[0]}: a support zone that touches the stop box agrees, its edge enough; no other kind of zone does", got == [1, 0, 1, 0, 0], got)
    short = hunt(price=101.0, stop=101.5, name="prior day high", way=-1)
    z = 0, [zone()]                                            # the study is the zone's; the hunts are older
    got = [say(P[1], events=e) for e in (((0, [hunt()]),), (z,), (z, (2, [hunt()])), (z, (2, [short])), (z, (2, [hunt(), short])),
                                         (z, (2, [hunt()]), (4, [short])), (z, (2, [short]), (4, [hunt()])))]
    ok(f"{P[1]}: the newest of the six bars that hunted anything decides; both ways say nothing", got == [1, 0, 1, -1, 0, 1, -1], got)
    near = [area("zone", 102.8, 104.0), pool(103.05)]
    got = [say(P[2], aim=a) for a in (AIM, [area("zone", 103.0, 104.0)], near, [area("zone", 102.7, 104.0), pool(103.0)])]
    ok(f"{P[2]}: it agrees if TP1 is one, or one is part of it within 0.25 ATR", got == [1, 0, 1, 0], got)
    got = [say(P[2], [pool(x, "low", k)]) for x, k in ((99.0, None), (98.5, None), (98.4, None), (99.0, 5))] + [
        say(P[2], [pool(99.0, "low")], aim=[area("zone", 103.0, 104.0)])]
    ok(f"{P[2]}: a low not yet taken in the stop box is against; with a TP1 that agrees, nothing", got == [0, 0, 1, 1, -1], got)
    lines = lambda leg, *p: [dict(kind="fibonacci", name=str(k), price=x, leg=leg, bars=[]) for k, x in enumerate(p)]  # noqa: E731
    got = [say(P[4], lines(*a)) for a in (("up", 97.0, 99.0), ("up", 97.0, 98.0), ("up", 98.5), ("up", 101.0), ("down", 101.0),
                                          ("down", 99.0), ("down", 103.0), ("down", 103.1))]
    ok(f"{P[4]}: a line of a leg up in the stop box agrees, one of a leg down in the target box is against", got == [1, 0, 1, 0, -1, 0, -1, 0], got)
    block = lambda name, lo, hi: dict(kind="order block", name=name, lo=lo, hi=hi, bars=[])  # noqa: E731
    got = [say(P[5], [block(*x) for x in b]) for b in (
        [("bullish", 97.0, 98.5)], [("bullish", 97.0, 98.4)], [("bearish", 98.6, 99.0)], [("bearish", 103.0, 104.0)], [("bearish", 103.1, 104.0)],
        [("bullish", 99.0, 99.5), ("bearish", 102.0, 102.5)], [("bullish", 101.0, 102.0)])]
    ok(f"{P[5]}: bullish touching the stop box agrees, bearish touching the target box is against, both say nothing",
       got == [1, 0, 0, -1, 0, 0, 0], got)
    q = seen(levels=[*AIM, area("support", 98.6, 99.0)])
    ok("the last two parts wait for volume, and the count is the parts that agree", q["parts"][P[6]] is q["parts"][P[7]] is None and q["count"] == 3
       and [k for k, v in q["parts"].items() if v == 1] == [P[0], P[1], P[2]], q["parts"])

    q = seen(levels=[area("zone", 103.0, 104.0), area("support", 98.6, 99.0), pool(99.0, "low")])
    ok("a part that is against is neither counted nor taken off", (q["parts"][P[2]], q["count"]) == (-1, 2), q["parts"])
    q = S.look(Chart([QUIET] * (S.WARM + 1), AIM), [[short], *[[]] * 5, [zone()]], Chart([]), Chart([]))
    ok("a bar before the last six is not read, though it is handed over", (q["parts"][P[1]], q["count"]) == (0, 2), q["parts"])

    t = MON + S.WARM * L.BAR

    def major(*when, name="prior day low", first=0):
        return Chart([QUIET] * (S.WARM + 1), hunts={name: [t - k * L.BAR for k in when]}) if not first else None
    both = lambda b, e, events=((0, [hunt(t=t)]),): say(P[3], btc=b, eth=e, events=events)  # noqa: E731
    got = [both(major(0), major(3)), both(major(0), major(4)), both(major(4), major(5)), both(major(0, name="prior week low"), major(5)),
           both(major(), major(1, 9))]
    ok(f"{P[3]}: both within the hunt's bar and the 3 before it agree, neither is against, one says nothing", got == [1, 0, -1, -1, 0], got)
    two = ((0, [hunt(t=t), hunt(price=98.9, name="prior week low", t=t)]),)
    week, none, dly = major(0, name="prior week low"), major(), major(0)
    got = [both(x, y, two) for x, y in ((week, week), (week, none), (none, none), (week, dly))]
    ok(f"{P[3]}: with two levels hunted, one matched by both is enough, and only none at all is against", got == [1, 0, -1, 0], got)
    got = [both(dly, dly, e) for e in ((z,), (z, (1, [dict(short, t=t)])))]
    ok(f"{P[3]}: nothing without a hunt that agrees", got == [0, 0], got)


# ---- follow() ---------------------------------------------------------------------------------------------------------
def after(*rows, stop=98.0, tp1=104.0, tp2=106.0, fill=(101.0, 101.4, 100.6, 101.0)):
    """What became of a long from 100 whose next bars are these, then quiet ones above the price: (outcome, R, bar, start). The short upside
    down must be the same. Until that bar it is open, and no later bar changes it."""
    full = [QUIET, *rows, *[fill] * (S.LIFE - len(rows))]
    a = S.follow(bars(full), 0, 1, 100.0, stop, tp1, tp2)
    b = S.follow(bars(over(full)), 0, -1, 100.0, 200.0 - stop, 200.0 - tp1, None if tp2 is None else 200.0 - tp2)
    cut = [S.follow(bars(full)[:k + 1], 0, 1, 100.0, stop, tp1, tp2) for k in range(1, S.LIFE + 1)]
    if [c[0] for c in cut[:a[2] - 1]] != ["open"] * (a[2] - 1) or cut[a[2] - 1:] != [a] * (S.LIFE + 1 - a[2]):
        return "not open until its last bar, or changed by a later one", cut
    r = lambda x: x if x is None else round(x, 9)  # noqa: E731
    a, b = (a[0], r(a[1]), a[2], r(a[3])), (b[0], r(b[1]), b[2], None if b[3] is None else r(200.0 - b[3]))
    return a if a == b else (a, b)


def followed():
    stop, first, back = "never triggered: stop first", "never triggered: TP1 first", "never triggered: price did not come back"
    wait, up = (101.0, 101.4, 100.6, 101.0), (101.0, 101.5, 100.5, 101.0)
    cases = [
        ("bar 1 at the stop ends it, even if it also reached TP1", ((100.0, 104.0, 98.0, 101.0),), (stop, None, 1, None)),
        ("bar 1 at TP1 ends it", ((100.0, 104.0, 98.1, 101.0),), (first, None, 1, None)),
        ("bar 1 can't start it, though it trades at the price", ((101.0, 101.5, 99.0, 101.0), *[up] * 5), (back, None, 6, None)),
        ("bar 2 that opens at the stop", (wait, (98.0, 101.0, 97.0, 100.0)), (stop, None, 2, None)),
        ("bar 2 that opens at TP1, then falls to the price", (wait, (104.0, 104.5, 99.0, 100.0)), (first, None, 2, None)),
        ("bar 2 that trades at TP1 and not at the price", (wait, (101.0, 104.0, 100.1, 102.0)), (first, None, 2, None)),
        ("bar 6 is the last that can start it", (*[wait] * 5, (101.0, 101.4, 100.0, 101.0)), ("expired", 0.5, 42, 100.0)),
        ("and after it price did not come back", (*[wait] * 6, (101.0, 101.4, 99.0, 101.0)), (back, None, 6, None)),
        ("it starts at the price, inside the bar", (wait, (101.0, 101.4, 99.9, 101.0)), ("expired", 0.5, 42, 100.0)),
        ("a bar that opens better starts it at that open; R stays the distance shown", (wait, (99.0, 101.0, 98.5, 101.0)),
         ("expired", 1.0, 42, 99.0)),
        ("started inside a bar that also trades the stop: stopped at the stop", (wait, (101.0, 103.0, 97.0, 99.0)), ("stopped", -1.0, 2, 100.0)),
        ("started inside a bar whose high reached TP1 but not its close: not counted there", (wait, (101.0, 104.5, 99.9, 101.0)),
         ("expired", 0.5, 42, 100.0)),
        ("its close at TP1 counts: half off, and the rest at the start later",
         (wait, (101.0, 104.5, 99.9, 104.0), (104.0, 104.0, 100.0, 101.0)), ("TP1", 1.0, 3, 100.0)),
        ("its close past TP2 is TP2", (wait, (101.0, 106.5, 99.9, 106.0)), ("TP2", 2.5, 2, 100.0)),
        ("started at an open: that bar's high counts", (wait, (100.0, 104.0, 99.0, 101.0), (101.0, 106.0, 100.5, 103.0)), ("TP2", 2.5, 3, 100.0)),
        ("started at an open: stop and TP1 in that bar is stopped", (wait, (99.0, 104.0, 98.0, 101.0)), ("stopped", -0.5, 2, 99.0)),
        ("a later bar with both is stopped", (wait, (100.0, 101.0, 99.0, 101.0), (101.0, 104.0, 98.0, 101.0)), ("stopped", -1.0, 3, 100.0)),
        ("a bar that opens past the stop leaves at its open", (wait, (100.0, 101.0, 99.0, 101.0), (97.0, 99.0, 96.0, 98.0)),
         ("stopped", -1.5, 3, 100.0)),
        ("TP1 and TP2 in one bar", (wait, (100.0, 101.0, 99.0, 101.0), (101.0, 106.0, 100.5, 105.0)), ("TP2", 2.5, 3, 100.0)),
        ("after TP1 the stop is the start, from the next bar on: the bar of TP1 may trade there",
         (wait, (100.0, 104.0, 99.0, 101.0), (101.0, 102.0, 100.0, 101.0)), ("TP1", 1.0, 3, 100.0)),
        ("after TP1 a bar that opens below the start leaves at its open",
         (wait, (100.0, 104.0, 99.0, 101.0), (99.0, 102.0, 98.5, 101.0)), ("TP1", 0.75, 3, 100.0)),
        ("after TP1 the rest comes off at bar 42's close", (wait, (100.0, 104.0, 99.5, 101.0)), ("TP1", 1.25, 42, 100.0)),
        ("nothing reached by bar 42: expired at its close", (wait, (100.0, 101.0, 99.5, 101.0)), ("expired", 0.5, 42, 100.0)),
    ]
    for name, rows, want in cases:
        got = after(*rows)
        ok(name, got == want, (got, want))
    got = after(wait, (100.0, 101.0, 99.0, 101.0), (101.0, 104.0, 100.5, 103.0), tp2=None)
    ok("with no TP2 all of it comes off at TP1", got == ("TP1", 2.0, 3, 100.0), got)
    late = after(*[wait] * 2, *[(100.0, 100.4, 99.6, 100.0)] * 39, (100.0, 103.0, 99.0, 102.0), (102.0, 110.0, 90.0, 95.0))
    ok("bar 42 is the last that counts", late == ("expired", 1.0, 42, 100.0), late)
    got = S.follow(bars([QUIET, wait, (99.0, 101.0, 98.5, 101.0)]), 0, 1, 100.0, 98.0, 104.0, 106.0)
    ok("while it is open it says where it started", got == ("open", None, None, 99.0), got)
    S.STOP_MOVES = False
    got = after(wait, (100.0, 104.0, 99.0, 101.0), (101.0, 102.0, 100.0, 101.0), (101.0, 102.0, 98.0, 99.0))
    S.STOP_MOVES, S.COMES_BACK = True, False
    two = after(wait, (101.0, 101.5, 100.5, 101.0)), after(wait, (98.0, 101.5, 97.5, 101.0))
    S.COMES_BACK = True
    ok("the neighbour whose stop stays loses the rest there", got == ("TP1", 0.5, 4, 100.0), got)
    ok("the neighbour that starts at bar 2's open does so whatever the price, but not past the stop",
       two == (("expired", 0.0, 42, 101.0), (stop, None, 2, None)), two)


def second(b, i, way, price, stop, tp1, tp2, life=42):
    """What follows a study, read again from DESIGN.md's words in another way: as a long, from a list of the prices each bar shows in order."""
    turn = lambda x: x if way > 0 or x is None else -x  # noqa: E731
    price, stop, tp1, tp2 = map(turn, (price, stop, tp1, tp2))

    def bar(k):
        o, h, lo, c = b[i + k][1:]
        return (o, h, lo, c) if way > 0 else (-o, -lo, -h, -c)
    one, start = price - stop, None
    _, h, lo, _ = bar(1)
    if lo <= stop or h >= tp1:
        return "never triggered: " + ("stop first" if lo <= stop else "TP1 first"), None, i + 1, None
    for k in range(2, 7):
        o, h, lo, c = bar(k)
        if o <= stop or o >= tp1:
            return "never triggered: " + ("stop first" if o <= stop else "TP1 first"), None, i + k, None
        if min(o, lo) <= price:
            start = min(o, price)
            shows = [("open", o), ("low", lo), ("high", h)] if o <= price else [("low", lo), ("high", c)]
            break
        if h >= tp1:
            return "never triggered: TP1 first", None, i + k, None
    if start is None:
        return "never triggered: price did not come back", None, i + 6, None
    won, rest, guard, name = 0.0, 1.0, stop, "stopped"
    while True:
        after_bar = guard
        for what, p in shows:
            if what != "high" and p <= guard:
                return name, (won + rest * ((p if what == "open" else guard) - start)) / one, i + k, turn(start)
            if what == "high" and name == "stopped" and p >= tp1:
                if tp2 is None:
                    return "TP1", (tp1 - start) / one, i + k, turn(start)
                won, rest, after_bar, name = (tp1 - start) / 2, 0.5, start, "TP1"
            if what == "high" and name == "TP1" and p >= tp2:
                return "TP2", (won + rest * (tp2 - start)) / one, i + k, turn(start)
        guard = after_bar
        if k == life:
            return "expired" if name == "stopped" else name, (won + rest * (c - start)) / one, i + k, turn(start)
        k += 1
        o, h, lo, c = bar(k)
        shows = [("open", o), ("low", lo), ("high", h)]


def read_again(seed):
    """follow() against second() on made-up bars, one series of them in whole numbers, where prices tie."""
    g, bad, ways = random.Random(seed), [], set()
    for coarse in (False, True):
        b, p = [], 100.0
        for k in range(3000):
            o, x = p, [p := p * math.exp(g.gauss(0, 0.006)) for _ in range(4)]
            b.append((MON + k * L.BAR, *(round(2 * v) if coarse else v for v in (o, max(o, *x), min(o, *x), p))))
        for _ in range(12000):
            i, way, c = g.randrange(5, 2950), g.choice((1, -1)), None
            c = b[i][4]
            r = max(1, round(c * g.choice((0.003, 0.01, 0.03)))) if coarse else c * g.choice((0.003, 0.006, 0.012, 0.03))
            one = c + way * (max(1, round(r * g.choice((1, 1.5, 2, 3)))) if coarse else r * g.choice((1, 1.5, 2, 3)))
            two = None if g.random() < 0.25 else one + way * (max(1, round(r)) if coarse else r * g.choice((0.3, 1, 2)))
            x, y = S.follow(b, i, way, c, c - way * r, one, two), second(b, i, way, c, c - way * r, one, two)
            ways.add(x[0])
            if x[0] != y[0] or x[2] != y[2] or any(
                    u != v and (u is None or v is None or abs(u - v) > 1e-9) for u, v in ((x[1], y[1]), (x[3], y[3]))):
                bad.append((x, y))
    return bad, ways


# ---- stored bars before 2025: looks only ------------------------------------------------------------------------------
def stored(asset):
    """Every look on an asset's stored bars before 2025: how many studies, whether each is in order, and whether an engine that never saw a later
    bar says the same. Nothing here is followed."""
    b, majors = H.load(asset), [H.engine(H.load(a)) for a in ("BTC", "ETH")]
    first, weeks = H.window(b)
    e, did, count, wrong, kept = L.Engine(), [], 0, [], {}
    ask = set(random.Random(asset).sample(range(S.WARM, len(b)), 6))
    for i, x in enumerate(b):
        did = (did + [e.add(x)])[-S.BACK:]
        q = S.look(e, did, *majors)
        if i in ask:
            kept[i] = q
        if q["why"]:
            continue
        count += first <= i < first + H.WEEK * weeks
        s, last = q["side"], b[i - q["back"] + 1:i + 1]
        fine = (q["price"] == x[4] and (q["price"] - q["stop"]) * s > 0.002 * q["price"]
                and (q["tp1"] - q["price"]) * s / q["risk"] >= 1 + q["fee"] - 1e-9
                and (q["tp2"] is None or (q["tp2"] - q["tp1"]) * s > 0) and all((y[3] > q["stop"]) if s > 0 else (y[2] < q["stop"]) for y in last)
                and 1 <= q["count"] <= S.READ and (q["price"] - q["level"]) * s > 0 and i >= S.WARM)
        if not fine:
            wrong.append((i, q))
    for i, q in kept.items():
        alone, did = L.Engine(), []
        for x in b[:i + 1]:
            did = (did + [alone.add(x)])[-S.BACK:]
        if S.look(alone, did, *(H.engine(H.load(a)[:i + 1 + len(H.load(a)) - len(b)]) for a in ("BTC", "ETH"))) != q:
            wrong.append((i, "another answer without the later bars"))
    return asset, count, wrong, b[-1][0], b[first][0], weeks


# ---- the history test's figures ---------------------------------------------------------------------------------------
def less(q):
    return q["gross"] - q["fee"]


def figures():
    known = [(0.025, 45, 2.0141), (0.025, 5, 2.5706), (0.001, 45, 3.2815), (0.05, 10, 1.8125), (0.0005, 30, 3.6460)]
    ok("Student's t is the tables'", all(abs(H.student(o, d) - x) < 2e-4 for o, d, x in known), [H.student(o, d) for o, d, _ in known])
    v, m = [1.0, -1.0, 2.0, 0.0, -1.0, 3.0], [1, 1, 2, 2, 3, 3]                          # mean 2/3; months' sums less the mean: -4/3, 2/3, 2/3
    a = H.average(v, m)
    ok("a month is one group in the range", abs(a["se"] - math.sqrt(3 / 2 * (16 + 4 + 4) / 9) / 6) < 1e-12 and abs(a["mean"] - 2 / 3) < 1e-12
       and abs(a["hi"] - a["mean"] - 4.3027 * a["se"]) < 1e-3, a)
    b = H.average(v, m, [-3.0, 3.0, 0.0])
    ok("the wrong weeks' spread is used where it is larger, and only there", b["se"] == 3.0 and H.average(v, m, [0.1, 0.0])["se"] == a["se"], b)
    g = random.Random(4)
    qs = [dict(count=g.randrange(1, 7), gross=g.gauss(0.1, 1.5), fee=0.04, month=g.randrange(9)) for _ in range(200)]
    x, y = [k["count"] for k in qs], [less(k) for k in qs]
    line, groups = statistics.linear_regression(x, y), lambda f: math.sqrt(9 / 8 * sum(  # noqa: E731
        sum(f(k) for k in qs if k["month"] == m) ** 2 for m in range(9)))
    wide, off = statistics.pvariance(x) * 200, lambda k: less(k) - line.intercept - line.slope * k["count"]  # noqa: E731
    a, se = H.rise(qs), groups(lambda k: (k["count"] - statistics.fmean(x)) * off(k) / wide)
    ok("the slope is least squares, its error the months'", abs(a["mean"] - line.slope) < 1e-12 and abs(a["se"] - se) < 1e-12
       and abs(H.slope(200, sum(x), sum(k * k for k in x), sum(y), sum(p * q for p, q in zip(x, y))) - line.slope) < 1e-12
       and abs(a["hi"] - a["mean"] - 2.3060 * se) < 1e-4 and abs(H.rise(qs, [-9.0, 9.0])["se"] - 9 * math.sqrt(2)) < 1e-12, a)
    one, two = [k for k in qs if k["count"] > 3], [k for k in qs if k["count"] <= 3]
    m, n2 = statistics.fmean(map(less, one)), statistics.fmean(map(less, two))
    a, se = H.difference(one, two), groups(lambda k: (less(k) - m) / len(one) if k["count"] > 3 else (n2 - less(k)) / len(two))
    ok("the difference of two groups, and its error by the same months", abs(a["mean"] - (m - n2)) < 1e-12 and abs(a["se"] - se) < 1e-12
       and abs(H.difference(one, two, [-9.0, 9.0])["se"] - 9 * math.sqrt(2)) < 1e-12, (a, se))
    q = lambda k, month: dict(asset="BTC", event=k, month=month)  # noqa: E731
    ok("30 different events in 6 months are enough; 29, or 5 months, or one event 30 times are not",
       [H.enough([q(a * k, k % m) for k in range(many)]) for a, m, many in ((1, 6, 30), (1, 6, 29), (1, 5, 30), (0, 6, 30))]
       == [True, False, False, False] and H.enough([dict(q(k // 2, k % 6), asset=H.TEN[k % 2]) for k in range(30)]))
    ok("the break-even rate is DESIGN.md's: (1 + fees) / (1 + reward), in R", abs(S.break_even(100.0, 98.0, 104.0) - (1 + 0.04) / 3) < 1e-12
       and abs(S.break_even(100.0, 102.0, 96.0) - 1.04 / 3) < 1e-12 and abs(S.break_even(100.0, 98.0, 104.0, half=True) - 1.04 / 2) < 1e-12)
    day = {a: dict(why=None) for a in S.ORDER}
    got = [S.shown(x) for x in (dict(reversed(day.items())), day | dict(BTC=dict(why="x")), {}, dict(ZEC=dict(why=None)))]
    ok("three are shown at most, in the fixed order", got == [["BTC", "ETH", "SOL"], ["ETH", "SOL", "HYPE"], [], ["ZEC"]], got)


def true_ranges(b, z):
    return statistics.fmean(max(b[x][2], b[x - 1][4]) - min(b[x][3], b[x - 1][4]) for x in range(z - 13, z + 1))


# ---- the history test's own work --------------------------------------------------------------------------------------
def spoiled(seed):
    """The small made-up market with flat bars and freak wicks in it, so that rule 3 and the check on freak bars have something to do."""
    market, g = H.made_up(seed, steps=3), random.Random(seed)
    for b in market.values():
        for _ in range(8):
            i = g.randrange(600, len(b) - 60)
            b[i] = (b[i][0], *[b[i - 1][4]] * 4)
            i = g.randrange(600, len(b) - 60)
            t, o, h, lo, c = b[i]
            b[i] = (t, o, 2.4 * max(o, c), lo, c)
    return market


def at_look(b, i, way, price, stop, tp1, tp2):
    """R counted from the look's own close: second() on the same bars behind two that let it in at the price."""
    pre = [b[i], (0, *[price + way * 1e-9] * 4), (0, price, *[price] * 3)]                    # bar 1 waits, bar 2 opens at the price
    return second(pre + b[i + 1:i + 60], 0, way, price, stop, tp1, tp2, life=S.LIFE + 2)[1]


def log_again(asset, b, majors):
    """One asset's log, made again from DESIGN.md: a look at every close, six daily runs, each with one open study at most."""
    first, weeks = H.window(b)
    e, did, free, out, why = L.Engine(), [], [0] * 6, [], Counter()
    wild = lambda x: x[2] > 2 * max(x[1], x[4]) or x[3] < min(x[1], x[4]) / 2  # noqa: E731
    for i, x in enumerate(b[:first + 42 * weeks]):
        did.append(e.add(x))
        if i < first:
            continue
        q = S.look(e, did[-6:], *majors)
        why[q["why"] or "a study"] += 1
        if q["why"] or i < free[i % 6]:
            continue
        at = q["side"], q["price"], q["stop"], q["tp1"], q["tp2"]
        outcome, r, end, start = second(b, i, *at)
        free[i % 6] = end
        made = {f"a {v['event']}" if v["event"] != "hunt" else "a hunt of a day level" if "day" in v["name"] else
                "a hunt of a week level" if "week" in v["name"] else "a hunt of equal highs or lows" for v in q["events"]}
        opened, closes = time.gmtime(x[0]), time.gmtime(x[0] + L.BAR)
        rows = {"all", asset, time.strftime("look at %H:%M UTC", closes), time.strftime("%Y", opened), f"count {q['count']}",
                *(f"made by {k}" for k in made), *(f"{p}: {'agrees' if q['parts'][p] == 1 else 'does not'}" for p in S.PARTS[:6])}
        out.append(dict(asset=asset, i=i, event=i - q["back"], prices=at, outcome=outcome, r=r, end=end, start=start, rows=rows,
                        once=at_look(b, i, *at), month=opened.tm_year * 12 + opened.tm_mon, year=opened.tm_year,
                        odd=any(map(wild, b[i + 1:end + 1])), fee=0.0008 * at[1] / abs(at[1] - at[2]), count=q["count"], atr=true_ranges(b, i)))
    return out, why


def away_again(b, log, k):
    """One wrong week of one asset's log: {row: results after fees}, the outcomes, and the pairs of count and result."""
    first, weeks = H.window(b)
    got, ways, pairs = defaultdict(list), Counter(), []
    for q in log:
        j = first + (q["i"] - first + 42 * k) % (42 * weeks)
        if S.readable(b, j):
            continue
        way, price, *to = q["prices"]
        c = b[j][4]
        to = [None if x is None else c + (x - price) * true_ranges(b, j) / q["atr"] for x in to]
        if min(x for x in to if x is not None) <= 0:
            continue
        outcome, r, *_ = second(b, j, way, c, *to)
        ways[outcome] += 1
        got["at once"].append(at_look(b, j, way, c, *to) - q["fee"])
        if r is not None:
            pairs.append((q["count"], r - q["fee"]))
            for row in q["rows"]:
                got[row].append(r - q["fee"])
    return got, ways, pairs


def less_fees(q):
    return q["r"] - q["fee"]


def logged():
    """The log and every line of the report, worked out again another way."""
    market, two = spoiled(6), ("BTC", "LINK")
    majors = [H.engine(market[a]) for a in ("BTC", "ETH")]
    parts, log, why = [], [], Counter()
    for a in two:
        parts.append(H.work((a, market[a], market["BTC"], market["ETH"], {}, True)))
        theirs, (mine, found), bad = sorted(parts[-1]["log"], key=lambda q: q["i"]), log_again(a, market[a], majors), []
        why += found
        for x, y in zip(mine, theirs):
            same = all(x[k] == y[k] for k in ("i", "event", "outcome", "end", "odd", "count", "year", "month")) and x["rows"] == set(y["rows"])
            near = zip((*x["prices"], x["r"], x["start"], x["fee"], x["once"]),
                       (y[k] for k in ("side", "price", "stop", "tp1", "tp2", "gross", "start", "fee", "once")))
            if not same or any(u != v and (None in (u, v) or abs(u - v) > 1e-7) for u, v in near):
                bad.append((x, y))
        ok(f"made-up {a}, flat and freak bars in it: every study of the log is the look's, followed as the second reading does, in its own rows",
           not bad and len(mine) == len(theirs) > 500, bad[:1] or (len(mine), len(theirs)))
        log += mine
    ok("made-up: some of them met a freak bar", sum(q["odd"] for q in log) > 5, sum(q["odd"] for q in log))
    res = H.gather(parts)
    near = [dict(n=1000 + k, months=46, mean=k / 100, se=1.0, lo=k / 100 - 1, hi=k / 100 + 2) for k in range(-3, 9)]
    wants, text = report_again(market, two, log, near), "\n" + H.report(res, near) + "\n"
    wants += [f"\nSo: {H.label(H.judge(res, near))}\n", f"\n{why.total():,} looks, and what each found:\n",
              f"({why['a study'] - len(log):,} more left out: ", *(f"\n  {k:62s} {v / why.total():6.1%}\n" for k, v in why.items())]
    missing = [w for w in wants if w not in text]
    ok(f"made-up: {len(wants)} lines and figures of the report, each worked out again another way", not missing and len(wants) > 65, missing[:3])
    judge, said, one_yes = H.judge, [], ((True, False, False), (False, True, False), (False, False, True))
    for yes in one_yes:
        H.judge = lambda *a: dict(judge(*a), needs=-9.0, yes=yes, checks=dict(one=True, two=False))
        said.append([x.endswith("YES") for x in H.report(res, near).splitlines() if x.endswith((": YES", ": no"))])
    H.judge = judge
    ok("each answer stands on its own line of the report", said == [[a, True, True, False, b, c] for a, b, c in one_yes], said)
    saved = json.loads(json.dumps(H.keep(res, near), allow_nan=False))
    bad = [r for r, a in saved["rows"].items() if a and f"\n{r:44s} n={a['n']:6d}  {a['mean']:+.3f}R [{a['lo']:+.3f}, {a['hi']:+.3f}]  "
           f"wrong weeks {a['wrong']:+.3f}R\n" not in text]
    ok("made-up: --save's file is JSON, with the report's figures, every study and each wrong week", not bad and saved["rows"]["all"]
       and saved["near"] == near and len(saved["log"]) == len(log) and saved["away"] == H.away(res, "all")
       and saved["slopes"] == res["slopes"] and len(saved["away"]) == len(saved["slopes"]) == 125, bad[:3])
    short = H.report(H.gather([dict(p, log=p["log"][:9]) for p in parts]))
    ok("made-up: a log that is too short is insufficient, with no average", short.endswith("\nSo: insufficient") and "R [" not in short, short)
    ideas = H.ideas(res, near)
    listed = [tuple(r) for r in csv.reader(open(HERE / "IDEAS.csv", newline="")) if r[3] == "2021 to 2024, 10 assets"]
    ok("made-up: the lines for IDEAS.csv are the list's own, in its order", [x[:4] for x in ideas] == [r[:4] for r in listed]
       and all(len(x) == 9 and x[8] == "RESULTS.md" for x in ideas), ideas[:2])
    lines, bad = {x[2]: tuple(x[4:8]) for x in ideas}, []
    named = [("The full rules", "all"), *((f"The full rules, only: {r}", r) for r in H.ROWS if r[:5] in ("look ", "made ", "count")),
             *((f"The full rules, only where it agrees: {p}", f"{p}: agrees") for p in S.PARTS[:6]),
             *((f"The full rules, only where it does not agree: {p}", f"{p}: does not") for p in S.PARTS[:6])]
    for name, r in named:
        k, m, lo, hi = lines[name]
        want = f"\n{r:44s} n={k:6d}  " + ("insufficient" if m == "insufficient" else f"{m}R [{lo}, {hi}]")
        bad += [] if want in text or (k == 0 and r not in res["rows"]) else [want]
    bad += [name for (name, _), a in zip(H.NEIGHBOURS, near)
            if lines[f"Neighbour: {name}"] != (a["n"], *(f"{a[k]:+.3f}" for k in ("mean", "lo", "hi")))]
    ok("made-up: each line for IDEAS.csv holds the figures of the report's own row", not bad, bad[:3])
    for p in parts:
        for q in p["log"]:
            q["gross"] = None if q["gross"] is None else q["gross"] - 1.0
    ok("made-up: where the whole range is below zero the report says that it lost money",
       "\nSo: no measured edge, and it lost money after fees\n" in H.report(H.gather(parts)))


def report_again(market, two, log, near) -> list:
    """What the report must say of this log, by DESIGN.md: each line whole, or the part of it that holds figures."""
    closed, wants = [q for q in log if q["r"] is not None], []
    copies = [[away_again(market[a], [q for q in log if q["asset"] == a], k) for a in two] for k in range(8, 133)]
    mean = {}
    for r in {"at once"}.union(*(q["rows"] for q in log)):
        mean[r] = [statistics.fmean(v) for v in ([x for got, *_ in w for x in got.get(r, ())] for w in copies) if v]

    def row(name, qs, value=less_fees, wrong=None):
        if len({(q["asset"], q["event"]) for q in qs}) < 30 or len({q["month"] for q in qs}) < 6:
            return wants.append(f"\n{name:44s} n={len(qs):6d}  insufficient\n")
        a = H.average([value(q) for q in qs], [q["month"] for q in qs], wrong)
        wants.append(f"\n{name:44s} n={len(qs):6d}  {a['mean']:+.3f}R [{a['lo']:+.3f}, {a['hi']:+.3f}]"
                     + (f"  wrong weeks {statistics.fmean(wrong):+.3f}R" if wrong else "") + "\n")
    for name in mean.keys() - {"at once"}:
        row(name, [q for q in closed if name in q["rows"]], wrong=mean[name])
    row("counted from the look itself, all logged", log, lambda q: q["once"] - q["fee"], mean["at once"])
    row("with twice the fees", closed, lambda q: q["r"] - 2 * q["fee"])
    row("without its five best", sorted(closed, key=less_fees)[:len(closed) - 5])

    def range_of(value, share, wrong):
        """A figure's 95% range from what each closed study adds to it: by months, or by the wrong weeks where those lie further apart."""
        by = defaultdict(float)
        for q in closed:
            by[q["month"]] += share(q)
        se = max(math.sqrt(len(by) / (len(by) - 1) * sum(x * x for x in by.values())), statistics.stdev(wrong))
        return value - H.student(0.025, len(by) - 1) * se, value + H.student(0.025, len(by) - 1) * se
    for p in S.PARTS[:6]:
        a, b = ([less_fees(q) for q in closed if f"{p}: {w}" in q["rows"]] for w in ("agrees", "does not"))
        d, x, y = statistics.fmean(a) - statistics.fmean(b), statistics.fmean(a), statistics.fmean(b)
        apart = [u - v for u, v in zip(mean[f"{p}: agrees"], mean[f"{p}: does not"])]
        lo, hi = range_of(d, lambda q: (less_fees(q) - x) / len(a) if f"{p}: agrees" in q["rows"] else (y - less_fees(q)) / len(b), apart)
        wants.append(f"\n  {'the difference':51s}  {d:+.3f}R [{lo:+.3f}, {hi:+.3f}]  wrong weeks {statistics.fmean(apart):+.3f}R\n")
    ways, wrong = Counter(q["outcome"] for q in log), sum((c[1] for w in copies for c in w), Counter())
    wants += [f"\n  {k:62s} {v / len(log):6.1%}  wrong weeks {wrong[k] / sum(wrong.values()):6.1%}\n" for k, v in ways.items()]
    met = [q for q in closed if q["outcome"] != "expired"]
    came = H.average([float(q["outcome"] in ("TP1", "TP2")) for q in met], [q["month"] for q in met])
    rates = [(0.0008 * q["start"] + abs(q["start"] - q["prices"][2])) / abs(q["prices"][3] - q["prices"][2]) for q in met]
    wants.append(f"\n  TP1 before the stop in {came['mean']:.1%} [{came['lo']:.1%}, {came['hi']:.1%}] of those that met either; "
                 f"from where they started, {statistics.fmean(rates):.1%} needed\n")
    one = H.average([less_fees(q) for q in closed], [q["month"] for q in closed], mean["all"])
    line = lambda v: statistics.linear_regression(*zip(*v))  # noqa: E731
    own, others = line([(q["count"], less_fees(q)) for q in closed]), [line([x for c in w for x in c[2]]).slope for w in copies]
    middle = statistics.fmean(q["count"] for q in closed)
    wide = sum((q["count"] - middle) ** 2 for q in closed)
    lo, hi = range_of(own.slope, lambda q: (q["count"] - middle) * (less_fees(q) - own.intercept - own.slope * q["count"]) / wide, others)
    needs, events = H.student(0.05 / H.IDEAS, one["months"] - 1) * one["se"], len({(q["asset"], q["event"]) for q in closed})
    wants += [f"\n1 money after fees?    {one['mean']:+.4f}R, 95% range [{one['lo']:+.4f}, {one['hi']:+.4f}]: no\n",
              f"\n    above {needs:+.4f}R, the bar with {H.IDEAS} ideas: no\n",
              f"\n2 better than chance?  the whole range above the wrong weeks' {statistics.fmean(mean['all']):+.4f}R: ",
              f"\n3 more agree, better?  {own.slope:+.4f}R for each part more, 95% range [{lo:+.4f}, {hi:+.4f}]; all of it above zero and above "
              f"the wrong weeks' {statistics.fmean(others):+.4f}R: ",
              f"\n  The fees are {statistics.fmean(q['fee'] for q in closed):.4f}R a study\n",
              f"{len(log):,} studies logged", f"{len(closed):,} closed, from {events:,} events in {one['months']} months"]
    wants += [f"\nneighbour: {name:43s} n={a['n']:6d}  {a['mean']:+.3f}R [{a['lo']:+.3f}, {a['hi']:+.3f}]\n"
              for (name, _), a in zip(H.NEIGHBOURS, near)]
    return wants


def answered():
    """The three answers on results made by hand, where each answer is known: one condition at a time."""
    def judged(change=lambda q: None, wrong=(0.0,) * 125, slopes=(0.0,) * 125, near=None):
        rows = defaultdict(list)
        for k in range(960):                      # six assets, 48 months; 0.4R after fees, and 0.05R more for each part that agrees
            q = dict(asset=H.TEN[k % 6], event=k, at=k % 48, month=2021 * 12 + 1 + k % 48, year=2021 + k % 48 // 12, count=1 + k % 4,
                     gross=0.45 + 0.05 * (k % 4), fee=0.05, odd=k % 7 == 0, four=k // 48 % 6 == 4)
            change(q)
            for r in ("all", q["asset"], *(["look at 16:00 UTC"] if q["four"] else [])):
                rows[r].append(q)
        return H.judge(dict(rows=rows, weeks=[{"all": (900, x)} for x in wrong], slopes=list(slopes)), near)["yes"]

    def only(key, values, inside=9.0, outside=-1.0):
        return lambda q: q.update(gross=inside if q[key] in values else outside)

    def near(k):
        return [dict(mean=0.1, hi=1.0)] * k + [dict(mean=-0.1, hi=1.0)] * (12 - k)
    zeros, half_years = [0.0] * 123, lambda x: lambda q: q.update(gross=0.15 + x * (q["at"] // 6 % 2 * 2 - 1))  # noqa: E731
    big_three = lambda q: q.update(gross=dict(BTC=-1.0, ETH=-1.0, SOL=0.5).get(q["asset"], 9.0))  # noqa: E731

    def few(q):                                                # DOGE and ADA keep 20 studies each, below zero
        a = "BTC" if q["asset"] in ("DOGE", "ADA") and q["event"] >= 120 else q["asset"]
        q.update(asset=a, gross=9.0 if a in ("BTC", "ETH", "BNB") else -1.0)
    cases = [("everything holds", judged(near=near(12)), (True, True, True)),
             ("3 of 6 assets above zero are too few", judged(only("asset", H.TEN[:3])), (False, True, None)),
             ("4 of 6 are enough", judged(only("asset", H.TEN[:4])), (True, True, None)),
             ("one year carries it", judged(only("year", (2022,), 9.0, 0.04)), (False, True, None)),
             ("one bad year is allowed", judged(only("year", (2022, 2023, 2024))), (True, True, None)),
             ("BTC, ETH and SOL together are below zero", judged(big_three), (False, True, None)),
             ("one of the three below zero is allowed", judged(only("asset", H.TEN[1:])), (True, True, None)),
             ("assets with too few studies have no vote", judged(few), (True, True, None)),
             ("no study in the 16:00 run", judged(lambda q: q.update(four=False)), (False, True, None)),
             ("the 16:00 run is below zero", judged(only("four", (False,))), (False, True, None)),
             ("the studies that met a freak bar carry it", judged(only("odd", (True,), 5.0, 0.04)), (False, True, None)),
             ("7 of 12 neighbours above zero are too few", judged(near=near(7)), (False, True, True)),
             ("8 of 12 are enough", judged(near=near(8)), (True, True, True)),
             ("above zero and above chance, but not by what 65 ideas ask", judged(half_years(0.28)), (False, True, None)),
             ("the range reaches down to the wrong weeks", judged(half_years(1.0)), (False, False, None)),
             ("the wrong weeks lie far apart", judged(wrong=[-9.0, 9.0] + zeros), (False, False, True)),
             ("the whole range just above the wrong weeks", judged(wrong=[0.458] * 125), (True, True, True)),      # it begins at 0.4586R
             ("not quite", judged(wrong=[0.459] * 125), (True, False, True)),
             ("the slope just above the wrong weeks'", judged(slopes=[0.0499] * 125), (True, True, True)),
             ("not quite, either", judged(slopes=[0.0501] * 125), (True, True, False)),
             ("the wrong weeks' slopes lie far apart", judged(slopes=[-1.0, 1.0] + zeros), (True, True, False)),
             ("a slope below zero is no", judged(lambda q: q.update(count=5 - q["count"]), slopes=[-1.0] * 125), (True, True, False))]
    bad = [(name, got, want) for name, got, want in cases if any(w is not None and g != w for g, w in zip(got, want))]
    ok(f"the three answers on {len(cases)} sets of results made by hand", not bad, bad)
    says = lambda hi, *yes: H.label(dict(one=dict(hi=hi), yes=yes))  # noqa: E731
    got = says(0.2, True, True, False), says(-0.01, False, False, False), says(0.1, True, False, True)
    ok("'positive so far' is not the history test's to give", got == (
        "positive on 2021 to 2024; 2025 and 2026 decide", "no measured edge, and it lost money after fees", "no measured edge"), got)
    many = [H.dry([(k < inside, k < yes, off + 0.1 * (-1) ** k) for k in range(10)]) for inside, yes, off in (
        (8, 1, 0.024), (8, 1, -0.024), (7, 0, 0.0), (10, 2, 0.0), (10, 0, 0.026), (10, 0, -0.026))]
    ok("the dry run's mark: 8 of 10 with minus the fees in range, one yes at most, and the ten averages together within 0.025R of minus the fees",
       [x.rsplit(": ", 1)[1] for x in many] == ["passed"] * 2 + ["NOT PASSED"] * 4 and "in 8 of 10" in many[0] and "+0.0240R" in many[0], many)


def neighbours():
    """Each neighbour's settings as the modules have them while its job runs, and that they are put back; then what run() hands out."""
    third = 1 / 3
    want = {"swing of 2 bars": dict(SWING=2), "swing of 4 bars": dict(SWING=4),
            "zones 1/3 ATR wide": dict(ZONE_ATR=third), "zones 2/3 ATR wide": dict(ZONE_ATR=2 * third),
            "stops 1/15 and 1/3 ATR past their level": dict(WICK_STOP_ATR=0.2 * third, ZONE_STOP_ATR=third),
            "stops 2/15 and 2/3 ATR past their level": dict(WICK_STOP_ATR=0.4 * third, ZONE_STOP_ATR=2 * third),
            "at most 28 bars": dict(LIFE=28), "at most 56 bars": dict(LIFE=56),
            "TP1 pays 2/3R or more": dict(MIN_PAYS=2 * third), "TP1 pays 4/3R or more": dict(MIN_PAYS=4 * third),
            "starts at bar 2's open, whatever the price": dict(COMES_BACK=False), "the stop stays where it was after TP1": dict(STOP_MOVES=False)}

    def now():
        return {k: float(v) for m in (S, L) for k, v in vars(m).items() if k.isupper() and isinstance(v, (int, float))}
    fixed, kept, bad, jobs = now(), (H.studies, H.engine), [], []

    class Hand:
        def map(self, f, todo, chunk):
            jobs.append((f, todo))
            two = [dict(asset="BTC", t=k, month=k, rows=["all"], gross=1.0, fee=0.25) for k in (1, 2)]
            return [dict(log=two, why=Counter())] * len(todo)
    try:
        H.studies, H.engine = (lambda *a: now()), (lambda b: None)
        for name, change in H.NEIGHBOURS:
            moved = {k: v for k, v in H.work((None, None, None, None, change, False)).items() if v != fixed[k]}
            if moved.keys() != want[name].keys() or any(abs(moved[k] - v) > 1e-12 for k, v in want[name].items()) or now() != fixed:
                bad.append((name, moved))
        ok("each neighbour changes its own setting and no other while it runs, and leaves none behind",
           not bad and [a for a, _ in H.NEIGHBOURS] == list(want), bad)
        got = H.run({a: f"{a}'s bars" for a in H.TEN}, Hand())
    finally:
        H.studies, H.engine = kept
    try:
        H.work((None, None, None, None, dict(SWING=2, SWNG=3), False))
        said = "nothing"
    except ValueError as e:
        said = str(e)
    ok("a setting that neither module has is refused, and changes nothing", said.startswith("not a setting") and now() == fixed, said)
    good = [[(a, f"{a}'s bars", "BTC's bars", "ETH's bars", c, not c) for a in H.TEN] for c in ({}, *(c for _, c in H.NEIGHBOURS))]
    ok("run() gives every asset its own bars and BTC's and ETH's: first the rules with their wrong weeks, then the twelve neighbours in order, "
       "each one's average after fees", [t for _, t in jobs] == good and all(f is H.work for f, _ in jobs) and len(got[1]) == 12
       and all((a["n"], a["months"], a["mean"]) == (20, 2, 0.75) for a in got[1]), got[1])
    short = with_settings(dict(LIFE=28), lambda: S.follow(bars([QUIET, (101.0, 101.4, 100.6, 101.0), *[(100.0, 101.4, 99.6, 101.0)] * 60]),
                                                          0, 1, 100.0, 98.0, 104.0, 106.0))
    ok("with 28 bars at most it comes off at bar 28's close", short == ("expired", 0.5, 28, 100.0), short)
    poor = with_settings(dict(MIN_PAYS=4 / 3), lambda: seen(levels=[pool(100.0 + 1.2 * 1.5 + 0.08)]))
    ok("with TP1 to pay 1.33R, one that pays 1.2R is no study, and has a reason", poor["why"] == "TP1 pays too little", poor)


def next_door(which):
    """Whether each neighbour's one change reaches the rules and the engine, and is undone after it. On 30 weeks of a made-up asset."""
    market = {a: b[:1900] for a, b in H.made_up(5, steps=3).items() if a in ("BTC", "ETH", "SOL")}
    names = {k: m for _, change in H.NEIGHBOURS for k in change for m in (S, L) if hasattr(m, k)}
    before, last, H.LAST = {k: getattr(m, k) for k, m in names.items()}, H.LAST, H.day(2021, 10, 25)
    run = lambda change: H.work(("SOL", market["SOL"], market["BTC"], market["ETH"], change, False))["log"]  # noqa: E731
    base, bad = run({}), []
    for name, change in H.NEIGHBOURS[which::2]:
        got = run(change)
        for k, v in change.items():
            setattr(names[k], k, v)
        byhand = run({})
        for k in change:
            setattr(names[k], k, before[k])
        if got != byhand or got == base:
            bad.append(name)
    after = {k: getattr(m, k) for k, m in names.items()}
    H.LAST = last
    return not bad and after == before and len(base) > 100, (bad, after, len(base))


def with_settings(change, f):
    kept = {k: getattr(S, k) for k in change}
    try:
        for k, v in change.items():
            setattr(S, k, v)
        return f()
    finally:
        for k, v in kept.items():
            setattr(S, k, v)


def asked():
    """main(): history only on its own flag, with a link and with its neighbours; nothing stored is read for a made-up market."""
    names = ("load", "made_up", "run", "report", "ideas", "Pool", "judge", "keep")
    kept, given, out, first, there = ({k: getattr(H, k) for k in names}, sys.argv), [], [], [], []

    class None_:
        def __init__(self, n): pass
        def __enter__(self): return self
        def __exit__(self, *a): return False
    with tempfile.TemporaryDirectory() as home:
        new = Path(home) / "new.json"
        try:
            H.load, H.made_up, H.Pool = (lambda a: f"stored {a}"), (lambda s: f"market {s}"), None_
            H.run = lambda m, p, near: (given.append((m, near)), first.append(text.getvalue())) and (
                dict(rows=dict(all=[dict(fee=0.04)])), "near")
            H.report = lambda r, n: there.append(new.exists() and new.read_text()) or "the report"
            H.ideas, H.keep = (lambda r, n: [("a", "line")]), (lambda r, n: n)
            ends = {2: (-0.035, 0.1), 3: (-0.1, -0.045)}                      # the second and third market: minus the fees, -0.04, lies outside
            H.judge = lambda r, n: dict(one=dict(zip(("lo", "hi"), ends.get(len(given), (-0.05, -0.035))), mean=-0.03),
                                        yes=(len(given) == 4, len(given) == 1, True))
            for args in ("--made-up 3 12", "--made-up 3 3 --near", "--history https://link", "", "--made-up 1 1 --history https://link",
                         "--history yes", f"--made-up 5 6 --save {new}", f"--made-up 5 6 --save {new}"):
                given.clear()
                sys.argv, text = ["study_test.py", *args.split()], io.StringIO()
                with redirect_stdout(text), redirect_stderr(io.StringIO()):
                    try:
                        H.main()
                    except (SystemExit, FileExistsError) as e:
                        given.append(getattr(e, "code", "there already"))
                out.append((list(given), text.getvalue()))
            saved = json.loads(new.read_text())
        finally:
            for k, v in kept[0].items():
                setattr(H, k, v)
            sys.argv = kept[1]
    history = [({a: f"stored {a}" for a in H.TEN}, True)]
    ok("main(): a made-up market is not history, history runs with its neighbours and a link, and one of the two must be asked for",
       [x for x, _ in out[:6]] == [[(f"market {k}", False) for k in range(3, 13)], [("market 3", True)], history, [2], [2], [2]], out[:6])
    ok("main(): each says at once whether it is made up or measured, and history ends with the lines for IDEAS.csv", out[0][1].startswith("MADE-UP")
       and out[0][1].endswith(": NOT PASSED\n") and out[2][1].startswith("MEASURED") and "https://link" in out[2][1]
       and out[2][1].endswith("the report\n\nFor IDEAS.csv:\na,line\n") and first[0].startswith("MADE-UP") and first[11].startswith("MEASURED"), out)
    ok("main(): the dry run is ten markets: it counts those with minus the fees in range and those with a yes, and takes their averages together",
       "range in 8 of 10 (8 needed), a yes to question 1 or 2 in 2 (1 allowed), the ten averages together +0.0100R" in out[0][1]
       and "dry run" not in out[1][1], out[:2])
    b = [(k, 2.0) for k in range(200)]
    made = H.made_of(dict(BTC=b))
    ok("history names its Python and hashes each file it is made of and the bars it was given", made.splitlines() == [
        f"Python {sys.version.split()[0]}", *(f"  {hashlib.sha256((HERE / f).read_bytes()).hexdigest()}  {f}" for f in (
            "DESIGN.md", "IDEAS.csv", "levels.py", "study.py", "study_test.py", "later_test.py")),
        f"  {hashlib.sha256(repr(b).encode()).hexdigest()}  BTC, 200 bars"]
       and "  study_test.py\n" in first[11], made)
    ok("main(): --save writes a new file before each report is printed, and one that is there already is refused before anything runs",
       saved == {"5": "near", "6": "near"} and there == [False] * 12 + ['{"5": "near"}', '{"5": "near", "6": "near"}']
       and out[7][0] == ["there already"], (saved, there, out[7]))


def fair():
    """The made-up prices have no drift: a step is its draw, whose variance is s squared, less half of that, so that on average the price itself
    stays where it was. With every draw one above its middle, for 50 bars, and with every draw at it, all of the prices can be worked out."""
    kept, steps, far = H.random, 3, 0.0
    for z, stop in ((1.0, H.day(2021, 1, 1) + 50 * L.BAR), (0.0, H.STOP)):
        still = type("Still", (), dict(gauss=lambda self, m, d: z, random=lambda self: 1 - math.exp(-0.5)))
        try:
            H.random = type("still", (), dict(Random=lambda seed: still()))
            market = H.made_up(1, steps=steps, stop=stop)
        finally:
            H.random = kept
        for b in market.values():
            for t, o, *hlc in b[:50]:
                s = 0.035 / math.sqrt(18) * math.exp(2.4 * z * (1 - 0.95 ** ((t - market["BTC"][0][0]) // L.BAR + 1)))
                d = s * z * (math.sqrt(0.67) + math.sqrt(0.33)) - s * s / 2
                up, down, before = (d + math.sqrt(d * d + s * s)) / 2, (d - math.sqrt(d * d + s * s)) / 2, (steps - 1) * d
                want = max(up, before + up), min(down, before + down), steps * d
                far = max(far, *(abs(math.log(x / o) - w) for x, w in zip(hlc, want)))
    many = [len(market[a]) for a in ("BTC", "AVAX", "LINK")]
    ok("the made-up prices have no drift, each step's high and low follow their law, and each asset has its own dates", far < 1e-9
       and many == [8766, 6840, 6498] and all(b[-1][0] == H.STOP - L.BAR for b in market.values()), (far, many))


def later_years():
    """2025 and 2026 on made-up prices: their looks and weeks, one asset's log and all its wrong weeks worked out again, each answer on results
    made by hand; and that no stored bar can come in."""
    market, whole = H.made_up(6, steps=3, stop=N.STOP), (H.window, H.SHIFTS)
    b, (first, weeks) = market["LINK"], N.window(market["LINK"])
    stamp = lambda t: time.strftime("%Y-%m-%d %H:%M", time.gmtime(t))  # noqa: E731
    says = (f"Looks from 6 January 2025 to the close at 00:00 UTC on 14 September 2026: {weeks} weeks, with {len(N.SHIFTS)} copies, "
            f"{N.SHIFTS[0]} to {N.SHIFTS[-1]} weeks later")
    ok("2025 and 2026: the looks, the weeks and the wrong ones are DESIGN.md's, and every study is over by the last bar",
       (stamp(b[first][0]), stamp(b[first + 42 * weeks][0]), stamp(b[-1][0] + L.BAR)) == ("2025-01-06 00:00", "2026-09-14 00:00", "2026-09-21 00:00")
       and says in re.sub(r"\s+", " ", (HERE / "DESIGN.md").read_text()), says)
    part = N.work(("LINK", b, market["BTC"], market["ETH"], {}, True))
    ok("2025 and 2026: study_test.py keeps its own weeks", (H.window, H.SHIFTS) == whole)
    with N.these_years():
        log, why = log_again("LINK", b, [H.engine(market[a]) for a in ("BTC", "ETH")])
        copies, res = [away_again(b, log, k) for k in range(8, 81)], H.gather([part])
    closed, line = [q for q in log if q["r"] is not None], lambda v: statistics.linear_regression(*zip(*v)).slope
    wrong, slopes = [statistics.fmean(got["all"]) for got, *_ in copies], [line(pairs) for *_, pairs in copies]
    one, own = H.average([less_fees(q) for q in closed], [q["month"] for q in closed], wrong), line([(q["count"], less_fees(q)) for q in closed])
    theirs = [dict(q, gross=q["r"]) for q in closed]
    more = H.rise(theirs, slopes)
    wants = [f"{why.total():,} looks, {len(log):,} studies logged, {len(closed):,} closed, from {len({q['event'] for q in closed}):,} events in 21 "
             "months\n",
             f"\nThe average: {one['mean']:+.3f}R [{one['lo']:+.3f}, {one['hi']:+.3f}]. Above zero and above the wrong weeks' "
             f"{statistics.fmean(wrong):+.3f}R: {'YES' if one['mean'] > max(0, statistics.fmean(wrong)) else 'no'}\n",
             f"\nFor each part more: {own:+.3f}R [{more['lo']:+.3f}, {more['hi']:+.3f}]. Above zero and above the wrong weeks' "
             f"{statistics.fmean(slopes):+.3f}R: "
             f"{'YES' if own > max(0, statistics.fmean(slopes)) else 'no'}\n"]
    wants += ["\n" + H.line(r, [q for q in theirs if r in q["rows"]], [statistics.fmean(got[r]) for got, *_ in copies if got.get(r)]) + "\n"
              for r in ("all", "2025", "2026", *(r for r in H.ROWS if not r.isdigit()))]
    text = N.report(res) + "\n"
    ok("2025 and 2026: one asset's log and its 73 wrong weeks, each figure worked out again another way",
       not [w for w in wants if w not in text] and len(log) > 300, (text[:700], wants))

    def judged(up, wrong, more, slopes, many=960):
        qs = [dict(asset="BTC", event=k, month=k % 20, count=1 + k % 4, gross=up + more * (k % 4 - 1.5), fee=0.0) for k in range(many)]
        return N.judge(dict(rows=dict(all=qs), weeks=[dict(all=(many, wrong))] * 73, slopes=[slopes] * 73))["yes"]
    got = [judged(0.001, 0.0, 0.01, 0.0), judged(-0.01, -1.0, -0.01, -1.0), judged(0.01, 0.02, 0.01, 0.02), judged(1.0, 0.0, 1.0, 0.0, many=29)]
    ok("2025 and 2026 agree if the average, and for question 3 the slope, is above zero and above the wrong weeks'; too few studies never do",
       got == [(True, True), (False, False), (False, False), (False, False)], got)
    judge, said = N.judge, []
    for yes, hi in (((True, True), 1.0), ((True, False), 1.0), ((False, True), 1.0), ((False, False), 1.0), ((False, False), -0.1)):
        N.judge = lambda r: dict(judge(r), yes=yes, one=dict(judge(r)["one"], hi=hi))
        said.append(next(x for x in N.report(res).splitlines() if x.startswith("So")))
    N.judge = judge
    ok("2025 and 2026: what the label becomes, and what is said under the count",
       [("positive so far" in x, "did better in both" in x, "lost money after fees" in x) for x in said]
       == [(True, True, False), (True, False, False), (False, False, False), (False, False, False), (False, False, True)], said)

    class Here:
        def __init__(self, n): self.map = lambda f, jobs, size: list(map(f, jobs))
        def __enter__(self): return self
        def __exit__(self, *a): return False
    kept, given, out = (N.Pool, N.work, H.load, H.made_up, sys.argv), [], []
    try:
        N.Pool, N.work, H.load = Here, lambda job: given.append(job) or part, None                   # a stored bar would end in an error
        H.made_up = lambda name, stop: {a: (name, stop, a) for a in H.TEN}
        for args in ("--made-up 3 4", "", "--history https://link", "--made-up 3 3 --history https://link"):
            sys.argv, text = ["later_test.py", *args.split()], io.StringIO()
            with redirect_stdout(text), redirect_stderr(io.StringIO()):
                try:
                    N.main()
                    out.append(re.findall(r"^MADE-UP PRICES, market (\d+)", text.getvalue(), re.M))
                except SystemExit as e:
                    out.append(e.code)
    finally:
        N.Pool, N.work, H.load, H.made_up, sys.argv = kept
    ok("2025 and 2026: only made-up markets can be asked for, whole", out == [["3", "4"], 2, 2, 2] and given == [
        (a, *((name, N.STOP, x) for x in (a, "BTC", "ETH")), {}, True) for name in (3, 4) for a in H.TEN], (out, given[:1]))


# ---- the papers -------------------------------------------------------------------------------------------------------
def papers():
    rows = list(csv.DictReader(io.StringIO((HERE / "IDEAS.csv").read_text())))
    design, results = (re.sub(r"\s+", " ", (HERE / f).read_text()) for f in ("DESIGN.md", "RESULTS.md"))
    ok("IDEAS.csv: numbered from 1, none missing", [int(r["number"]) for r in rows] == list(range(1, len(rows) + 1)) and len(rows) == H.IDEAS)
    shown = {(int(a), *map(float, b)) for a, *b in re.findall(r"n= ?(\d+) mean=([+-][\d.]+)R CI\[([+-][\d.]+),([+-][\d.]+)\]", results)}
    mine = [r for r in rows if r["where"] == "RESULTS.md" and int(r["number"]) <= 23]
    bad = [r["number"] for r in mine if (int(r["closed"]), *(float(r[k]) for k in ("average R after fees", "95% from", "95% to"))) not in shown]
    ok("IDEAS.csv: the first tests' figures are RESULTS.md's", len(mine) == 23 and not bad, bad)
    ran = (HERE / "RESULTS.md").read_text().split("## The full rules")[-1]
    printed = {a.strip(): (b, c or "insufficient", d or "", e or "") for a, b, c, d, e in re.findall(
        r"^(.+?) +n= *(\d+)  (?:([+-][\d.]+)R \[([+-][\d.]+), ([+-][\d.]+)\]|insufficient)", ran, flags=re.M)}
    names = {"The full rules": "all"} | {r["idea"]: r["idea"].replace("The full rules, only: ", "").replace("Neighbour", "neighbour") for r in rows[24:]}
    names |= {f"The full rules, only where it {w}: {p}": f"{p}: {v}" for w, v in (("agrees", "agrees"), ("does not agree", "does not"))
              for p in S.PARTS[:S.READ]}
    bad = [r["number"] for r in rows[23:] if r["where"] != "RESULTS.md" or printed.get(names[r["idea"]]) != (
        r["closed"], r["average R after fees"], r["95% from"], r["95% to"])]
    ok("IDEAS.csv: the full rules' 42 figures are the run's, as RESULTS.md has them", len(rows) == 65 and not bad, bad)
    said = (f"fewer than {S.WARM} bars", f"last {S.FLAT_BARS} bars", f"last {S.FREAK_BARS} bars", "last six bars",
            f"Bars {S.WAIT + 1} to {S.OPEN} can start it", f"close of bar {S.LIFE}", f"With {H.IDEAS} ideas", f"{len(H.SHIFTS)} copies",
            f"from {H.SHIFTS[0]} to {H.SHIFTS[-1]}", ", ".join(S.ORDER) + ". Fewer than three", ", ".join(H.TEN[:-1]) + " and " + H.TEN[-1])
    ok("the last look closes at 00:00 UTC on 16 December 2024, and no bar from 1 January 2025 on is read",
       (H.LAST, H.STOP) == (1734307200, 1735689600))
    ok("DESIGN.md says the program's numbers", not [x for x in said if x not in design], [x for x in said if x not in design])


def main():
    looks()
    counted()
    followed()
    figures()
    papers()
    with Pool(4) as p:
        again = [p.apply_async(read_again, (s,)) for s in range(1, 5)]
        near = [p.apply_async(next_door, (k,)) for k in (0, 1)]
        old = p.map(stored, SOME, 1)
        again, near = [r.get() for r in again], [r.get() for r in near]
    never = {f"never triggered: {k}" for k in ("stop first", "TP1 first", "price did not come back")}
    bad = [b for x, _ in again for b in x]
    ok("96,000 made-up studies followed as a second reading of the words follows them",
       not bad and set().union(*(w for _, w in again)) == {"stopped", "TP1", "TP2", "expired"} | never, bad[:2])
    for a, count, wrong, last, first, weeks in old:
        want = dict(BTC=(1714, 1616976000, 194), ETH=(1937, 1616976000, 194), DOGE=(2107, 1616976000, 194), LINK=(1214, 1649635200, 140))[a]
        ok(f"{a}: {count:,} of its {42 * weeks:,} looks find a study, each in order, none changed by a later bar; {weeks} weeks",
           (count, first, weeks) == want and not wrong and last < 1735689600, (count, first, weeks, last, wrong[:2]))
    ok("each neighbour changes what is found or how it ends, as the same change made by hand does, and leaves nothing behind",
       all(x for x, _ in near), near)
    logged()
    answered()
    neighbours()
    asked()
    fair()
    later_years()
    print(f"\nRESULT: {len(fails)} failed, {n - len(fails)} passed")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
