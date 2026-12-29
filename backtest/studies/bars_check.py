#!/usr/bin/env python3
"""Is a month of 4-hour bars fit to use? (the overhaul handoff, 2026-12-28, Task 2: "one month of bars passes gap and duplicate checks")

    found = check(bars, start, end)      # bars: (t, open, high, low, close, volume), t the open in UTC seconds
    found["problems"]                    # [] when every bar from start up to end is there once, in order, whole and closed

Nothing is patched: a gap, a repeat, a bar out of order or off the 4-hour clock, a broken candle, a volume that is missing or below 0,
each is named with its time. A bar in which nothing traded is not a gap, so it is counted apart ("no_trades"), as is a bar whose four
prices are one ("flat"): a feed that fills its gaps with flat bars shows itself there, not as a gap.
"""
from __future__ import annotations

import datetime as dt
import math

BAR = 14400


def when(t) -> str:
    return dt.datetime.fromtimestamp(t, dt.timezone.utc).strftime("%Y-%m-%d %H:%M")


def check(bars, start: int, end: int) -> dict:
    """start and end are UTC seconds on the 4-hour clock; the bar that opens at end is not asked for."""
    if start % BAR or end % BAR or end <= start:
        raise ValueError("start and end must be on the 4-hour clock, start first")
    problems, seen, whole, last = [], {}, [], None
    for b in bars:
        t = b[0]
        if not isinstance(t, int) or isinstance(t, bool) or t % BAR:
            problems.append(f"off the 4-hour clock: {t!r}")
            continue
        seen[t] = seen.get(t, 0) + 1
        if seen[t] == 2:
            problems.append(f"repeated: {when(t)}")
        if last is not None and t < last:
            problems.append(f"out of order: {when(t)} after {when(last)}")
        last = t
        if not start <= t < end:
            problems.append(f"outside the month asked for: {when(t)}")
        o, h, l, c, v = (float("nan") if x is None else float(x) for x in b[1:6])
        if not (0 < l <= o <= h < math.inf and l <= c <= h):
            problems.append(f"broken candle: {when(t)} {b[1:5]}")
        if not 0 <= v < math.inf:
            problems.append(f"no volume given: {when(t)} {b[5]!r}")
        whole.append((o, h, l, c, v))
    missing = [t for t in range(start, end, BAR) if t not in seen]
    problems += [f"missing: {when(t)}" for t in missing]
    return dict(asked=(end - start) // BAR, got=len(bars), missing=len(missing), repeated=sum(n - 1 for n in seen.values()),
                no_trades=sum(v == 0 for *_, v in whole), flat=sum(o == h == l == c for o, h, l, c, _ in whole),
                traded=sum(c * v for *_, c, v in whole if v == v and c == c), problems=problems)


def add_up(hours, start: int, end: int) -> list:
    """1-hour bars into 4-hour bars, for a feed that has no 4-hour ones. Four hours make a bar: with one missing or repeated there is
    no bar, so check() names the gap."""
    by = {}
    for b in hours:
        if start <= b[0] < end:
            by.setdefault(b[0] - b[0] % BAR, []).append(b)
    out = []
    for t in sorted(by):
        q = sorted(by[t])
        if [b[0] for b in q] == [t + 3600 * i for i in range(4)]:
            out.append((t, q[0][1], max(b[2] for b in q), min(b[3] for b in q), q[3][4], sum(b[5] for b in q)))
    return out
