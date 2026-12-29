#!/usr/bin/env python3
"""The month check finds what it is there to find, and nothing in a clean month."""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bars_check import BAR, add_up, check  # noqa: E402

S = 1_796_083_200                     # 2026-12-01 00:00 UTC
E = S + 180 * BAR
passed = failed = 0


def ok(name, cond, why=""):
    global passed, failed
    passed, failed = passed + bool(cond), failed + (not cond)
    if not cond:
        print(f"FAIL {name} {why}")


def month():
    return [(S + i * BAR, 100.0 + i, 102.0 + i, 99.0 + i, 101.0 + i, 5.0) for i in range(180)]


def only(name, bars, *starts):
    p = check(bars, S, E)["problems"]
    ok(name, len(p) == len(starts) and all(any(x.startswith(s) for x in p) for s in starts), p[:4])


r = check(month(), S, E)
ok("a clean month passes", r["problems"] == [] and (r["asked"], r["got"], r["missing"], r["repeated"]) == (180, 180, 0, 0), r)
ok("what was traded is price times volume", math.isclose(r["traded"], sum((101.0 + i) * 5 for i in range(180))))
b = month(); del b[7]
only("a gap", b, "missing: 2026-12-02 04:00")
b = month(); del b[0]; del b[-1]
only("a month cut at both ends", b, "missing: 2026-12-01 00:00", "missing: 2026-12-30 20:00")
only("an empty month is all gaps", [], *[f"missing: 2026-12-{d:02d} {h:02d}:00" for d in range(1, 31) for h in range(0, 24, 4)])
b = month(); b.insert(8, b[7])
only("a repeat", b, "repeated: 2026-12-02 04:00")
b = month(); b.insert(8, b[7][:5] + (9.0,))
only("a repeat with another volume", b, "repeated: 2026-12-02 04:00")
ok("a repeat is counted once", check(b, S, E)["repeated"] == 1)
b = month(); b[3], b[4] = b[4], b[3]
only("out of order", b, "out of order: 2026-12-01 12:00")
b = month(); b.append((E, 1.0, 1.0, 1.0, 1.0, 1.0))
only("the bar still forming", b, "outside the month asked for: 2026-12-31 00:00")
b = month(); b[5] = (b[5][0] + 3600,) + b[5][1:]
only("off the clock", b, "off the 4-hour clock", "missing: 2026-12-01 20:00")
b = month(); b[5] = (float(b[5][0]),) + b[5][1:]
only("a time that is not a whole number", b, "off the 4-hour clock", "missing: 2026-12-01 20:00")
for name, prices in (("high below the close", (100, 100.5, 99, 101)), ("low above the open", (100, 102, 100.5, 101)), ("a price of 0", (100, 102, 0, 101)),
                     ("a missing price", (100, None, 99, 101)), ("an endless price", (100, math.inf, 99, 101)), ("not a number", (math.nan, 102, 99, 101))):
    b = month(); b[9] = (b[9][0],) + prices + (5.0,)
    only(name, b, "broken candle: 2026-12-02 12:00")
for name, v in (("no volume", None), ("a volume below 0", -1.0), ("a volume that is not a number", math.nan), ("an endless volume", math.inf)):
    b = month(); b[9] = b[9][:5] + (v,)
    only(name, b, "no volume given: 2026-12-02 12:00")
b = month(); b[9] = (b[9][0], 100.0, 100.0, 100.0, 100.0, 0.0)
r = check(b, S, E)
ok("a bar with no trades is counted, not a gap", (r["problems"], r["no_trades"], r["flat"]) == ([], 1, 1), r)
b = [x[:1] + tuple(str(y) for y in x[1:]) for x in month()]
only("figures sent as text", b)
for start, end in ((S + 1, E), (S, E + 1), (E, S), (S, S)):
    try:
        check(month(), start, end); ok("a month off the clock is refused", False, (start, end))
    except ValueError:
        ok("a month off the clock is refused", True)

hours = [(S + i * 3600, 100.0 + i, 103.0 + i % 5, 90.0 - i % 3, 100.5 + i, 1.0 + i) for i in range(8)]
four = add_up(hours, S, S + 2 * BAR)
ok("four hours make a bar", four == [(S, 100.0, 106.0, 88.0, 103.5, 10.0), (S + BAR, 104.0, 107.0, 88.0, 107.5, 26.0)], four)
ok("the order they come in does not matter", add_up(hours[::-1], S, S + 2 * BAR) == four)
ok("a missing hour makes no bar", [x[0] for x in add_up(hours[:2] + hours[3:], S, S + 2 * BAR)] == [S + BAR])
ok("a repeated hour makes no bar", [x[0] for x in add_up(hours + hours[:1], S, S + 2 * BAR)] == [S + BAR])
ok("hours outside the month are left out", add_up(hours, S + BAR, S + 2 * BAR) == four[1:])

print(f"{passed} passed, {failed} failed")
sys.exit(bool(failed))
