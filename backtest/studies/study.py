#!/usr/bin/env python3
"""The daily studies, by DESIGN.md's rules: look() is one look at one asset, follow() is what became of it.

    study = look(engine, did, btc, eth)            # engine: levels.py's, fed to bar 0, the last closed bar
    if not study["why"]: ...                       # did: what each of its last six bars did; why: the reason there is no study
    outcome, r, end, start = follow(bars, i, study["side"], study["price"], study["stop"], study["tp1"], study["tp2"])

The history test (study_test.py) and the daily run call the same two functions. While the bars don't say yet, the outcome is "open".
Neither function places an order or sizes anything.
"""
from __future__ import annotations

import levels as L

WARM = 500                                     # bars before the first look
BACK = 6                                       # bars looked back over: the day since the last look
WAIT, OPEN = 1, 6                              # bar 1 waits; a study can start in bars 2 to 6
LIFE = 42                                      # whatever is left comes off at the close of bar 42, seven days after the look
COMES_BACK = True                              # it starts only at its price or better; a neighbour starts at bar 2's open, whatever the price
STOP_MOVES = True                              # past TP1 the stop is where it started; a neighbour leaves it where it was
MIN_PAYS = 1.0                                 # R after fees, at TP1
FLAT_BARS, FREAK_BARS = L.ATR_BARS, 84         # no look with a flat bar in the last 14, or a freak one in the last 84
ORDER = ("BTC", "ETH", "SOL", "HYPE", "ZEC")   # the order they are shown in, three at most
SHOWN = 3
PARTS = ("support and resistance", "liquidity hunt", "liquidity levels", "BTC and ETH", "Fibonacci", "order block",
         "anchored VWAP", "point of control")
READ = 6                                       # the first six can be read; the last two need volume


def flat(bar) -> bool:
    return bar[1] == bar[2] == bar[3] == bar[4]


def freak(bar) -> bool:
    """A wick to more than twice the body's top, or to less than half its bottom."""
    _, o, h, l, c = bar
    return h > 2 * max(o, c) or l < 0.5 * min(o, c)


def readable(bars, i) -> str | None:
    """Why bar i is no place to look from, if it isn't."""
    if i < WARM:
        return "too few bars"
    if any(flat(b) for b in bars[i - FLAT_BARS + 1:i + 1]):
        return "a flat bar in the last 14"
    if any(freak(b) for b in bars[i - FREAK_BARS + 1:i + 1]):
        return "a freak bar in the last 84"
    return None


def look(e: L.Engine, did: list, btc: L.Engine, eth: L.Engine) -> dict:
    """The study standing at bar 0, or why there is none. did: what each of the last six bars did, the oldest first."""
    B, i = e.bars, len(e.bars) - 1
    why = readable(B, i)
    if why:
        return dict(why=why)
    did = did[-BACK:]                                                         # a caller may keep more than the six
    back = next((k for k in range(BACK) if did[-1 - k]), None)
    if back is None:
        return dict(why="nothing happened")
    events = did[-1 - back]
    if len({v["direction"] for v in events}) > 1:
        return dict(why="both ways on one bar")
    s, price = events[0]["direction"], B[i][4]
    stop = (min if s > 0 else max)(v["stop"] for v in events)
    level = (max if s > 0 else min)(v["price"] if v["event"] == "hunt" else v["hi"] if s > 0 else v["lo"] for v in events)
    if any((b[3] <= stop) if s > 0 else (b[2] >= stop) for b in B[i - back + 1:i + 1]):
        return dict(why="its stop has traded")
    if (price - level) * s <= 0:
        return dict(why="back past its level")
    view = e.levels()
    aim = L.targets(s, price, stop, view)
    if aim["tp1"] is None or aim["tp1"]["pays"] < MIN_PAYS:
        return dict(why=aim["why"] or "TP1 pays too little")
    risk = (price - stop) * s
    study = dict(why=None, t=B[i][0], side=s, price=price, stop=stop, level=level, events=events, back=back, atr=view["atr"],
                 tp1=aim["tp1"]["price"], tp2=aim["tp2"] and aim["tp2"]["price"], aims=(aim["tp1"], aim["tp2"]),
                 risk=risk, fee=2 * L.FEE * price / risk)
    study["parts"] = parts(study, did, view["levels"], btc, eth)
    study["count"] = sum(v == 1 for v in study["parts"].values())
    return study


