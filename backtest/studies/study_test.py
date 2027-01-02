#!/usr/bin/env python3
"""The test of the daily studies' rules, as DESIGN.md fixed it before any run. It prints everything, in a fixed order, whatever it says.

  python backtest/studies/study_test.py --made-up 5101 5110     # the dry run: ten made-up markets with nothing in them to find
  python backtest/studies/study_test.py --made-up 5101 5101 --near                                # the first again, with its neighbours
  python backtest/studies/study_test.py --history "<link>"      # the stored bars to 2024; the link is to the owner's word to run it
  ... --save FILE                                               # a new file: the figures the pages read, every study and every wrong week

load() stops at the end of 2024: no bar of 2025 or later can be read from here.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import random
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from functools import lru_cache
from multiprocessing import Pool
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import levels as L  # noqa: E402
import study as S  # noqa: E402


def day(y, m, d) -> int:
    return int(datetime(y, m, d, tzinfo=timezone.utc).timestamp())


TEN = ("BTC", "ETH", "BNB", "SOL", "DOGE", "ADA", "LTC", "XLM", "LINK", "AVAX")
LAST, STOP = day(2024, 12, 16), day(2025, 1, 1)                # the close of the last look's bar 0; no bar from STOP on is read
WEEK, SHIFTS = 42, range(8, 133)                               # bars in a week; the 125 wrong weeks, eight or more away either way
IDEAS = sum(1 for _ in open(HERE / "IDEAS.csv")) - 1           # the longer the list, the higher the bar for question 1
MANY, MONTHS = 30, 6                                           # fewer closed studies, or fewer months, read "insufficient"
KINDS = {"prior day": "a hunt of a day level", "prior week": "a hunt of a week level", "equal": "a hunt of equal highs or lows",
         "bounce": "a bounce", "break": "a break"}             # by how the engine names the event
LESS, MORE = 2 / 3, 4 / 3
NEIGHBOURS = (("swing of 2 bars", dict(SWING=2)), ("swing of 4 bars", dict(SWING=4)),
              ("zones 1/3 ATR wide", dict(ZONE_ATR=L.ZONE_ATR * LESS)), ("zones 2/3 ATR wide", dict(ZONE_ATR=L.ZONE_ATR * MORE)),
              ("stops 1/15 and 1/3 ATR past their level", dict(WICK_STOP_ATR=L.WICK_STOP_ATR * LESS, ZONE_STOP_ATR=L.ZONE_STOP_ATR * LESS)),
              ("stops 2/15 and 2/3 ATR past their level", dict(WICK_STOP_ATR=L.WICK_STOP_ATR * MORE, ZONE_STOP_ATR=L.ZONE_STOP_ATR * MORE)),
              ("at most 28 bars", dict(LIFE=28)), ("at most 56 bars", dict(LIFE=56)),
              ("TP1 pays 2/3R or more", dict(MIN_PAYS=LESS)), ("TP1 pays 4/3R or more", dict(MIN_PAYS=MORE)),
              ("starts at bar 2's open, whatever the price", dict(COMES_BACK=False)),
              ("the stop stays where it was after TP1", dict(STOP_MOVES=False)))
OPEN = "the asset's last one was still open"
ROWS = ([f"look at {h:02d}:00 UTC" for h in (0, 4, 8, 12, 16, 20)] + [str(y) for y in range(2021, 2025)] + list(TEN)
        + [f"made by {k}" for k in KINDS.values()] + [f"count {c}" for c in range(1, S.READ + 1)])


# ---- the bars --------------------------------------------------------------------------------------------------------
def load(asset: str) -> list:
    with open(HERE.parent / "data" / f"{asset}USDT_4h.csv", newline="") as f:
        return [(int(r[0]), *map(float, r[1:])) for r in csv.reader(f) if len(r) == 5 and r[0].isdigit() and int(r[0]) < STOP]


def made_up(seed: int, steps: int = 12, stop: int = STOP) -> dict:
    """Ten made-up assets over the ten's own dates: random walks with changing volatility that share two thirds of each step, so no
    rule can have an edge. Each step's high and low come from their exact law: no price jumps a stop inside a bar."""
    first = {a: day(2021, 1, 1) for a in TEN} | dict(AVAX=day(2021, 11, 18), LINK=day(2022, 1, 14))
    g, out, p = random.Random(seed), {a: [] for a in TEN}, {a: math.log(100.0) for a in TEN}
    calm = v = math.log(0.035 / math.sqrt(6 * steps))
    shared, own = math.sqrt(0.67), math.sqrt(0.33)
    for t in range(first["BTC"], stop, L.BAR):
        v += 0.05 * (calm - v) + 0.12 * g.gauss(0, 1)
        s, at = math.exp(v), {a: [p[a]] * 3 for a in TEN}      # each asset's open, high and low so far, in logs
        for _ in range(steps):
            m = shared * g.gauss(0, 1)
            for a in TEN:
                d, q, b = s * (m + own * g.gauss(0, 1)) - s * s / 2, p[a], at[a]
                b[1] = max(b[1], q + (d + math.sqrt(d * d - 2 * s * s * math.log(1 - g.random()))) / 2)
                b[2] = min(b[2], q + (d - math.sqrt(d * d - 2 * s * s * math.log(1 - g.random()))) / 2)
                p[a] = q + d
        for a in TEN:
            if t >= first[a]:
                o, h, l, c = map(math.exp, (*at[a], p[a]))
                out[a].append((t, o, max(o, h, c), min(o, l, c), c))
    return out


