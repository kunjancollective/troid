#!/usr/bin/env python3
"""troid's level engine (the overhaul handoff, 2026-12-28, Task 1): closed 4-hour bars in, levels out, each with the bars
that made it. A level is drawn by a rule fixed here, never by eye.

    view = levels(bars)              # bars: (t, open, high, low, close), oldest first; t is the open, in UTC seconds
    e = Engine()                     # the same, one bar at a time:
    for b in bars: did = e.add(b)    #   what that bar did (a hunt, a bounce, a break), each with its stop
    view = e.levels()                #   what stands at its close, for the bar about to open

It can't look ahead: an Engine holds only the bars it has been given, so what it says of one bar is the same whatever comes
after, and it refuses a bar that has not closed. A gap, a repeat or a broken candle is refused too, never patched; a gap that
came already filled with flat bars looks like a quiet market, and passes. Give it 500 bars or more: a level can rest on the last
180 and on swings before them.

Hunts, bounces and breaks are levels_test.py's rules exactly: test_levels.py makes its trades in RESULTS.md again from this file.
So a distance of exactly 0.25 or 0.5 ATR can fall either way by a float's last digit, as it did there (19 of the stored bars).
The zones, liquidity levels, shared hunts, Fibonacci lines, order blocks and targets were tested on history once, together, as the
daily studies' full rules (2021 to 2024, RESULTS.md): no measured edge, and it lost money after fees. The wave count has not been
tested as drawn: wave_test.py tested trades at the ends of waves 2 and 4, from turns found a little differently (RESULTS.md).
A level is a place on a chart, not a forecast.
"""
from __future__ import annotations

import time
from bisect import bisect_right
from collections import deque

BAR, DAY = 14400, 86400
SWING = 3                                  # a swing stands above (below) the 3 bars each side, no tie: known 3 bars later
ATR_BARS = 14                              # the plain mean of the last 14 true ranges, not Wilder's
ZONE_BARS, ZONE_SWINGS, ZONE_ATR = 180, 3, 0.5
ROLE_ATR = 0.25                            # a close further than this beyond a zone changes its role
EQUAL_BARS, EQUAL_ATR = 120, 0.25
WICK_STOP_ATR, ZONE_STOP_ATR = 0.1, 0.5
SHARED_BARS = 3                            # BTC and ETH: the same bar or the 3 before it
HUNTED = ("prior day high", "prior day low", "prior week high", "prior week low", "equal highs", "equal lows")
FIBONACCI = (0.382, 0.5, 0.618, 0.786)
WAVE_ATR = 3.0                             # waves turn when price closes 3 ATR back from the extreme (wave_test.py, k = 3)
SAME_ATR = 0.25                            # two targets this close are one
FEE = 0.0004                               # a side, of the entry, as in the tests
MIN_STOP = 0.002                           # of the entry: the tests took no trade with a stop this close
NEEDS_VOLUME = "needs volume"