def parts(q: dict, did: list, levels: list, btc: L.Engine, eth: L.Engine) -> dict:
    """1 agrees, -1 is against, 0 says nothing, None can't be read without volume. The stop box runs from the stop to the price, the
    target box from there to TP1; what only touches a box's edge is in it."""
    s, stop_box, target_box = q["side"], sorted((q["stop"], q["price"])), sorted((q["price"], q["tp1"]))
    touches = lambda v, box: v["hi"] >= box[0] and v["lo"] <= box[1]
    inside = lambda v, box: box[0] <= v["price"] <= box[1]
    of = lambda kind: [v for v in levels if v["kind"] == kind]
    own = "support" if s > 0 else "resistance"
    zone = any(v["event"] != "hunt" for v in q["events"]) or any(touches(v, stop_box) for v in of(own))
    hunts = next((h for h in ([v for v in d if v["event"] == "hunt"] for d in reversed(did)) if h), [])
    ways = {v["direction"] for v in hunts}
    hunt = 0 if len(ways) != 1 else 1 if s in ways else -1
    aimed = any(v["kind"] == "liquidity" for v in q["aims"][0]["levels"])
    behind = any(v["side"] == ("low" if s > 0 else "high") and v["taken"] is None and inside(v, stop_box) for v in of("liquidity"))
    majors = [L.shared(v, btc, eth)["shared"] for v in hunts] if hunt == 1 else []
    fib = of("fibonacci")
    leg = 0 if not fib else 1 if (fib[0]["leg"] == "up") == (s > 0) else -1
    good = any((v["name"] == "bullish") == (s > 0) and touches(v, stop_box) for v in of("order block"))
    bad = any((v["name"] == "bullish") != (s > 0) and touches(v, target_box) for v in of("order block"))
    says = (int(zone), hunt, int(aimed) - int(behind),
            1 if "both" in majors else -1 if majors and set(majors) == {"neither"} else 0,
            leg if any(inside(v, stop_box if leg > 0 else target_box) for v in fib) else 0,
            int(good) - int(bad), None, None)
    return dict(zip(PARTS, says))


def follow(bars, i: int, side: int, price: float, stop: float, tp1: float, tp2: float | None = None) -> tuple:
    """What became of a study looked at from bars[i]: (outcome, R before fees or None, the bar it ended on, the price it started at).
    R stays the price to the stop, as shown at the look, also where it starts at a better price."""
    s, risk = side, (price - stop) * side
    past = lambda x, level, way: (x - level) * way >= 0                       # at the level or beyond it, going that way
    for k in range(i + WAIT, i + OPEN + 1):
        if k == len(bars):
            return "open", None, None, None
        _, o, h, l, c = bars[k]
        worst, best = (l, h) if s > 0 else (h, l)
        early = k == i + WAIT                                                 # bar 1 can end a study, never start one
        if past(worst if early else o, stop, -s):
            return "never triggered: stop first", None, k, None
        if past(best if early else o, tp1, s):
            return "never triggered: TP1 first", None, k, None
        if early:
            continue
        if past(o, price, -s) or not COMES_BACK:                              # it opens at the price or better
            return ended(bars, k, i + LIFE, s, o, stop, tp1, tp2, risk, True)
        if past(worst, price, -s):                                            # it comes to the price inside the bar
            return ended(bars, k, i + LIFE, s, price, stop, tp1, tp2, risk, False)
        if past(best, tp1, s):
            return "never triggered: TP1 first", None, k, None
    return "never triggered: price did not come back", None, k, None


def ended(bars, k: int, last: int, s: int, start: float, stop: float, tp1: float, tp2: float | None, risk: float, whole: bool) -> tuple:
    """How a study that started in bar k ended. whole: from the bar's open. If not, its high and low may have come before the start."""
    past = lambda x, level, way: (x - level) * way >= 0
    got, left, first = 0.0, 1.0, k
    for k in range(first, last + 1):
        if k == len(bars):
            return "open", None, None, start
        _, o, h, l, c = bars[k]
        worst, best = (l, h) if s > 0 else (h, l)
        inside = k == first and not whole
        if past(worst, stop, -s):                                             # the stop comes first; a bar that opens past it leaves at its open
            out = o if not inside and past(o, stop, -s) else stop
            return ("stopped" if left == 1 else "TP1"), got + left * (out - start) * s / risk, k, start
        if inside:
            best = c                                                          # a target counts there only if the bar closes at it or past it
        if left == 1 and past(best, tp1, s):
            off = 1.0 if tp2 is None else 0.5
            got, left = off * (tp1 - start) * s / risk, 1 - off
            stop = start if STOP_MOVES else stop                              # in force from the next bar
            if not left:
                return "TP1", got, k, start
        if left < 1 and past(best, tp2, s):
            return "TP2", got + left * (tp2 - start) * s / risk, k, start
    return ("expired" if left == 1 else "TP1"), got + left * (c - start) * s / risk, k, start


def break_even(start: float, stop: float, tp1: float, half: bool = False) -> float:
    """How often TP1 must come before the stop for nothing to be won or lost, after fees: (1 + fees in R) / (1 + reward in R).
    half: the stricter figure, where only half comes off at TP1 and the rest always comes back to the start."""
    reward = (tp1 - start) / (start - stop)
    return (1 + 2 * L.FEE * start / abs(start - stop)) / (1 + reward / (2 if half else 1))


def shown(found: dict) -> list:
    """The day's studies, by asset, in the fixed order: three at most, never by the count or the reward."""
    return [a for a in ORDER if found.get(a) and not found[a]["why"]][:SHOWN]
