#!/usr/bin/env python3
"""The same rules on 2025 and 2026, as DESIGN.md ("2025 and 2026") fixed it before any run. This is what would follow a yes to questions 1 and 2 on
2021 to 2024, and the owner's written word. Until then it runs on made-up markets alone: study_test.load() gives no bar after 2024, and nothing
here changes that.

  python backtest/studies/later_test.py --made-up 1 1
"""
from __future__ import annotations

import argparse
import sys
from contextlib import contextmanager
from multiprocessing import Pool
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import levels as L  # noqa: E402
import study_test as H  # noqa: E402

FIRST, LAST = H.day(2025, 1, 6), H.day(2026, 9, 14)             # bar 0 of the first look opens; bar 0 of the last one closes
STOP = LAST + H.WEEK * L.BAR                                    # the last study has ended by then
SHIFTS = range(8, 81)                                           # the 73 wrong weeks, eight or more away either way in 88


def window(bars: list) -> tuple:
    return next(i for i, b in enumerate(bars) if b[0] == FIRST), (LAST - FIRST) // (H.WEEK * L.BAR)


@contextmanager
def these_years():
    """study_test.py's own functions, with these years' looks and wrong weeks for as long as they are needed."""
    kept = H.window, H.SHIFTS
    H.window, H.SHIFTS = window, SHIFTS
    try:
        yield
    finally:
        H.window, H.SHIFTS = kept


def work(job) -> dict:
    with these_years():                                         # in the process that does the work
        return H.work(job)


def judge(res: dict) -> dict:
    """Whether these years agree: with question 1's and 2's yes, and with question 3's."""
    closed, wrong = res["rows"]["all"], H.away(res, "all")
    if not H.enough(closed):
        return dict(yes=(False, False))
    one, more = H.average([H.net(q) for q in closed], [q["month"] for q in closed], wrong), H.rise(closed, res["slopes"])
    chance, level = sum(wrong) / len(wrong), sum(res["slopes"]) / len(res["slopes"])
    return dict(one=one, more=more, chance=chance, level=level,
                yes=(one["mean"] > max(0.0, chance), more["mean"] > max(0.0, level)))


def report(res: dict) -> str:
    closed, j, yes = res["rows"]["all"], judge(res), lambda x: "YES" if x else "no"
    out = [f"{sum(res['why'].values()) - res['why'][H.OPEN]:,} looks, {len(res['log']):,} studies logged, {len(closed):,} closed, from "
           f"{len({(q['asset'], q['event']) for q in closed}):,} events in {len({q['month'] for q in closed})} months"]
    if "one" not in j:
        return "\n".join(out + ["So: insufficient, and the label stays no measured edge"])
    return "\n".join(out + [
        f"The average: {H.ranged(j['one'])}. Above zero and above the wrong weeks' {j['chance']:+.3f}R: {yes(j['yes'][0])}",
        f"For each part more: {H.ranged(j['more'])}. Above zero and above the wrong weeks' {j['level']:+.3f}R: {yes(j['yes'][1])}",
        f"So, after a yes to questions 1 and 2: {'positive so far' if j['yes'][0] else 'no measured edge'}"
        f"{', and it lost money after fees' if j['one']['hi'] < 0 else ''}. After one to question 3 as well: a higher count "
        f"{'did better in both tests' if all(j['yes']) else 'has not been shown to do better'}", ""]
        + [H.line(r, res["rows"][r], H.away(res, r)) for r in ("all", *(r for r in H.ROWS if not r.isdigit()), "2025", "2026")])


def main() -> None:
    p = argparse.ArgumentParser(allow_abbrev=False)
    p.add_argument("--made-up", nargs=2, type=int, metavar=("FROM", "TO"), required=True)
    a = p.parse_args()
    with Pool(4) as pool:
        for name in range(a.made_up[0], a.made_up[1] + 1):
            market = H.made_up(name, stop=STOP)
            with these_years():
                res = H.gather(pool.map(work, [(x, market[x], market["BTC"], market["ETH"], {}, True) for x in H.TEN], 1))
            print(f"MADE-UP PRICES, market {name}: nothing in them to find\n\n{report(res)}\n", flush=True)


if __name__ == "__main__":
    main()