class Engine:
    """Levels from the bars given so far. swings_from: ignore swings before that bar (RESULTS.md's runs began at bar 200, so their
    first swing is bar 197). clock: when the bars were read, in UTC seconds; now, unless given. A candle read before its close and
    added after it would pass for a closed one, so add each as it is read, or give the time it was."""

    def __init__(self, swings_from: int = 0, clock=time.time):
        self.swings_from, self.clock = swings_from, clock
        self.bars, self.tr, self.atrs = [], [], []
        self.highs, self.lows = deque(), deque()              # confirmed swings (bar, price), the last 180 bars
        self.open_highs, self.open_lows = [], []              # those of the last 120 that no later bar has traded through
        self.last_high = self.last_low = None                 # the last confirmed swing of each kind
        self.day = self.week = self.prior_day = self.prior_week = None
        self.blocks, self.broken = [], {1: None, -1: None}    # order blocks; the last swing closed beyond, up and down
        self.turns, self.leg, self.far = [], 1, None          # wave turns (bar, price); the leg's direction and extreme
        self.hunts = {}                                       # level name -> the times of its hunts

    # -- one closed bar ------------------------------------------------------------------------------------------------
    def add(self, bar) -> list:
        """What this bar did: hunts, then a bounce or a break. direction: 1 up, -1 down. Two events of one bar can point opposite
        ways, and a bar that hunts two levels the same way, with one stop, is one trade."""
        t, *prices = bar
        o, h, l, c = (float("nan" if p is None else p) for p in prices)       # a feed can send them as text, or leave one out
        B, i = self.bars, len(self.bars)
        if t + BAR > self.clock():
            raise ValueError(f"bar {t} has not closed yet")
        if B and t != B[-1][0] + BAR:
            raise ValueError(f"bar {t} does not follow {B[-1][0]} by 4 hours: a gap, a repeat or the wrong order")
        if t % BAR or not (0 < l <= o <= h < float("inf") and l <= c <= h):   # each compared: a missing price is nan
            raise ValueError(f"bar {t} is not a 4-hour candle: {bar}")
        B.append((t, o, h, l, c))
        self.tr.append(max(h, B[i - 1][4]) - min(l, B[i - 1][4]) if i else 0.0)
        atr = sum(self.tr[-ATR_BARS:]) / ATR_BARS if i >= ATR_BARS else None
        self.atrs.append(atr)
        self._period(i)
        self._order_blocks(i)                                 # against the swings known before this bar
        self._swing(i)
        did = self._hunted(i, atr) + self._zone_event(i, atr) if atr else []
        self.open_highs = [s for s in self.open_highs if s[1] >= h]
        self.open_lows = [s for s in self.open_lows if s[1] <= l]
        self._turn(i, atr)
        return did

    def _period(self, i):
        """The high and low of the bar's UTC day and week (from Monday), and of the full day and week before them."""
        t, _, h, l, _ = self.bars[i]
        for name, key, full in (("day", t // DAY, 6), ("week", (t // DAY + 3) // 7, 42)):
            p = getattr(self, name)
            if p is None or p["key"] != key:
                setattr(self, "prior_" + name, p if p and p["bars"] == full else None)
                p = dict(key=key, bars=0, high=(i, h), low=(i, l))
                setattr(self, name, p)
            p["bars"] += 1
            if h > p["high"][1]:
                p["high"] = (i, h)
            if l < p["low"][1]:
                p["low"] = (i, l)

    def _swing(self, i):
        B, j = self.bars, i - SWING
        if j - SWING >= 0 and j >= self.swings_from:
            around = [B[x] for x in range(j - SWING, i + 1) if x != j]
            if all(B[j][2] > x[2] for x in around):
                self.last_high = (j, B[j][2])
                self.highs.append(self.last_high)
                self.open_highs.append(self.last_high)
            if all(B[j][3] < x[3] for x in around):
                self.last_low = (j, B[j][3])
                self.lows.append(self.last_low)
                self.open_lows.append(self.last_low)
        for q in (self.highs, self.lows):
            while q and q[0][0] <= i - ZONE_BARS:
                q.popleft()
        self.open_highs = [s for s in self.open_highs if s[0] > i - EQUAL_BARS]
        self.open_lows = [s for s in self.open_lows if s[0] > i - EQUAL_BARS]

    # -- what the bar did ----------------------------------------------------------------------------------------------
    def _hunted(self, i, atr):
        """From an open inside a liquidity level, price traded through it, by any amount, and closed back inside. A bar that does
        it to both sides of the same pair hunted neither. taken: when an earlier bar of the same day or week had already traded
        through the level, None if this bar was the first; the tests counted both. Equal levels are judged with this bar in the
        ATR, as tested: a big bar can bring two swings within 0.25 ATR and hunt a level that no view before it showed. At a day's
        or week's last close levels() has moved on to the one just ended: a study shows the hunt's own level."""
        t, o, h, l, c = self.bars[i]
        pairs = [("prior day high", "prior day low", *self._ends(self.prior_day), self.day["bars"]),
                 ("prior week high", "prior week low", *self._ends(self.prior_week), self.week["bars"]),
                 ("equal highs", "equal lows", self._equal(1, atr, c, h), self._equal(-1, atr, c, l), 1)]
        did = []
        for high, low, hi, lo, bars in pairs:
            up = hi is not None and h > hi[0] > c and o < hi[0]
            down = lo is not None and l < lo[0] < c and o > lo[0]
            if up == down:
                continue
            name, (price, made) = (low, lo) if down else (high, hi)
            did.append(dict(event="hunt", name=name, direction=1 if down else -1, price=price, bars=self._times(made),
                            taken=self._through(price, -1 if down else 1, i + 1 - bars, i), t=t,
                            stop=l - WICK_STOP_ATR * atr if down else h + WICK_STOP_ATR * atr))
            self.hunts.setdefault(name, []).append(t)
        return did

    @staticmethod
    def _ends(p):
        return ((p["high"][1], [p["high"][0]]), (p["low"][1], [p["low"][0]])) if p else (None, None)

    def _through(self, price, side, first, end):
        """The time of the first bar from `first`, before `end`, to trade above a price (side 1) or below it (-1), or None."""
        return next((b[0] for b in self.bars[first:end] if (b[2] - price if side > 0 else price - b[3]) > 0), None)

    def _equal(self, side, atr, near, reach):
        """Equal highs (side 1) or lows (-1): neighbouring unbroken swings within 0.25 ATR; the level is the outer of the two. Of
        several, the nearest to `near`. (price, bars) or None; the bars are the swings within 0.25 ATR of the level that `reach`
        is past. A high that a later one traded through, by a cent, is broken: those two are not equal highs."""
        swings = self.open_highs if side > 0 else self.open_lows
        q, best = sorted(p for _, p in swings), None
        for a, z in zip(q, q[1:]):
            if z - a <= EQUAL_ATR * atr:
                m = z if side > 0 else a
                if best is None or abs(m - near) < abs(best - near):
                    best = m
        near = [(j, p) for j, p in swings if best is not None and abs(p - best) <= EQUAL_ATR * atr]
        return (best, [j for j, p in near if (reach - p) * side > 0]) if near else None

    def _zone_event(self, i, atr):
        """A bounce (price entered a zone and closed back out on the side it came from) or a break (a close more than 0.25 ATR
        beyond it, from inside or from its other side). One a bar: the lowest zone that qualifies, as tested. This bar is in the
        ATR, as tested: a big one can bring three swings within 0.5 ATR and make a zone no view before it showed. levels() draws
        zones that share no swing, so the event's own zone can overlap a drawn one without being it: a study shows the event's.
        name: what levels() would call that zone at this close, so a break up through resistance names a support, and a bounce
        that closes less than 0.25 ATR beyond a zone with the other role names only a zone. turned: whether this bar changed its
        role; a support that price only dipped into keeps it. A close just past a zone, then one further on by a bar that does
        not trade back into it, changes the role with no event."""
        t, _, h, l, c = self.bars[i]
        pc, P = self.bars[i - 1][4], sorted(p for q in (self.highs, self.lows) for _, p in q)
        for a in range(len(P) - ZONE_SWINGS + 1):
            z = bisect_right(P, P[a] + ZONE_ATR * atr)
            if z - a < ZONE_SWINGS:
                continue
            lo, hi = P[a], P[z - 1]
            if pc > hi and l <= hi and c > hi:
                event, side = "bounce", 1
            elif pc < lo and h >= lo and c < lo:
                event, side = "bounce", -1
            elif pc <= hi and c > hi + ROLE_ATR * atr:
                event, side = "break", 1
            elif pc >= lo and c < lo - ROLE_ATR * atr:
                event, side = "break", -1
            else:
                continue
            made = sorted(j for q in (self.highs, self.lows) for j, p in q if lo <= p <= hi)
            role, changed = self._role(lo, hi, made[0], i)
            return [dict(event=event, name="zone" if role == -side else "support" if side > 0 else "resistance", direction=side,
                         lo=lo, hi=hi, turned=changed == i, bars=self._times(made), t=t,
                         stop=lo - ZONE_STOP_ATR * atr if side > 0 else hi + ZONE_STOP_ATR * atr)]
        return []

    def _order_blocks(self, i):
        """The last opposite candle, from its high to its low, before the first close beyond the previous swing. It stands until a
        close through it, also once price has traded back into it, or for 180 bars, as a swing does in a zone."""
        B, c = self.bars, self.bars[i][4]
        self.blocks = [b for b in self.blocks if b["candle"] > i - ZONE_BARS
                       and not (c < b["lo"] if b["side"] > 0 else c > b["hi"])]
        for side, swing in ((1, self.last_high), (-1, self.last_low)):
            if swing is None or self.broken[side] == swing or (c - swing[1]) * side <= 0:
                continue
            self.broken[side] = swing
            m = next((x for x in range(i - 1, max(i - ZONE_BARS, -1), -1) if (B[x][4] - B[x][1]) * side < 0), None)
            if m is None or any(b["candle"] == m for b in self.blocks):
                continue
            lo, hi = B[m][3], B[m][2]
            if not any((B[x][4] < lo if side > 0 else B[x][4] > hi) for x in range(m + 1, i)):
                self.blocks.append(dict(side=side, lo=lo, hi=hi, candle=m, close=i, swing=swing[0]))

    def _turn(self, i, atr):
        """Wave turns: the extreme of a leg, known once a later bar closes 3 ATR back from it, one turn a bar. The next leg's
        extreme is the real one since the turn (wave_test.py restarts it at the bar that confirmed the turn, so misses some)."""
        if not atr:
            return
        B, d, price = self.bars, self.leg, 2 if self.leg > 0 else 3
        if self.far is None or (B[i][price] - B[self.far][price]) * d > 0:
            self.far = i
        elif (B[self.far][price] - B[i][4]) * d >= WAVE_ATR * atr:
            self.turns = self.turns[-5:] + [(self.far, B[self.far][price])]      # six make a count
            self.leg, back = -d, 3 if d > 0 else 2
            self.far = (min if d > 0 else max)(range(self.far + 1, i + 1), key=lambda x: B[x][back])

    # -- what stands at the last bar's close ----------------------------------------------------------------------------
    def levels(self) -> dict:
        """Every level that stands at the last closed bar, for the bar about to open. bars: the open times of the bars that
        made each level. None at all while there is no ATR: before 15 bars, or after 14 that never moved."""
        if not self.bars:
            raise ValueError("no bars")
        view = dict(t=self.bars[-1][0], close=self.bars[-1][4], atr=self.atrs[-1], levels=[])
        if view["atr"]:
            view["levels"] = (self._zones() + self._liquidity() + self._fibonacci() + self._standing_blocks() + self._elliott()
                              + self._volume())
        return view

    def _times(self, bars):
        return [self.bars[j][0] for j in bars]

    def _zones(self):
        """Support and resistance. Zones share no swing: the one with most is taken first (then the narrower, then the one
        touched last, then the lower). Their width is in today's ATR, so one can come or go without a new swing. A zone with
        price inside, or just past it without the close that changes its role, is only a zone. was, changed: a change of role
        since it had three swings. The role it had then can come from an earlier close; an earlier change was not this zone's.
        changed is a date on the chart, and the zone may only have been drawn later: a test on history acts on an event's turned,
        or on a view whose t is that date."""
        i, c = len(self.bars) - 1, self.bars[-1][4]
        pool = sorted([(p, j, "high") for j, p in self.highs] + [(p, j, "low") for j, p in self.lows])
        out = []
        while True:
            best = None
            for a in range(len(pool) - ZONE_SWINGS + 1):
                z = bisect_right(pool, (pool[a][0] + ZONE_ATR * self.atrs[i], i, "z"))
                if z - a >= ZONE_SWINGS:                        # rounded: a float's last digit is no narrower zone
                    key = (z - a, -round((pool[z - 1][0] - pool[a][0]) / c, 9), max(s[1] for s in pool[a:z]))
                    if best is None or key > best[0]:
                        best = (key, a, z)
            if best is None:
                break
            swings = pool[best[1]:best[2]]
            del pool[best[1]:best[2]]
            lo, hi, made = swings[0][0], swings[-1][0], sorted(s[1] for s in swings)
            here, (last, changed) = (c > hi) - (c < lo), self._role(lo, hi, made[0], i)
            if changed is not None and changed < made[ZONE_SWINGS - 1] + SWING:
                changed = None
            zone = dict(kind="support" if here > 0 else "resistance", lo=lo, hi=hi, bars=self._times(made),
                        was=None if changed is None else "resistance" if last > 0 else "support",
                        changed=None if changed is None else self.bars[changed][0])
            if not here or last == -here:
                zone.update(kind="zone", was=None, changed=None, why="price is inside it" if not here else
                            f"still {'support' if last > 0 else 'resistance'}: price is past it by less than 0.25 ATR")
            out.append(zone)
        return sorted(out, key=lambda z: z["lo"])

    def _role(self, lo, hi, first, i):
        """The side of the last close more than 0.25 ATR beyond the zone since its first swing (1 above it, -1 below, 0 none),
        and the bar that first closed there after such a close on the other side (None: it has had one role)."""
        last, run = 0, None
        for k in range(i, first - 1, -1):
            atr = self.atrs[k]
            if atr is None:
                break
            side = (self.bars[k][4] > hi + ROLE_ATR * atr) - (self.bars[k][4] < lo - ROLE_ATR * atr)
            if side and side == -last:
                return last, run
            if side:
                last, run = side, k
        return last, None

    def _liquidity(self):
        """The prior UTC day's and week's high and low, and equal highs and lows: from price outward, the outer of two unbroken
        swings within 0.25 ATR, named with every other within 0.25 ATR of it on either side. taken: the bar that has since traded
        through it, if one has."""
        i, out = len(self.bars) - 1, []
        opens = self.bars[i][0] + BAR                           # at a day's last close, the day just ended is the prior day
        for name, key, full in (("day", opens // DAY, 6), ("week", (opens // DAY + 3) // 7, 42)):
            now = getattr(self, name)
            p = getattr(self, "prior_" + name) if now["key"] == key else now if now["bars"] == full else None
            if not p:
                continue
            since = i + 1 if p is now else i + 1 - now["bars"]
            for side in ("high", "low"):
                j, price = p[side]
                out.append(dict(kind="liquidity", name=f"prior {name} {side}", side=side, price=price, bars=self._times([j]),
                                taken=self._through(price, 1 if side == "high" else -1, since, i + 1)))
        near = EQUAL_ATR * self.atrs[i]
        for side, name, swings in (("high", "equal highs", self.open_highs), ("low", "equal lows", self.open_lows)):
            q = sorted(swings, key=lambda s: s[1], reverse=side == "low")
            while len(q) > 1:                                   # a swing belongs to one level
                price = q[1][1]
                if abs(price - q[0][1]) > near:
                    q = q[1:]
                    continue
                made = [s for s in q if abs(s[1] - price) <= near]
                out.append(dict(kind="liquidity", name=name, side=side, price=price, taken=None,
                                bars=self._times(sorted(j for j, _ in made))))
                q = q[len(made):]
        return out

    def _fibonacci(self):
        """The retracements of the leg between the last confirmed swing high and swing low, run to the highest high and the lowest
        low of the bars between the two (the owner's choice, 2026-12-30): back from whichever end came later, even where price
        has since left the leg. Where both ends move, the leg nearly always turns round. A swing gives way only to a point past
        it; of bars that tie between them, the last is named. bars: the leg's two ends. None before both swings are known, or
        while one bar is both ends: most bars can't show which side came last. So the low of the swing high's own bar and the
        high of the swing low's don't count, and can reach past the leg."""
        if not self.last_high or not self.last_low:
            return []
        B, (a, z) = self.bars, sorted((self.last_high[0], self.last_low[0]))
        between = range(z - 1, a, -1)                          # from the later swing back: max and min keep the first they meet
        jh, high = max([self.last_high, *((k, B[k][2]) for k in between)], key=lambda s: s[1])
        jl, low = min([self.last_low, *((k, B[k][3]) for k in between)], key=lambda s: s[1])
        if jh == jl:
            return []
        up = jl < jh
        return [dict(kind="fibonacci", name=str(r), price=high - r * (high - low) if up else low + r * (high - low),
                     leg="up" if up else "down", bars=self._times(sorted((jh, jl)))) for r in FIBONACCI]

    def _standing_blocks(self):
        """bars: the swing, the candle, the close beyond the swing."""
        return [dict(kind="order block", name="bullish" if b["side"] > 0 else "bearish", lo=b["lo"], hi=b["hi"],
                     bars=self._times([b["swing"], b["candle"], b["close"]])) for b in self.blocks]

    def _elliott(self):
        """A wave count, only if all three rules pass: wave 2 stays beyond the start of wave 1, wave 3 is not the shortest of
        1, 3 and 5, wave 4 stays out of wave 1. Before wave 5 has ended, wave 3 must already be longer than wave 1. Every label
        must sit on the extreme of its wave: a wick back past a turn, which no close confirmed as a new one, ends the count.
        invalidation: the end of its last finished wave. Price past it and the count is gone: that wave had not ended, or wave 5
        had, before a close confirmed it, and the count can come back as five waves done. While wave 5 is under way, wave 1's end,
        where rule 3 breaks and wave_test.py put its stop, lies further out. Five waves done are drawn only if wave 5 ended past
        the end of wave 3: the rules allow one that didn't, and the owner leaves those out (2026-12-30). A count never adds to the
        alignment."""
        B, i = self.bars, len(self.bars) - 1
        for n in (5, 6):                                       # wave 5 under way, or five waves done; never both
            if len(self.turns) < n:
                break
            at, p = zip(*self.turns[-n:])
            s = 1 if p[1] > p[0] else -1
            w = [abs(b - a) for a, b in zip(p, p[1:])]
            third = w[2] > w[0] if n == 5 else not (w[2] < w[0] and w[2] < w[4])
            fifth = n == 5 or (p[5] - p[3]) * s > 0
            if not ((p[2] - p[0]) * s > 0 and (p[4] - p[1]) * s > 0 and third and fifth):
                continue
            waves = zip(at, (*at[1:], i), p, (s, -s) * 3)       # each wave's bars, start and direction, the open one too
            if any((B[k][3 if d > 0 else 2] - start) * d < 0 for a, z, start, d in waves for k in range(a + 1, z + 1)):
                continue
            return [dict(kind="elliott", name="wave 5 under way" if n == 5 else "five waves done", points=list(p),
                         leg="up" if s > 0 else "down", bars=self._times(at), invalidation=p[-1], alignment=False)]
        return []

    def _volume(self):
        out = [dict(kind="anchored VWAP", name=f"from the last swing {side}", status=NEEDS_VOLUME, bars=self._times([s[0]]))
               for side, s in (("high", self.last_high), ("low", self.last_low)) if s]
        if len(out) == 2:
            out.append(dict(kind="point of control", name="between the last swing high and low", status=NEEDS_VOLUME,
                            bars=self._times(sorted((self.last_high[0], self.last_low[0])))))
        return out


def levels(bars, clock=time.time) -> dict:
    """The levels standing at the last of these closed bars."""
    e = Engine(clock=clock)
    for b in bars:
        e.add(b)
    return e.levels()


def shared(hunt: dict, btc: Engine, eth: Engine) -> dict:
    """Whether BTC and ETH each hunted their own matching level (the same name: early in a day or week theirs may be the prior
    one's) in the hunt's bar or the 3 before it: both, one or neither. A hunt by BTC or ETH itself counts as its own. None where
    either engine lacks those bars, or the 120 and a swing before them that its levels need. Only a hunt has a matching level."""
    if hunt["name"] not in HUNTED:
        raise ValueError(f"no hunt's level: {hunt['name']}")
    first, out = hunt["t"] - SHARED_BARS * BAR, {}
    for name, e in (("BTC", btc), ("ETH", eth)):
        known = bool(e.bars) and e.bars[0][0] <= first - (EQUAL_BARS + SWING) * BAR and hunt["t"] <= e.bars[-1][0]
        out[name] = max((t for t in e.hunts.get(hunt["name"], []) if first <= t <= hunt["t"]), default=False) if known else None
    n = None if None in out.values() else sum(1 for x in out.values() if x)
    return dict(out, shared=None if n is None else ("neither", "one", "both")[n])


def targets(direction: int, entry: float, stop: float, view: dict, fee: float = FEE, zones: bool = True) -> dict:
    """TP1 and TP2: the next two opposing levels past the entry, those within 0.25 ATR of each other as one: liquidity not yet
    taken and, unless zones is False, the near edge of a zone. Order blocks, Fibonacci and wave counts are not aimed at.
    pays: the reward in R (R is the entry to the stop) less the fees in R. tp1 can be a drawn zone that shares swings with the
    event's own; tp2 can lie inside the zone that is tp1, and is None where no second level is left. A zone counts by where it
    lies from the entry, so a long whose next open has fallen back through a zone drawn as support is aimed at it first.
    study: whether TP1 pays 1R or more; why: what is wrong if it isn't. A stop the next open has already passed, or left within
    0.2% of the entry, is no study: the tests took no such trade. Nor is one below zero, which a crash inside 14 bars can give."""
    if direction not in (1, -1) or not (entry > 0 and fee >= 0) or stop != stop:                         # nan is not itself
        raise ValueError(f"no trade to aim: direction {direction}, entry {entry}, stop {stop}, fee {fee}")
    side, edge, ahead = "high" if direction > 0 else "low", "lo" if direction > 0 else "hi", []
    risk = (entry - stop) * direction
    if stop <= 0 or risk <= MIN_STOP * entry:
        return dict(tp1=None, tp2=None, study=False, why="the stop is not above zero" if stop <= 0 else
                    "the stop is within 0.2% of the entry, or already passed")
    for v in view["levels"]:
        if v["kind"] == "liquidity" and v["side"] == side and v["taken"] is None:
            ahead.append((v["price"], v))
        elif zones and v["kind"] in ("support", "resistance", "zone"):
            ahead.append((v[edge], v))
    tps = []
    for price, v in sorted((x for x in ahead if (x[0] - entry) * direction > 0), key=lambda x: (x[0] - entry) * direction):
        if tps and (price - tps[-1]["price"]) * direction <= SAME_ATR * view["atr"]:
            tps[-1]["levels"].append(v)
        elif len(tps) < 2:
            tps.append(dict(price=price, pays=((price - entry) * direction - 2 * fee * entry) / risk, levels=[v]))
        else:
            break
    why = "no opposing level" if not tps else "TP1 pays less than 1R after fees" if tps[0]["pays"] < 1 else None
    return dict(tp1=tps[0] if tps else None, tp2=tps[1] if len(tps) > 1 else None, study=why is None, why=why)