def window(bars: list) -> tuple:
    """Bar 0 of the first look, the first Monday 00:00 UTC bar with 500 before it, and the whole weeks from there to LAST."""
    first = next(i for i in range(S.WARM, len(bars)) if (bars[i][0] // L.DAY + 3) % 7 == 0 and bars[i][0] % L.DAY == 0)
    return first, (LAST - bars[first][0]) // (WEEK * L.BAR)


# ---- one asset: its studies, and the same studies in the wrong weeks -------------------------------------------------
def work(job) -> dict:
    asset, bars, btc, eth, change, weeks = job
    kept = [(m, k, getattr(m, k)) for k in change for m in (S, L) if hasattr(m, k)]
    if len(kept) != len(change):
        raise ValueError(f"not a setting of study.py or levels.py: {change}")
    for m, k, _ in kept:
        setattr(m, k, change[k])
    try:
        return studies(asset, bars, engine(btc), engine(eth), weeks)
    finally:
        for m, k, v in kept:
            setattr(m, k, v)


def engine(bars) -> L.Engine:
    e = L.Engine()
    for b in bars:
        e.add(b)
    return e


def studies(asset, bars, btc, eth, weeks) -> dict:
    e, did, found, why = L.Engine(), [], {}, Counter()
    first, n = window(bars)
    end = first + n * WEEK
    for i, b in enumerate(bars[:end]):
        did = (did + [e.add(b)])[-S.BACK:]
        if i >= first:
            q = S.look(e, did, btc, eth)
            why[q["why"] or "a study"] += 1
            if not q["why"]:
                found[i] = q
    log = []
    for run in range(6):                                       # six daily runs, one for each of the day's closes, each with its own open study
        free = 0
        for i in range(first + run, end, 6):
            if i in found and i >= free:
                log.append(entry(asset, bars, i, found[i]))
                free = log[-1]["end"]
            elif i in found:
                why[OPEN] += 1
    out = dict(log=log, why=why)
    if weeks:
        atr = [None if S.readable(bars, i) else e.atrs[i] for i in range(end)]
        out["weeks"] = {k: elsewhere(bars, atr, first, n, k, log) for k in SHIFTS}
    return out


def entry(asset, bars, i, q) -> dict:
    """A study as the test keeps it: what it was at the look, and what became of it."""
    prices = q["side"], q["price"], q["stop"], q["tp1"], q["tp2"]
    outcome, gross, end, start = S.follow(bars, i, *prices)
    when = datetime.fromtimestamp(q["t"], timezone.utc)
    kinds = {next(k for k in KINDS if (v["name"] if v["event"] == "hunt" else v["event"]).startswith(k)) for v in q["events"]}
    rows = ["all", f"look at {(when.hour + 4) % 24:02d}:00 UTC", str(when.year), asset, *(f"made by {KINDS[k]}" for k in sorted(kinds)),
            f"count {q['count']}", *(f"{p}: {'agrees' if v == 1 else 'does not'}" for p, v in q["parts"].items() if v is not None)]
    return dict(asset=asset, i=i, t=q["t"], event=i - q["back"], side=q["side"], price=q["price"], stop=q["stop"], tp1=q["tp1"],
                tp2=q["tp2"], atr=q["atr"], fee=q["fee"], count=q["count"], parts=q["parts"], rows=rows, outcome=outcome,
                gross=gross, end=end, start=start, month=when.year * 12 + when.month, year=when.year,
                once=at_once(bars, i, *prices), odd=any(S.freak(b) for b in bars[i + 1:end + 1]))


def at_once(bars, i, side, price, stop, tp1, tp2) -> float:
    """The same study counted from the look's own close, with nothing to wait for: R before fees."""
    return S.ended(bars, i + 1, i + S.LIFE, side, price, stop, tp1, tp2, (price - stop) * side, True)[1]


def elsewhere(bars, atr, first, n, k, log) -> dict:
    """One wrong week: every study of the log k weeks later on the same asset, weekday and hour, past the last week from the first
    again. Its distances are the same in ATRs, its fees the same in R. Sums by row, and those question 3 needs."""
    rows, sums = defaultdict(lambda: [0, 0.0]), [0.0] * 5
    for q in log:
        j = first + (q["i"] - first + WEEK * k) % (WEEK * n)
        if not atr[j]:
            continue
        c, m = bars[j][4], atr[j] / q["atr"]
        stop, tp1, tp2 = (None if q[x] is None else c + (q[x] - q["price"]) * m for x in ("stop", "tp1", "tp2"))
        if min(x for x in (stop, tp1, tp2) if x is not None) <= 0:
            continue
        outcome, gross, *_ = S.follow(bars, j, q["side"], c, stop, tp1, tp2)
        got = [(outcome, 0.0), ("at once", at_once(bars, j, q["side"], c, stop, tp1, tp2) - q["fee"])]
        if gross is not None:
            r, x = gross - q["fee"], q["count"]
            got += [(row, r) for row in q["rows"]]
            sums = [a + b for a, b in zip(sums, (1, x, x * x, r, x * r))]
        for row, r in got:
            rows[row][0] += 1
            rows[row][1] += r
    return dict(rows=dict(rows), sums=sums)


# ---- the figures -----------------------------------------------------------------------------------------------------
@lru_cache(None)
def student(out: float, df: int) -> float:
    """What Student's t passes with chance `out`, on one side."""
    k = math.exp(math.lgamma((df + 1) / 2) - math.lgamma(df / 2)) / math.sqrt(df * math.pi)
    lo, hi = 0.0, 100.0
    for _ in range(60):
        x = (lo + hi) / 2
        h = x / 1000
        inside = h / 3 * k * sum((1 if j in (0, 1000) else 4 if j % 2 else 2) * (1 + (j * h) ** 2 / df) ** (-(df + 1) / 2)
                                 for j in range(1001))
        lo, hi = (x, hi) if 0.5 - inside > out else (lo, x)
    return (lo + hi) / 2


def figure(value: float, adds: list, months: list, away: list | None = None) -> dict:
    """A figure and its 95% range. adds: what each study adds to it above or below its own average. The studies of one calendar month are
    one group. away: the same figure in the wrong weeks: where those lie further apart than the months allow, their spread is used."""
    by = defaultdict(float)
    for x, k in zip(adds, months):
        by[k] += x
    g = len(by)
    if g < 2:
        return dict(n=len(adds), months=g, mean=value, se=math.inf, lo=-math.inf, hi=math.inf)
    se = math.sqrt(g / (g - 1) * sum(x * x for x in by.values()))
    if away and len(away) > 1:
        a = sum(away) / len(away)
        se = max(se, math.sqrt(sum((x - a) ** 2 for x in away) / (len(away) - 1)))
    w = student(0.025, g - 1) * se
    return dict(n=len(adds), months=g, mean=value, se=se, lo=value - w, hi=value + w)


def average(values: list, months: list, away: list | None = None) -> dict:
    n, m = len(values), sum(values) / len(values)
    return figure(m, [(v - m) / n for v in values], months, away)


def difference(a: list, b: list, away: list | None = None) -> dict:
    """The average of the studies a less that of the studies b."""
    x, y = mean(a), mean(b)
    return figure(x - y, [(net(q) - x) / len(a) for q in a] + [(y - net(q)) / len(b) for q in b], [q["month"] for q in a + b], away)


def rise(qs: list, away: list | None = None) -> dict:
    """R for each part more: the slope of the straight line through results against counts, by least squares."""
    c, m = sum(q["count"] for q in qs) / len(qs), mean(qs)
    wide = sum((q["count"] - c) ** 2 for q in qs)
    b = sum((q["count"] - c) * (net(q) - m) for q in qs) / wide
    return figure(b, [(q["count"] - c) * (net(q) - m - b * (q["count"] - c)) / wide for q in qs], [q["month"] for q in qs], away)


def slope(n, c, cc, r, cr) -> float:
    """The same slope from sums."""
    return (cr - c * r / n) / (cc - c * c / n)


def net(q) -> float:
    return q["gross"] - q["fee"]


def mean(qs) -> float:
    return sum(map(net, qs)) / len(qs) if qs else math.nan          # nan is not above zero: no study, no yes


def fees(qs) -> float:
    return sum(q["fee"] for q in qs) / len(qs)


def enough(qs: list) -> bool:
    """30 closed studies or more, from as many different events, in 6 months or more."""
    return len({(q["asset"], q["event"]) for q in qs}) >= MANY and len({q["month"] for q in qs}) >= MONTHS


def gather(parts: list) -> dict:
    """The assets' work put together: the log in order, the closed studies by row, and each wrong week's averages and slope."""
    log = sorted((q for p in parts for q in p["log"]), key=lambda q: (q["t"], TEN.index(q["asset"])))
    rows = defaultdict(list)
    for q in log:
        for r in q["rows"] if q["gross"] is not None else ():
            rows[r].append(q)
    out = dict(log=log, rows=rows, why=sum((p["why"] for p in parts), Counter()), weeks=[], slopes=[])
    for k in SHIFTS if "weeks" in parts[0] else ():
        w = defaultdict(lambda: [0, 0.0])
        for p in parts:
            for r, (n, x) in p["weeks"][k]["rows"].items():
                w[r][0] += n
                w[r][1] += x
        out["weeks"].append({r: (n, x / n) for r, (n, x) in w.items()})
        n, c, cc, *rest = (sum(p["weeks"][k]["sums"][m] for p in parts) for m in range(5))
        if n * cc > c * c:                                     # no slope where every count is the same
            out["slopes"].append(slope(n, c, cc, *rest))
    return out


def away(res: dict, row: str) -> list:
    return [w[row][1] for w in res["weeks"] if row in w]


def judge(res: dict, near: list | None = None) -> dict:
    """The three questions, and the checks that can only turn the first answer from yes to no."""
    rows = res["rows"]
    closed, wrong = rows["all"], away(res, "all")
    one, more = average([net(q) for q in closed], [q["month"] for q in closed], wrong), rise(closed, res["slopes"])
    chance, level = sum(wrong) / len(wrong), sum(res["slopes"]) / len(res["slopes"])
    needs = student(0.05 / IDEAS, one["months"] - 1) * one["se"]
    assets = [mean(rows[a]) for a in TEN if enough(rows[a])]
    checks = {f"above zero on two thirds of the {len(assets)} assets": 3 * sum(m > 0 for m in assets) >= 2 * len(assets),
              "above zero with any one year left out": all(mean([q for q in closed if q["year"] != y]) > 0
                                                            for y in {q["year"] for q in closed}),
              "above zero on BTC, ETH and SOL together": mean([q for a in S.ORDER if a in TEN for q in rows[a]]) > 0,
              "above zero in the 16:00 run": mean(rows["look at 16:00 UTC"]) > 0,
              "above zero without the studies that met a freak bar": mean([q for q in closed if not q["odd"]]) > 0}
    if near:
        checks[f"above zero with two thirds of the {len(near)} neighbours"] = 3 * sum(a["mean"] > 0 for a in near) >= 2 * len(near)
    return dict(one=one, more=more, needs=needs, chance=chance, level=level, checks=checks,
                yes=(one["mean"] > needs and all(checks.values()), one["lo"] > chance, more["lo"] > max(0.0, level)))


def label(j: dict) -> str:
    """'positive so far' is not this program's to give: 2025 and 2026 must agree first. "insufficient" is report()'s, before anything is
    judged."""
    if j["yes"][0] and j["yes"][1]:
        return "positive on 2021 to 2024; 2025 and 2026 decide"
    return "no measured edge" + (", and it lost money after fees" if j["one"]["hi"] < 0 else "")


# ---- the report ------------------------------------------------------------------------------------------------------
def ranged(a: dict, wrong: list | None = None) -> str:
    return f"{a['mean']:+.3f}R [{a['lo']:+.3f}, {a['hi']:+.3f}]" + (f"  wrong weeks {sum(wrong) / len(wrong):+.3f}R" if wrong else "")


def line(name: str, qs: list, wrong: list | None = None, value=net) -> str:
    if not enough(qs):
        return f"{name:44s} n={len(qs):6d}  insufficient"
    return f"{name:44s} n={len(qs):6d}  {ranged(average([value(q) for q in qs], [q['month'] for q in qs], wrong), wrong)}"


def report(res: dict, near: list | None = None) -> str:
    log, rows, why, out = res["log"], res["rows"], Counter(res["why"]), []
    closed, say, busy = rows["all"], out.append, why.pop(OPEN, 0)
    looks = sum(why.values())
    say(f"{looks:,} looks, and what each found:")
    for k, v in why.most_common():
        say(f"  {k:62s} {v / looks:6.1%}")
    say(f"{len(log):,} studies logged ({busy:,} more left out: {OPEN}); {len(closed):,} closed, from "
        f"{len({(q['asset'], q['event']) for q in closed}):,} events in {len({q['month'] for q in closed})} months. What became of them:")
    ways, total = Counter(q["outcome"] for q in log), Counter()
    for w in res["weeks"]:
        total.update({k: w[k][0] for k in ways if k in w})
    for k in sorted(ways):
        say(f"  {k:62s} {ways[k] / len(log):6.1%}  wrong weeks {total[k] / sum(total.values()):6.1%}")
    if not enough(closed):
        return "\n".join(out + ["So: insufficient"])
    j, met = judge(res, near), [q for q in closed if q["outcome"] != "expired"]
    came = average([float(q["outcome"] != "stopped") for q in met], [q["month"] for q in met])
    needed = sum(S.break_even(q["start"], q["stop"], q["tp1"]) for q in met) / len(met)
    say(f"  TP1 before the stop in {came['mean']:.1%} [{came['lo']:.1%}, {came['hi']:.1%}] of those that met either; from where they "
        f"started, {needed:.1%} needed")
    say(f"  The fees are {fees(closed):.4f}R a study")
    one, more, yes = j["one"], j["more"], lambda x: "YES" if x else "no"
    say(f"\n1 money after fees?    {one['mean']:+.4f}R, 95% range [{one['lo']:+.4f}, {one['hi']:+.4f}]: {yes(j['yes'][0])}")
    for k, v in {f"above {j['needs']:+.4f}R, the bar with {IDEAS} ideas": one["mean"] > j["needs"], **j["checks"]}.items():
        say(f"    {k}: {yes(v)}")
    say(f"2 better than chance?  the whole range above the wrong weeks' {j['chance']:+.4f}R: {yes(j['yes'][1])}")
    say(f"3 more agree, better?  {more['mean']:+.4f}R for each part more, 95% range [{more['lo']:+.4f}, {more['hi']:+.4f}]; "
        f"all of it above zero and above the wrong weeks' {j['level']:+.4f}R: {yes(j['yes'][2])}")
    say(f"So: {label(j)}\n")
    say("Closed studies, their average R after fees and its 95% range. By luck alone about one range in twenty leaves its wrong weeks out.")
    for r in ("all", *ROWS):
        say(line(r, rows[r], away(res, r)))
    for p in S.PARTS[:S.READ]:
        a, b = f"{p}: agrees", f"{p}: does not"
        for r in (a, b):
            say(line(r, rows[r], away(res, r)))
        if enough(rows[a]) and enough(rows[b]):
            wrong = [w[a][1] - w[b][1] for w in res["weeks"] if a in w and b in w]
            say(f"  {'the difference':51s}  {ranged(difference(rows[a], rows[b], wrong), wrong)}")
    say(line("counted from the look itself, all logged", log, away(res, "at once"), lambda q: q["once"] - q["fee"]))
    say(line("with twice the fees", closed, None, lambda q: q["gross"] - 2 * q["fee"]))
    say(line("without its five best", sorted(closed, key=net)[:-5]))
    for (name, _), a in zip(NEIGHBOURS, near or ()):
        say(f"neighbour: {name:43s} n={a['n']:6d}  {ranged(a)}")
    return "\n".join(out)


def ideas(res: dict, near: list) -> list:
    """This test's lines of IDEAS.csv, whole and in its order: each idea's closed studies, their average and its 95% range filled in."""
    named = [("The full rules", "all")] + [(f"The full rules, only: {r}", r) for r in ROWS if r.startswith(("look at", "made by", "count"))]
    named += [(f"The full rules, only where it {w.replace('does not', 'does not agree')}: {p}", f"{p}: {w}")
              for w in ("agrees", "does not") for p in S.PARTS[:S.READ]]
    out = []
    for name, r in named:
        qs = res["rows"].get(r, [])
        a = average([net(q) for q in qs], [q["month"] for q in qs], away(res, r)) if enough(qs) else None
        out.append((name, len(qs), *((f"{a[k]:+.3f}" for k in ("mean", "lo", "hi")) if a else ("insufficient", "", ""))))
    out += [(f"Neighbour: {name}", a["n"], *(f"{a[k]:+.3f}" for k in ("mean", "lo", "hi"))) for (name, _), a in zip(NEIGHBOURS, near)]
    with open(HERE / "IDEAS.csv", newline="") as f:
        was = {r["idea"]: r for r in csv.DictReader(f)}
    return [(was[name]["number"], was[name]["written"], name, was[name]["bars"], *figures, "RESULTS.md") for name, *figures in out]


def dry(ten: list) -> str:
    """DESIGN.md's mark for the dry run. ten: for each market, whether minus the fees lies in its range, if question 1 or 2 got a yes, and how
    far its average lies above minus the fees."""
    inside, yes, off = (sum(m[k] for m in ten) for k in range(3))
    good = "passed" if inside >= 8 and yes <= 1 and abs(off / 10) <= 0.025 else "NOT PASSED"
    return (f"The dry run: minus the fees inside the 95% range in {inside} of 10 (8 needed), a yes to question 1 or 2 in {yes} (1 allowed), "
            f"the ten averages together {off / 10:+.4f}R from minus the fees (0.025R allowed): {good}")


def made_of(market: dict) -> str:
    """What a run on history is made of: the Python, and the SHA-256 of each file and of the bars it was given."""
    of = [(f, (HERE / f).read_bytes()) for f in ("DESIGN.md", "IDEAS.csv", "levels.py", "study.py", "study_test.py", "later_test.py")]
    of += [(f"{a}, {len(b):,} bars", repr(b).encode()) for a, b in market.items()]
    return "\n".join([f"Python {sys.version.split()[0]}"] + [f"  {hashlib.sha256(x).hexdigest()}  {f}" for f, x in of])


def keep(res: dict, near: list) -> dict:
    """What --save writes: each row's figures, then every study and every wrong week, to hold against a second program."""
    rows = {}
    for r, qs in res["rows"].items():
        wrong = away(res, r)
        rows[r] = dict(average([net(q) for q in qs], [q["month"] for q in qs], wrong), wrong=sum(wrong) / len(wrong)) if enough(qs) else None
    return dict(rows=rows, near=near, log=res["log"], away=away(res, "all"), slopes=res["slopes"])


def run(market: dict, pool, near: bool = True) -> tuple:
    def jobs(change, weeks):
        return [(a, market[a], market["BTC"], market["ETH"], change, weeks) for a in TEN]
    res, out = gather(pool.map(work, jobs({}, True), 1)), []
    for _, change in NEIGHBOURS if near else ():
        closed = gather(pool.map(work, jobs(change, False), 1))["rows"]["all"]
        out.append(average([net(q) for q in closed], [q["month"] for q in closed]))
    return res, out


def main() -> None:
    p = argparse.ArgumentParser(allow_abbrev=False)
    p.add_argument("--made-up", nargs=2, type=int, metavar=("FROM", "TO"))
    p.add_argument("--history", metavar="LINK", help="where the owner said to run it")
    p.add_argument("--near", action="store_true", help="the neighbours on made-up markets too")
    p.add_argument("--save", metavar="FILE")
    a = p.parse_args()
    if bool(a.made_up) == bool(a.history):
        p.error("one of --made-up and --history")
    if a.history and not a.history.startswith("https://"):
        p.error("--history takes the link to the owner's word to run it")
    kept, dried = {}, []
    if a.save:
        open(a.save, "x").close()                                            # refused now, not after the run, if it is there already
    with Pool(4) as pool:
        for name in range(a.made_up[0], a.made_up[1] + 1) if a.made_up else ("history",):
            market = made_up(name) if a.made_up else {x: load(x) for x in TEN}
            print((f"MADE-UP PRICES, market {name}: nothing in them to find" if a.made_up else
                   f"MEASURED. 2021 to 2024, api.binance.us, 4-hour bars, 0.04% a side. The owner's word to run it: {a.history}\n"
                   + made_of(market)) + "\n", flush=True)                    # first, so that a run that breaks off leaves its trace
            res, near = run(market, pool, a.near or not a.made_up)
            if a.save:                                                       # before the report, so that a broken print can't lose it
                kept[name] = keep(res, near)
                Path(a.save).write_text(json.dumps(kept))
            print(report(res, near) + "\n", flush=True)
            if a.history:
                print("For IDEAS.csv:")
                csv.writer(sys.stdout, lineterminator="\n").writerows(ideas(res, near))
            else:
                j, fee = judge(res, near), fees(res["rows"]["all"])
                dried.append((j["one"]["lo"] <= -fee <= j["one"]["hi"], j["yes"][0] or j["yes"][1], j["one"]["mean"] + fee))
    if len(dried) == 10:
        print(dry(dried))


if __name__ == "__main__":
    main()
