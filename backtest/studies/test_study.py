#!/usr/bin/env python3
"""study.py's and study_test.py's tests, by DESIGN.md. Every rule on bars drawn by hand, longs and shorts alike; what follows a study against a
second reading; the looks on stored bars before 2025, none of them followed; and the figures of the history test on made-up prices.

  python backtest/studies/test_study.py
Reads files only. No result of the rules on any year is computed here.
"""
from __future__ import annotations

import csv
import io
import math
import random
import re
import statistics
import sys
from contextlib import redirect_stdout
from multiprocessing import Pool
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE.parent)]
import levels as L  # noqa: E402
import study as S  # noqa: E402
import study_test as H  # noqa: E402
import site_text  # noqa: E402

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


def counted():
    """The eight parts, one at a time, on the study of looks(): stop 98.5, price 100, TP1 103."""
    P = S.PARTS
    say = lambda part, levels=(), aim=AIM, **k: seen(levels=[*aim, *levels], **k)["parts"].get(part, "no study")  # noqa: E731
    for e, x in ((hunt(), 0), (zone(), 1), (zone("break"), 1)):
        ok(f"{P[0]}: a {e['event']} alone {'agrees' if x else 'says nothing'}", say(P[0], events=((0, [e]),)) == x)
    got = [say(P[0], [area(*a)]) for a in (("support", 97.0, 98.5), ("support", 97.0, 98.49), ("support", 99.0, 99.5), ("zone", 99.0, 99.5),
                                           ("resistance", 99.0, 99.5))]
    ok(f"{P[0]}: a support zone that touches the red box agrees, its edge enough; no other kind of zone does", got == [1, 0, 1, 0, 0], got)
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
    ok(f"{P[2]}: a low not yet taken in the red box is against; with a TP1 that agrees, nothing", got == [0, 0, 1, 1, -1], got)
    lines = lambda leg, *p: [dict(kind="fibonacci", name=str(k), price=x, leg=leg, bars=[]) for k, x in enumerate(p)]  # noqa: E731
    got = [say(P[4], lines(*a)) for a in (("up", 97.0, 99.0), ("up", 97.0, 98.0), ("up", 98.5), ("up", 101.0), ("down", 101.0),
                                          ("down", 99.0), ("down", 103.0), ("down", 103.1))]
    ok(f"{P[4]}: a line of a leg up in the red box agrees, one of a leg down in the green box is against", got == [1, 0, 1, 0, -1, 0, -1, 0], got)
    block = lambda name, lo, hi: dict(kind="order block", name=name, lo=lo, hi=hi, bars=[])  # noqa: E731
    got = [say(P[5], [block(*x) for x in b]) for b in (
        [("bullish", 97.0, 98.5)], [("bullish", 97.0, 98.4)], [("bearish", 98.6, 99.0)], [("bearish", 103.0, 104.0)], [("bearish", 103.1, 104.0)],
        [("bullish", 99.0, 99.5), ("bearish", 102.0, 102.5)], [("bullish", 101.0, 102.0)])]
    ok(f"{P[5]}: bullish touching the red box agrees, bearish touching the green box is against, both say nothing",
       got == [1, 0, 0, -1, 0, 0, 0], got)
    q = seen(levels=[*AIM, area("support", 98.6, 99.0)])
    ok("the last two parts wait for volume, and the count is the parts that agree", q["parts"][P[6]] is q["parts"][P[7]] is None and q["count"] == 3
       and [k for k, v in q["parts"].items() if v == 1] == [P[0], P[1], P[2]], q["parts"])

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
    S.STOP_MOVES = False
    got = after(wait, (100.0, 104.0, 99.0, 101.0), (101.0, 102.0, 100.0, 101.0), (101.0, 102.0, 98.0, 99.0))
    S.STOP_MOVES, S.COMES_BACK = True, False
    two = after(wait, (101.0, 101.5, 100.5, 101.0)), after(wait, (98.0, 101.5, 97.5, 101.0))
    S.COMES_BACK = True
    ok("the neighbour whose stop stays loses the rest there", got == ("TP1", 0.5, 4, 100.0), got)
    ok("the neighbour that starts at bar 2's open does so whatever the price, but not past the stop",
       two == (("expired", 0.0, 42, 101.0), (stop, None, 2, None)), two)


