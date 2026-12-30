"""levels_test.py's trades again, from levels.py, split ten ways: 28 December 2026, all years, read once while the engine was checked. RESULTS.md
has the rows, IDEAS.csv counts each as an idea tried (14 to 23). Run from the repo root.

  bounce: the zone's last close more than 0.25 ATR beyond it, before this bar, was on the side the bounce goes, or on the other
  break:  the bar changed the zone's role, or did not
  day and week levels: no earlier bar of that day or week had traded through the level, or one had, or one had closed beyond it
"""
import glob
import sys
from multiprocessing import Pool

sys.path.insert(0, "backtest/studies")
import levels as L  # noqa: E402

R = {}
exec(open("backtest/studies/sweep_test.py").read().split("random.seed(1)")[0], R)       # its load(), sim() and stat()
NAMES = ("bounce, zone already in that role", "bounce, zone in the other role", "break that changed the role", "break that did not",
         "day level, first pass", "day level, traded through", "day level, closed beyond", "week level, first pass",
         "week level, traded through", "week level, closed beyond")


def split(e, v, i):
    """Which of the ten an event belongs to, or None: hunts of equal highs or lows were not split."""
    way = v["direction"]
    if v["event"] == "break":
        return NAMES[2 if v["turned"] else 3]
    if v["event"] == "bounce":
        first = next(j for j in range(i, -1, -1) if e.bars[j][0] == v["bars"][0])
        return NAMES[0 if e._role(v["lo"], v["hi"], first, i - 1)[0] == way else 1]
    unit = next((k for k in ("day", "week") if k in v["name"]), None)
    if not unit:
        return None
    since = i + 1 - getattr(e, unit)["bars"]
    how = 0 if v["taken"] is None else 2 if any((b[4] - v["price"]) * way < 0 for b in e.bars[since:i]) else 1
    return NAMES[(4 if unit == "day" else 7) + how]


def asset(f):
    b, e, busy, out = R["load"](f), L.Engine(swings_from=197), {}, []
    for i, x in enumerate(b[:-1]):
        for v in e.add(x):
            test = v["event"] if v["event"] != "hunt" else v["name"].rsplit(" ", 1)[0]
            q = R["sim"](b, i + 1, v["direction"], v["stop"]) if i >= 200 else None
            if q and i >= busy.get(test, 0):
                out.append((split(e, v, i), x[0], q[0]))
                busy[test] = q[1]
    return out


if __name__ == "__main__":
    with Pool() as p:
        rows = [r for part in p.map(asset, sorted(f for f in glob.glob("backtest/data/*USDT_4h.csv") if "PAXG" not in f), 1) for r in part]
    for k in NAMES:
        R["stat"]([(t, r) for name, t, r in rows if name == k], "split: " + k)
