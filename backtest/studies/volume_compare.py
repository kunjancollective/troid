#!/usr/bin/env python3
"""Does a thin market's volume move the two levels that need volume? (Task 2 of the overhaul handoff, 2026-12-28)

    found = compare(bars, other)      # bars: (t, open, high, low, close, volume), oldest first; other: {t: another market's volume}

The same prices twice, once with their own volume and once with a busier market's, so what differs is the volume and nothing else. At
each close both levels are drawn as the level engine anchors them (levels.py): the anchored VWAP from the last confirmed swing high and
from the last swing low, and the point of control between the two. A swing stands above (below) the 3 bars each side and is known 3 bars
later. The distance between the two drawings is given in ATR (the plain mean of the last 14 true ranges) and in percent of the close.

The point of control here spreads a bar's volume evenly over its own range, in 24 equal steps from the window's low to its high, and
takes the middle of the busiest: a definition for this comparison, not the studies' (that one is written before any test).
"""
from __future__ import annotations

SWING, ATR_BARS, STEPS = 3, 14, 24
SAME_ATR = 0.25                                                # levels.py's: two targets this close are one


def vwap(bars, volume, start, end):
    """From bar start to bar end, both in, on the bars' typical prices; None when nothing traded."""
    v = sum(volume[start:end + 1])
    return sum((b[2] + b[3] + b[4]) / 3 * w for b, w in zip(bars[start:end + 1], volume[start:end + 1])) / v if v > 0 else None


def point_of_control(bars, volume, start, end):
    lo, hi = min(b[3] for b in bars[start:end + 1]), max(b[2] for b in bars[start:end + 1])
    if not hi > lo or not sum(volume[start:end + 1]) > 0:
        return None
    step, held = (hi - lo) / STEPS, [0.0] * STEPS
    for b, w in zip(bars[start:end + 1], volume[start:end + 1]):
        a, z = (b[3] - lo) / step, (b[2] - lo) / step          # where the bar's range starts and ends, in steps
        if z - a < 1e-9:
            held[min(STEPS - 1, int(a))] += w
            continue
        for k in range(int(a), min(STEPS, int(z) + 1)):
            held[k] += w * max(0.0, min(z, k + 1) - max(a, k)) / (z - a)
    return lo + (max(range(STEPS), key=lambda k: held[k]) + 0.5) * step


def compare(bars, other):
    own, theirs = [b[5] for b in bars], [other.get(b[0], 0.0) for b in bars]
    tr = [max(b[2], a[4]) - min(b[3], a[4]) for a, b in zip(bars, bars[1:])]      # tr[i - 1] is bar i's
    last, out = {}, {"anchored VWAP": [], "point of control": []}
    for i in range(len(bars)):
        k = i - SWING                                          # the bar whose swing this close confirms
        if k >= SWING:
            beside = [j for j in range(k - SWING, i + 1) if j != k]
            if all(bars[k][2] > bars[j][2] for j in beside):
                last["high"] = k
            if all(bars[k][3] < bars[j][3] for j in beside):
                last["low"] = k
        if i < ATR_BARS or len(last) < 2:
            continue
        atr, close = sum(tr[i - ATR_BARS:i]) / ATR_BARS, bars[i][4]
        for kind, f, spans in (("anchored VWAP", vwap, [(a, i) for a in last.values()]), ("point of control", point_of_control, [tuple(sorted(last.values()))])):
            for a, z in spans:
                x, y = f(bars, own, a, z), f(bars, theirs, a, z)
                if x is not None and y is not None and atr > 0:
                    out[kind].append((abs(x - y) / atr, abs(x - y) / close * 100))
    return out


def said(rows):
    if len(rows) < 30:
        return f"insufficient ({len(rows)} drawings)"
    atr, pct = sorted(r[0] for r in rows), sorted(r[1] for r in rows)
    at = lambda v, q: v[min(len(v) - 1, int(q * len(v)))]      # noqa: E731
    return (f"{len(rows)} drawings, half within {at(atr, .5):.3f} ATR ({at(pct, .5):.2f}% of price), nine in ten within {at(atr, .9):.3f} ATR ({at(pct, .9):.2f}%), "
            f"{sum(a > SAME_ATR for a in atr) / len(atr):.0%} further apart than {SAME_ATR} ATR, the furthest {atr[-1]:.2f} ATR")


def _self_check():
    import random
    r, bars, p = random.Random(5), [], 100.0
    for i in range(400):
        o, c = p, p * (1 + r.gauss(0, .01))
        bars.append((i * 14400, o, max(o, c) * (1 + abs(r.gauss(0, .003))), min(o, c) * (1 - abs(r.gauss(0, .003))), c, r.uniform(1, 9)))
        p = c
    same, scaled = compare(bars, {b[0]: b[5] for b in bars}), compare(bars, {b[0]: b[5] * 450 for b in bars})
    assert all(d[0] < 1e-6 for x in (same, scaled) for rows in x.values() for d in rows), "the same volume, or 450 times it, draws the same levels"
    assert all(len(rows) > 300 for rows in same.values())
    one = [(0, 9, 10, 8, 9, 1.0), (1, 19, 20, 18, 19, 3.0)]
    assert vwap(one, [1.0, 3.0], 0, 1) == (9 + 19 * 3) / 4 and vwap(one, [0.0, 0.0], 0, 1) is None
    assert 18 < point_of_control(one, [1.0, 3.0], 0, 1) < 20 and 8 < point_of_control(one, [3.0, 1.0], 0, 1) < 10 and point_of_control(one, [0.0, 0.0], 0, 1) is None
    moved = compare(bars, {b[0]: r.uniform(1, 9) for b in bars})
    assert sum(d[0] > 0.01 for d in moved["anchored VWAP"]) > 200, "other volumes draw other levels"


_self_check()