def second(b, i, way, price, stop, tp1, tp2):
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
        if k == 42:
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
def figures():
    known = [(0.025, 45, 2.0141), (0.025, 5, 2.5706), (0.001, 45, 3.2815), (0.05, 10, 1.8125), (0.0005, 30, 3.6460)]
    ok("Student's t is the tables'", all(abs(H.student(o, d) - x) < 2e-4 for o, d, x in known), [H.student(o, d) for o, d, _ in known])
    v, m = [1.0, -1.0, 2.0, 0.0, -1.0, 3.0], [1, 1, 2, 2, 3, 3]                          # mean 2/3; months' sums less the mean: -4/3, 2/3, 2/3
    a = H.average(v, m)
    ok("a month is one group in the range", abs(a["se"] - math.sqrt(3 / 2 * (16 + 4 + 4) / 9) / 6) < 1e-12 and abs(a["mean"] - 2 / 3) < 1e-12
       and abs(a["hi"] - a["mean"] - 4.3027 * a["se"]) < 1e-3, a)
    b = H.average(v, m, [-3.0, 3.0, 0.0])
    ok("the wrong weeks' spread is used where it is larger, and only there", b["se"] == 3.0 and H.average(v, m, [0.1, 0.0])["se"] == a["se"], b)
    x, y = [1, 2, 3, 4], [0.5, 0.1, 0.9, 1.3]
    ok("the slope is least squares", abs(H.slope(4, sum(x), sum(k * k for k in x), sum(y), sum(p * q for p, q in zip(x, y)))
                                         - statistics.linear_regression(x, y).slope) < 1e-12)
    q = lambda k, month: dict(asset="BTC", event=k, month=month)  # noqa: E731
    ok("30 different events in 6 months are enough; 29, or 5 months, or one event 30 times are not",
       [H.enough([q(a * k, k % m) for k in range(many)]) for a, m, many in ((1, 6, 30), (1, 6, 29), (1, 5, 30), (0, 6, 30))]
       == [True, False, False, False])
    ok("the break-even rate is the plan's: (1 + fees) / (1 + reward), in R", abs(S.break_even(100.0, 98.0, 104.0) - (1 + 0.04) / 3) < 1e-12
       and abs(S.break_even(100.0, 102.0, 96.0) - 1.04 / 3) < 1e-12 and abs(S.break_even(100.0, 98.0, 104.0, half=True) - 1.04 / 2) < 1e-12)
    day = {a: dict(why=None) for a in S.ORDER}
    got = [S.shown(x) for x in (day, day | dict(BTC=dict(why="x")), {}, dict(ZEC=dict(why=None)))]
    ok("three are shown at most, in the fixed order", got == [["BTC", "ETH", "SOL"], ["ETH", "SOL", "HYPE"], [], ["ZEC"]], got)


def made_up(seed):
    """A small made-up market through the whole test: its figures against slower ones made here."""
    market = H.made_up(seed, steps=3)
    parts = [H.work((a, market[a], market["BTC"], market["ETH"], {}, True)) for a in ("BTC", "LINK")]
    for a, p in zip(("BTC", "LINK"), parts):
        yield a, market[a], p
    yield None, None, H.gather(parts)


def true_ranges(b, z):
    return statistics.fmean(max(b[x][2], b[x - 1][4]) - min(b[x][3], b[x - 1][4]) for x in range(z - 13, z + 1))


def tested():
    out = []
    for a, b, p in made_up(5):
        if a:
            first, weeks = H.window(b)
            log, bad = p["log"], []
            runs = {}
            for q in log:
                bad += [q] if q["i"] < runs.get(q["i"] % 6, 0) or not first <= q["i"] < first + 42 * weeks else []
                runs[q["i"] % 6] = q["end"]
            ok(f"made-up {a}: six daily runs, none with two studies open at once, all inside its {weeks} weeks", not bad and len(runs) == 6, bad[:2])
            for k in (8, 77, 132):
                tot, cnt = 0.0, 0
                for q in log:
                    j = first + (q["i"] - first + 42 * k) % (42 * weeks)
                    if S.readable(b, j):
                        continue
                    m, c = true_ranges(b, j) / true_ranges(b, q["i"]), b[j][4]
                    at = [None if q[x] is None else c + m * (q[x] - q["price"]) for x in ("stop", "tp1", "tp2")]
                    y = second(b, j, q["side"], c, *at) if min(x for x in at if x is not None) > 0 else (0, None)
                    if y[1] is not None:
                        tot, cnt = tot + y[1] - q["fee"], cnt + 1
                got = p["weeks"][k]["rows"]["all"]
                out.append(got[0] == cnt and abs(got[1] - tot) < 1e-6)
        else:
            res = p
    ok("made-up: the same studies k weeks away, on the same weekday and hour, made again another way", out == [True] * 6, out)
    closed = [q for q in res["log"] if q["gross"] is not None]
    j = H.judge(res)
    ok("made-up: the average is that of the closed studies less their fees",
       abs(j["one"]["mean"] - statistics.fmean(q["gross"] - q["fee"] for q in closed)) < 1e-12)
    waiting = [r["idea"] for r in csv.DictReader(open(HERE / "IDEAS.csv", newline="")) if r["bars"] == "2021 to 2024, 10 assets"]
    lines = H.ideas(res, [j["one"]] * len(H.NEIGHBOURS))
    ok("made-up: the test's own lines in IDEAS.csv are the ones it writes, in that order", [x[0] for x in lines] == waiting
       and all(len(x) == 5 for x in lines) and lines[0][1:3] == (len(closed), f"{j['one']['mean']:+.3f}"), lines[:2])
    ok("made-up: the slope is that of a straight line through them", abs(j["own"] - statistics.linear_regression(
        [q["count"] for q in closed], [q["gross"] - q["fee"] for q in closed]).slope) < 1e-9)
    ok("the bar for question 1 is 5% shared by every idea on the list",
       abs(j["needs"] / j["one"]["se"] - H.student(0.05 / H.IDEAS, j["one"]["months"] - 1)) < 1e-12)
    text = H.report(res)
    ok("the report prints every row that has a study, and no label but the three answers'",
       all(r in text for r in res["rows"] if r != "all") and "So: no measured edge" in text)
    good = dict(one=dict(hi=0.2), yes=(True, True, False))
    ok("'positive so far' is not the history test's to give", H.label(good) == "positive on 2021 to 2024; 2025 and 2026 decide"
       and H.label(dict(one=dict(hi=-0.01), yes=(False, False, False))) == "no measured edge, and it lost money after fees"
       and H.label(dict(one=dict(hi=0.1), yes=(True, False, True))) == "no measured edge")


# ---- the papers -------------------------------------------------------------------------------------------------------
def papers():
    rows = list(csv.DictReader(io.StringIO((HERE / "IDEAS.csv").read_text())))
    design, results = (re.sub(r"\s+", " ", (HERE / f).read_text()) for f in ("DESIGN.md", "RESULTS.md"))
    ok("IDEAS.csv: numbered from 1, none missing", [int(r["number"]) for r in rows] == list(range(1, len(rows) + 1)) and len(rows) == H.IDEAS)
    shown = {(int(a), *map(float, b)) for a, *b in re.findall(r"n= ?(\d+) mean=([+-][\d.]+)R CI\[([+-][\d.]+),([+-][\d.]+)\]", results)}
    mine = [r for r in rows if r["where"] == "RESULTS.md" and int(r["number"]) <= 23]
    bad = [r["number"] for r in mine if (int(r["closed"]), *(float(r[k]) for k in ("average R after fees", "95% from", "95% to"))) not in shown]
    ok("IDEAS.csv: the first tests' figures are RESULTS.md's", len(mine) == 13 and not bad, bad)
    said = (f"fewer than {S.WARM} bars", f"last {S.FLAT_BARS} bars", f"last {S.FREAK_BARS} bars", "last six bars",
            f"Bars {S.WAIT + 1} to {S.OPEN} can start it", f"close of bar {S.LIFE}", f"With {H.IDEAS} ideas", f"{len(H.SHIFTS)} copies",
            f"from {H.SHIFTS[0]} to {H.SHIFTS[-1]}", ", ".join(S.ORDER) + ". Fewer than three", ", ".join(H.TEN[:-1]) + " and " + H.TEN[-1])
    ok("DESIGN.md holds the hypothetical-performance text, word for word", site_text.HYPO in design)
    ok("DESIGN.md says the program's numbers", not [x for x in said if x not in design], [x for x in said if x not in design])


def main():
    looks()
    counted()
    followed()
    figures()
    papers()
    with Pool(4) as p:
        again = [p.apply_async(read_again, (s,)) for s in range(1, 5)]
        old = p.map(stored, SOME, 1)
        again = [r.get() for r in again]
    never = {f"never triggered: {k}" for k in ("stop first", "TP1 first", "price did not come back")}
    bad = [b for x, _ in again for b in x]
    ok("96,000 made-up studies followed as a second reading of the words follows them",
       not bad and set().union(*(w for _, w in again)) == {"stopped", "TP1", "TP2", "expired"} | never, bad[:2])
    for a, count, wrong, last, first, weeks in old:
        want = dict(BTC=(1714, 1616976000, 194), ETH=(1937, 1616976000, 194), DOGE=(2107, 1616976000, 194), LINK=(1214, 1649635200, 140))[a]
        ok(f"{a}: {count:,} of its {42 * weeks:,} looks find a study, each in order, none changed by a later bar; {weeks} weeks",
           (count, first, weeks) == want and not wrong and last < 1735689600, (count, first, weeks, last, wrong[:2]))
    tested()
    print(f"\nRESULT: {len(fails)} failed, {n - len(fails)} passed")
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
