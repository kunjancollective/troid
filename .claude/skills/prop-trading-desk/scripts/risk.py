#!/usr/bin/env python3
"""Position sizing and drawdown-budget calculator for funded / prop accounts.

Stdlib only. No network: pass in price and ATR (fetch them from TradingView first).

This script never places an order. It returns parameters for a human to execute.

  python risk.py budget --config config.json
  python risk.py size --config config.json --symbol BTCUSDT --side long \
      --entry 78050 --stop 76900 --target 80400
  python risk.py size --config config.json --symbol BTCUSDT --side long \
      --entry 78050 --stop-atr 1.5 --atr 940 --target-r 2
"""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path

# ------------------------------------------------------------------- balances

# The balances every figure here is worked out from, checked in this one place before any of them is: each a number above
# zero, or text that is plainly one ("102,000"), as ask troid's tools check theirs (balances() in web/api/troid.js).
# Anything else stops the script, which names the field and what it held, used by the profile or not. Until 2026-12-29 a
# day start of 0 gave a $100,000 2-Step at $96,000 a daily floor of -$5,000 and a trade that read OK, where a day that
# began at $102,000 is $1,000 past its limit; "102,000" and a blank gave a traceback.
BALANCES = ("initial_balance", "current_balance", "current_equity", "day_start_balance", "high_water_mark")
BALANCES_NEEDED = ("initial_balance", "current_balance")      # each of the others falls back to one of these when left out
PLAIN_NUMBER = re.compile(r"([0-9]+|[1-9][0-9]{0,2}(,[0-9]{3})+)(\.[0-9]+)?")   # commas between thousands only: "102,00" isn't 10200, nor "0,500" 500


def balances(account: dict) -> tuple[dict, list[str]]:
    """Return (the account with its balances as numbers, what is wrong with each one that can't be read as one).

    A field left out stays out, and the budget model below fills it in. One that is there and null is refused, where ask
    troid takes it as left out: nobody has filled that field in, and another balance in its place would be a guess at the
    room left.
    """
    checked, bad = dict(account), []
    for field in BALANCES:
        if field not in account and field not in BALANCES_NEEDED:
            continue
        value = number = account.get(field)
        if isinstance(value, str) and PLAIN_NUMBER.fullmatch(value.strip()):
            number = float(value.strip().replace(",", ""))
        # type(), so that true isn't 1. NaN, infinity and a number too long for a float all fail the comparison
        if type(number) in (int, float) and 0 < number <= sys.float_info.max:
            checked[field] = number
        else:
            got = json.dumps(value, ensure_ascii=False)[:40] if field in account else "nothing"      # as the config has it
            bad.append(f"{field} must be a number above zero (got {got})")
    return checked, bad


# ---------------------------------------------------------------- budget model


def daily_floor(cfg: dict) -> tuple[float, float]:
    """Return (floor, limit_amount) for today's loss limit.

    Bitfunded FAQ: the daily limit is a FIXED amount = daily% x INITIAL balance, resetting
    each day. Today's net P&L (equity - day_start) offsets it, so profit made today widens
    the room and loss made today narrows it. The limit itself never moves.
    """
    acct, rules = cfg["account"], cfg["rules"]
    pct = rules.get("max_daily_loss_pct", 0)
    limit = (pct / 100.0) * acct["initial_balance"]
    day_start = acct.get("day_start_balance", acct["current_balance"])
    return day_start - limit, limit


def drawdown_floor(cfg: dict) -> float:
    """Return the equity level at which the account is dead."""
    acct, rules = cfg["account"], cfg["rules"]
    pct = rules.get("max_total_drawdown_pct", 0)
    dd_type = rules.get("drawdown_type", "static")
    initial = acct["initial_balance"]

    if dd_type == "static":
        return initial - (pct / 100.0) * initial

    # trailing / trailing_eod both track a high-water mark; the config supplies
    # the EOD-only mark when the firm measures it that way. The floor sits a fixed
    # amount below the mark, max% of the INITIAL balance (BrightFunded's 1-Step table:
    # high 104,000 -> floor 98,000 on 100,000), not max% of the mark itself.
    hwm = acct.get("high_water_mark", initial)
    floor = hwm - (pct / 100.0) * initial
    if rules.get("trailing_stops_at_initial", False):
        # Once the floor reaches the starting balance it stops climbing.
        floor = min(floor, initial)
    return floor


def budgets(cfg: dict) -> dict:
    acct = cfg["account"]
    rules = cfg["rules"]

    # Most firms count unrealised PnL toward the daily limit, so equity is the
    # right measure. Fall back to balance when equity isn't supplied.
    equity = acct.get("current_equity", acct["current_balance"])
    measure = equity if rules.get("daily_loss_includes_unrealized", True) \
        else acct["current_balance"]

    d_floor, d_basis = daily_floor(cfg)
    dd_flr = drawdown_floor(cfg)

    d_budget = measure - d_floor
    dd_budget = equity - dd_flr

    if d_budget <= dd_budget:
        binding, effective = "daily loss limit", d_budget
    else:
        binding, effective = "max drawdown", dd_budget

    return {
        "equity": equity,
        "daily_floor": d_floor,
        "daily_basis": d_basis,
        "daily_budget": d_budget,
        "drawdown_floor": dd_flr,
        "drawdown_type": rules.get("drawdown_type", "static"),
        "drawdown_budget": dd_budget,
        "effective_budget": effective,
        "binding": binding,
    }


# ------------------------------------------------------------ circuit breakers

def circuit_breakers(cfg: dict, side: int, entry: float, stop: float, qty: float,
                     equity: float, notional: float, leverage: float) -> dict:
    """The adverse price move (as % of entry) at which each thing stops you, sorted.

    Exchange liquidation differs by margin mode; everything else does not.
      isolated: the position's own margin is exhausted.   m = 1/lev
      cross:    the whole account backs it; liquidates when equity + pnl = maintenance.
                m = equity/notional
      adverse move = (m - mmr) / (1 - mmr) on a long, (m - mmr) / (1 + mmr) on a short:
      the maintenance margin is charged on the notional at the liquidation price, which is
      below entry on a long and above it on a short. At or below 0 the position is already
      below maintenance at entry. A long can't fall more than 100%, so at 100% or more it
      has no liquidation above zero; a short can rise without limit, so its figure stands.
    mmr = maintenance margin rate. Bitfunded's exact figure is not in their public docs;
    the default is a typical major-perp rate and is a config parameter.
    """
    rules = cfg["rules"]
    mode = rules.get("margin_mode", "cross")
    mmr = rules.get("maintenance_margin_rate", 0.005)
    b = budgets(cfg)
    stop_pct = abs(entry - stop) / entry * 100
    daily_pct = b["daily_budget"] / notional * 100 if notional else float("inf")
    floor_pct = b["drawdown_budget"] / notional * 100 if notional else float("inf")
    m = 1 / leverage if mode == "isolated" else (equity / notional if notional > 0 else None)
    liq_pct = (m - mmr) / (1 - side * mmr) * 100 if m is not None else float("inf")
    liq_pct = max(liq_pct, 0.0)                                   # 0: already below maintenance
    none_above_zero = side > 0 and math.isfinite(liq_pct) and liq_pct >= 100 - 1e-9
    liq_name = f"exchange liquidation ({mode})"
    # A long's liquidation with none above zero never stops you, so it sorts last, as troid's desk sorts it (review
    # 2026-09-30: sorted by its raw 100%+ figure it came ahead of a max-loss floor past 100%, one that can bind).
    events = sorted([("your stop", stop_pct), ("daily loss limit", daily_pct),
                     ("max loss floor", floor_pct),
                     (liq_name, float("inf") if none_above_zero else liq_pct)], key=lambda e: e[1])
    first = events[0][0]
    warnings = []
    if first != "your stop":
        warnings.append(f"DANGER: {first} binds at {events[0][1]:.2f}% adverse, INSIDE your "
                        f"{stop_pct:.2f}% stop. The stop cannot save you at this size.")
    if mode == "cross" and liq_pct > floor_pct:
        warnings.append("Cross margin: exchange liquidation is beyond the firm's floor. Nothing "
                        "cuts a runaway position before the firm fails you; your stop is the "
                        "only circuit breaker in front of the floor.")
    if mode == "isolated":
        # What comes next past the stop. The exchange takes the position's own margin alone only if it comes before both of
        # the firm's limits and that margin is less than either has left: a floating loss counts toward each, so a limit that
        # comes first fails the account, and so does a margin that reaches one. Until 2026-12-28 this compared the liquidation
        # with the floor alone, and said nothing at 1x, where a long has none above zero.
        limit, limit_pct = min(("daily loss limit", daily_pct), ("max loss floor", floor_pct), key=lambda e: e[1])
        if not none_above_zero and liq_pct < limit_pct:
            margin = notional / leverage
            warnings.append(f"Isolated margin: the exchange would liquidate this position at {liq_pct:.1f}% adverse for its "
                            f"own ${margin:,.0f} margin, "
                            + ("before the firm's daily limit and floor. A runaway costs the margin, not the account."
                               if margin < min(b["daily_budget"], b["drawdown_budget"]) - 1e-9 else
                               f"and that loss reaches the {limit}. A runaway costs the account, not only the margin."))
        elif first == "your stop" and (side < 0 or limit_pct < 100 - 1e-9):           # a long can't fall 100% or more
            warnings.append(f"Isolated margin: past your stop, the {limit} comes next, at {limit_pct:.2f}% adverse, and "
                            "fails the account. " + (f"At {leverage:g}x the exchange has no liquidation price above zero. " if none_above_zero
                                                     else f"The exchange would liquidate this position later, at {liq_pct:.2f}%. ")
                            + "A runaway costs the account, not only the margin.")
    # Every other event keeps its sort by the computed figure (as troid's desk sorts them); a long's liquidation at 100%
    # or more, sorted last above, is reported as "none above zero" in place of a percentage it can't reach.
    if none_above_zero:
        events = [(n, "none above zero" if n == liq_name else v) for n, v in events]
    return {"margin_mode": mode, "order": events, "first_to_bind": first,
            "runaway_max_loss": (notional / leverage) if mode == "isolated" else min(notional, b["drawdown_budget"]),
            "warnings": warnings}


# ---------------------------------------------------------------------- prices


def decimals(v: float, digits: int = 12) -> int:
    """How many decimals v has, to 12 digits: 0.08149999999999999 has 4, as 0.0815 does."""
    if not math.isfinite(v):
        return 0
    mantissa, exponent = f"{v:.{digits - 1}e}".split("e")
    return max(0, len(mantissa.lstrip("-").rstrip("0")) - 2 - int(exponent))


def priced(x: float, d: int, far: float, *given: float) -> float:
    """x to d decimals where that moves it by no more than far; else to as many as the given prices have, and more while
    it is still moved further. troid's desk, ask troid and the MCP server round a target the same way. Until 2026-12-29
    this script printed every price to cents: a long from 0.0821 with a stop at 0.0815 read "Entry 0.08, Stop 0.08,
    Target 0.08", for a 2R target of 0.0833."""
    if not math.isfinite(x):
        return x

    def to(n: int) -> float:
        p = float(10 ** n)
        return (x * p // 1 + (x * p % 1 >= 0.5)) / p      # a tie up, as JavaScript's Math.round has it
    v = to(d)
    for n in range(max(d, *map(decimals, given)), 23):
        if abs(v - x) <= far * (1 + 1e-6):                 # moved by exactly far is close enough
            break
        v = to(n)
    return v


def price(x: float, dist: float = 0.0, *given: float) -> str:
    """A trade's price as it is printed: as it was typed, cents at least. A stop worked out from an ATR or a percent comes
    with its distance: to cents, or to more where cents would move it by over a hundredth of that."""
    v = priced(x, 2, dist / 100, *given) if dist else x
    return f"{v:,.{max(2, decimals(v))}f}"


# ----------------------------------------------------------------- sizing math


def resolve_stop(args, entry: float) -> float:
    sign = -1 if args.side == "long" else 1
    if args.stop is not None:
        return args.stop
    if args.stop_atr is not None:
        if args.atr is None:
            sys.exit("--stop-atr needs --atr <value> (fetch ATR from TradingView first)")
        return entry + sign * args.stop_atr * args.atr
    if args.stop_pct is not None:
        return entry + sign * (args.stop_pct / 100.0) * entry
    sys.exit("Give a stop: --stop, --stop-atr (with --atr), or --stop-pct")


def resolve_target(args, entry: float, stop: float) -> float | None:
    sign = 1 if args.side == "long" else -1
    if args.target is not None:
        return args.target
    if args.target_r is not None:
        return entry + sign * args.target_r * abs(entry - stop)
    if args.target_pct is not None:
        return entry + sign * (args.target_pct / 100.0) * entry
    return None


# The trade's own numbers, checked in this one place before any figure is worked out from them, by the rule
# kunjancollective/troid#102 gives ask troid (tradeFigures() in web/api/troid.js) and the MCP server (_bad_figures() in
# mcp/server.py). Until 2026-12-29 a leverage of -5 read OK with a margin of -$9,262.69, an entry, stop or risk of NaN OK with no
# size, a stop 150% under a long's entry OK, and a target under that entry OK with a reward-to-risk of 16.67.
TRADE_FIGURES = ("entry", "stop", "stop_pct", "stop_atr", "atr", "target", "target_r", "target_pct", "leverage", "risk_usd", "risk_pct")


def trade_figures(args) -> tuple[argparse.Namespace, list[str]]:
    """Return (the trade with its numbers as numbers, what is wrong with each one that can't be right).

    Each one given is checked, used by the trade or not: a number above zero as float() reads one (".5" and "6e4" too), or
    with commas between thousands ("60,000"). One left out stays out. A blank one is refused, not taken as left out: an empty
    variable in a shell would size the trade at the default leverage or risk.
    """
    trade, bad, got = argparse.Namespace(**vars(args)), [], {}
    for name in TRADE_FIGURES:
        text = getattr(args, name)
        if text is None:
            continue
        try:
            number = float(text.replace(",", "") if PLAIN_NUMBER.fullmatch(text.strip()) else text)
            got[name] = text.strip()[:40]
        except ValueError:
            number, got[name] = math.nan, json.dumps(text, ensure_ascii=False)[:40]
        if 0 < number <= sys.float_info.max:                          # NaN and infinity fail it, as in balances()
            setattr(trade, name, number)
        else:
            bad.append(f"--{name.replace('_', '-')} must be a number above zero (got {got[name]})")
    if bad:
        return trade, bad

    # Each is a number above zero. Together they can still put a price at zero or below, where nothing trades, or the target
    # where the trade loses. A stop on the wrong side of the entry is size_trade's to block, as before, and named before a target
    # that is only as far off as that stop puts it. One worked out to a hair above zero counts as zero, as in size_trade():
    # 10R on a stop 10% away is zero at an entry of 60,000 and, by float arithmetic, a trillionth above it at 1,550.79.
    long, entry = args.side == "long", trade.entry
    stop = resolve_stop(trade, entry)
    target = resolve_target(trade, entry, stop)
    zero = entry * 1e-7
    if trade.stop is None and stop <= zero and trade.stop_atr is not None:
        bad.append(f"--stop-atr x --atr must be under the entry on a long (got {trade.stop_atr * trade.atr:.12g}): "
                   "the stop would be at zero or below")
    elif trade.stop is None and stop <= zero:
        bad.append(f"--stop-pct must be under 100 on a long (got {got['stop_pct']}): the stop would be at zero or below")
    if trade.target is not None and (target <= entry if long else target >= entry):
        bad.append(f"--target must be {'above' if long else 'under'} the entry on a {args.side} (got {got['target']})")
    elif trade.target is None and target is not None and target <= zero and trade.target_r is None:
        bad.append(f"--target-pct must be under 100 on a short (got {got['target_pct']}): the target would be at zero or below")
    elif trade.target is None and target is not None and target <= zero and stop > entry:
        bad.append(f"--target-r x the stop distance must be under the entry on a short (got {trade.target_r * (stop - entry):.12g}): "
                   "the target would be at zero or below")
    return trade, bad


def size_trade(cfg: dict, args) -> dict:
    b = budgets(cfg)
    rules, risk_cfg = cfg["rules"], cfg.get("risk", {})

    entry = args.entry
    stop = resolve_stop(args, entry)
    target = resolve_target(args, entry, stop)

    stop_dist = abs(entry - stop)
    notes: list[str] = []
    blocks: list[str] = []

    # The target: as it was typed, or, worked out from an R or a percent, to within a hundredth of the least of the stop
    # distance, its own distance from the entry and its price, so it stays on its own side of the entry. At or under zero
    # there is no price: none is given, and a note says so.
    goal = target
    if target is not None and target <= entry * 1e-7:
        way = "above" if args.side == "long" else "below"
        what = f"{args.target:.15g}" if args.target is not None else \
            f"{args.target_r:.15g}R {way} the entry" if args.target_r is not None else f"{args.target_pct:.15g}% {way} the entry"
        p = 10 ** min(4, max(2, decimals(args.target_r or 0)))      # up to as many decimals as the R given has (four at most), and never above that R
        most = f" With this stop a short can gain less than {min(args.target_r or math.inf, math.ceil(entry / stop_dist * (1 - 1e-6) * p) / p):.15g}R, before fees." \
            if args.side == "short" and stop_dist > 0 and math.isfinite(entry / stop_dist * p) else ""
        notes.append(f"This target can't be reached: {what} is at or under zero, and no price is.{most}")
        target = None
    elif target is not None and args.target is None:
        target = priced(target, 2, min(stop_dist, abs(target - entry) or stop_dist, target) / 100, entry, stop)

    # Direction sanity — a stop on the wrong side silently inverts the trade.
    shown = price(stop, 0 if args.stop is not None else stop_dist, entry, stop)
    if args.side == "long" and stop >= entry:
        blocks.append(f"Stop {shown} is at or above entry {price(entry)} on a long.")
    if args.side == "short" and stop <= entry:
        blocks.append(f"Stop {shown} is at or below entry {price(entry)} on a short.")
    if stop_dist <= 0:
        blocks.append("Stop distance is zero.")

    # How much may this trade risk?
    balance_risk = (risk_cfg.get("default_risk_pct_of_balance", 0.5) / 100.0) \
        * cfg["account"]["current_balance"]
    budget_cap = (risk_cfg.get("max_risk_pct_of_daily_budget", 35) / 100.0) \
        * max(b["effective_budget"], 0)

    if args.risk_usd is not None:
        intended = args.risk_usd
        risk_source = "user-specified"
    elif args.risk_pct is not None:
        intended = (args.risk_pct / 100.0) * cfg["account"]["current_balance"]
        risk_source = "user-specified %"
    else:
        intended = balance_risk
        risk_source = "config default"

    risk_amount = min(intended, budget_cap)
    reduced = risk_amount < intended - 1e-9

    if b["effective_budget"] <= 0:
        blocks.append(
            f"No budget left — {b['binding']} is already breached or at the line."
        )
    elif risk_amount <= 0:
        blocks.append("Budget cap leaves nothing to risk on this trade.")

    result = {
        "symbol": args.symbol,
        "side": args.side,
        "entry": entry,
        "stop": stop,
        "target": target,
        "target_unreachable": goal is not None and target is None,
        "stop_distance": stop_dist,
        "stop_distance_pct": (stop_dist / entry * 100) if entry else 0,
        "intended_risk": intended,
        "risk_source": risk_source,
        "budget_cap": budget_cap,
        "risk_amount": risk_amount,
        "reduced_by_budget": reduced,
        **{f"budget_{k}": v for k, v in b.items()},
    }

    if blocks:
        result.update({"verdict": "BLOCK", "reasons": blocks, "notes": notes})
        return result

    # Size from risk and stop distance, net of round-trip fees.
    # Fees scale with NOTIONAL, and notional scales inversely with stop distance,
    # so tight stops are disproportionately expensive. Solve for quantity where
    # stop loss + both fee legs together consume the risk budget. The exit fee is
    # charged on the exit notional, which at the stop is quantity x stop, so the
    # fee per unit is fee x (entry + stop): a short's stop sits above entry and pays
    # a little more than entry x fee x 2, a long's a little less.
    fee_rate = rules.get("fee_pct_per_side", 0.0) / 100.0
    fee_per_unit = fee_rate * (entry + stop)
    qty = risk_amount / (stop_dist + fee_per_unit)
    notional = qty * entry
    fees = qty * fee_per_unit
    loss_at_stop = qty * stop_dist

    fee_share = (fees / risk_amount * 100) if risk_amount else 0
    warn_at = risk_cfg.get("warn_fee_share_of_risk_pct", 15)
    if fee_share > warn_at:
        notes.append(
            f"Fees are {fee_share:.0f}% of your risk (${fees:,.2f} on "
            f"${notional:,.0f} notional). The stop is tight enough that costs "
            f"dominate — widen it or accept the drag."
        )

    max_lev = rules.get("max_leverage", 5)
    leverage = args.leverage if args.leverage is not None else max_lev
    if leverage > max_lev:
        blocks.append(f"Leverage {leverage}x exceeds the {max_lev}x cap.")
    margin = notional / leverage if leverage else float("inf")

    free = b["equity"]
    if margin > free:
        blocks.append(
            f"Margin ${margin:,.2f} exceeds equity ${free:,.2f} — "
            f"needs {notional / free:,.1f}x to hold this size."
        )

    rr = None
    if goal is not None:
        rr = abs(goal - entry) / stop_dist if stop_dist and target is not None else None
        min_rr = risk_cfg.get("min_rr")
        if min_rr and rr is not None and rr < min_rr:
            notes.append(f"R:R {rr:.2f} is below the {min_rr} minimum in config.")
    elif rules.get("require_tp_and_sl", True):
        blocks.append("No take profit set, and the firm requires one on every order.")

    consumes = (risk_amount / b["effective_budget"] * 100) \
        if b["effective_budget"] > 0 else 100.0

    if reduced:
        notes.append(
            f"Cut from ${intended:,.2f} to ${risk_amount:,.2f} — "
            f"the {b['binding']} budget caps it."
        )
    # Losses that leave equity above the floor. Firms word a breach as reaching the
    # limit, so a loss that lands exactly on it is not one more loss left: an exact
    # multiple counts one fewer. The epsilon reads a quotient of 4.000000000000001 as 4.
    losers_left = math.ceil(b["effective_budget"] / risk_amount - 1e-9) - 1 if risk_amount > 0 else 0
    # the count includes this trade (the owner, 2026-10-08: "N more losses" counted one too many), as size_trade and the
    # MCP server word it
    if losers_left > 0:
        reach = losers_left + 1
        suffix = "th" if 11 <= reach % 100 <= 13 else {1: "st", 2: "nd", 3: "rd"}.get(reach % 10, "th")
        notes.append(f"{losers_left} {'loss' if losers_left == 1 else 'losses'} at this size fit, this one included; "
                     f"the {reach}{suffix} reaches the {b['binding']}.")
    else:
        notes.append(f"A loss at this size reaches the {b['binding']}.")

    cb = circuit_breakers(cfg, 1 if args.side == "long" else -1, entry, stop, qty,
                          b["equity"], notional, leverage)
    notes.extend(cb["warnings"])
    verdict = "BLOCK" if blocks else ("REDUCE" if reduced else "OK")
    result.update({
        "circuit_breakers": cb,
        "quantity": qty,
        "notional": notional,
        "fees": fees,
        "fee_share_of_risk": fee_share,
        "loss_at_stop": loss_at_stop,
        "leverage": leverage,
        "margin": margin,
        "rr": rr,
        "consumes_pct_of_budget": consumes,
        "losses_remaining": losers_left,
        "verdict": verdict,
        "reasons": blocks,
        "notes": notes,
    })
    return result


# -------------------------------------------------------------------- printing


def money(x) -> str:
    return f"${x:,.2f}" if isinstance(x, (int, float)) else str(x)


def print_budget(b: dict, name: str = "") -> None:
    if name:
        print(f"Profile           {name}")
    print(f"Equity            {money(b['equity'])}")
    print(f"Daily floor       {money(b['daily_floor'])}   "
          f"(basis {money(b['daily_basis'])})")
    print(f"Daily budget      {money(b['daily_budget'])}")
    print(f"Drawdown floor    {money(b['drawdown_floor'])}   "
          f"({b['drawdown_type']})")
    print(f"Drawdown budget   {money(b['drawdown_budget'])}")
    print()
    print(f"BINDING: {b['binding']} — {money(b['effective_budget'])} of room")


def print_size(r: dict, typed: bool = True) -> None:
    """typed: the stop was given as a price, not worked out from an ATR or a percent."""
    print(f"{r['verdict']} — binding constraint is {r['budget_binding']}")
    print()
    if r["verdict"] != "BLOCK":
        print(f"Size        {r['quantity']:.6g} {r['symbol']}  "
              f"({money(r['notional'])} notional, "
              f"{money(r['margin'])} margin at {r['leverage']:g}x)")
        entry, stop, target = r["entry"], r["stop"], r.get("target")
        print(f"Entry       {price(entry)}")
        print(f"Stop        {price(stop, 0 if typed else r['stop_distance'], entry, stop)}  "
              f"({r['stop_distance_pct']:.2f}% away)")
        if target is not None:
            rr = f"{r['rr']:.2f}R" if r.get("rr") else "—"
            print(f"Target      {target:,.{max(2, decimals(target, 15))}f}  ({rr})")
        elif r["target_unreachable"]:
            print("Target      none above zero")
        print(f"Risk        {money(r['risk_amount'])}  "
              f"({money(r['loss_at_stop'])} at stop + "
              f"{money(r['fees'])} fees, {r['fee_share_of_risk']:.0f}% fees)")
        print(f"Budget      {money(r['budget_effective_budget'])} remaining "
              f"(floor {money(r['budget_drawdown_floor'])})")
        print(f"Consumes    {r['consumes_pct_of_budget']:.0f}% of what's left")
        cb = r["circuit_breakers"]
        print(f"Breakers    [{cb['margin_mode']}]  " + "  →  ".join(
            f"{n} {v}" if isinstance(v, str) else f"{n} {v:.2f}%" if v != float("inf") else f"{n} —"
            for n, v in cb["order"]))
        print()
    for reason in r.get("reasons", []):
        print(f"  BLOCK: {reason}")
    if r["verdict"] != "BLOCK":
        for note in r.get("notes", []):
            print(f"  note: {note}")


# ------------------------------------------------------------------------ main


def load_config(path: str, profile: str | None = None) -> dict:
    """Load config, overlay the active challenge profile onto rules, and check the account's balances.

    Profiles let one config serve 1-Step, both 2-Step stages and the funded
    Trader stage. The entry strategy is rule-agnostic; only sizing changes.
    """
    p = Path(path)
    if not p.is_file():
        sys.exit(f"No config at {path}. Copy config.example.json to config.json.")
    try:
        cfg = json.loads(p.read_text())
    except ValueError as e:                   # it names the line and column: a balance typed 102,000 without quotes, say
        sys.exit(f"{path} isn't valid JSON: {e}")
    name = profile or cfg.get("active_profile")
    profiles = cfg.get("profiles", {})
    if name:
        if name not in profiles:
            sys.exit(f"Unknown profile {name!r}. Available: {', '.join(profiles)}")
        cfg["rules"].update({k: v for k, v in profiles[name].items()
                             if not k.startswith("_")})
        cfg["_active"] = profiles[name].get("_name", name)
    cfg["account"], bad = balances(cfg.get("account") or {})
    if bad:
        sys.exit(f"{path}: {'; '.join(bad)}")
    return cfg


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="risk.py")
    ap.add_argument("--config", default="config.json")
    ap.add_argument("--profile", help="1step | 2step_s1 | 2step_s2 | flex_s1 | flex_s2 | express | instant | trader_1step | trader_express | trader_2step | trader_flex")
    ap.add_argument("--json", action="store_true", help="machine-readable output")
    # also accepted after the subcommand; SUPPRESS keeps the subparser from
    # overwriting a flag given before it
    jsonflag = dict(action="store_true", default=argparse.SUPPRESS,
                    help="machine-readable output")
    sub = ap.add_subparsers(dest="cmd", required=True)

    b = sub.add_parser("budget"); b.add_argument("--json", **jsonflag)

    s = sub.add_parser("size"); s.add_argument("--json", **jsonflag)
    # A computed "-1.2e-05", or "-5,000", is the flag's value, as Python 3.14 reads it: until then argparse takes it for another
    # flag and says none was given.
    s._negative_number_matcher = re.compile(r"-(\.?\d|inf|nan)", re.IGNORECASE)
    s.add_argument("--symbol", required=True)
    s.add_argument("--side", required=True, choices=["long", "short"])
    s.add_argument("--entry", required=True)
    s.add_argument("--stop")
    s.add_argument("--stop-pct", dest="stop_pct")
    s.add_argument("--stop-atr", dest="stop_atr")
    s.add_argument("--atr", help="ATR value from TradingView")
    s.add_argument("--target")
    s.add_argument("--target-r", dest="target_r")
    s.add_argument("--target-pct", dest="target_pct")
    s.add_argument("--leverage")
    s.add_argument("--risk-usd", dest="risk_usd")
    s.add_argument("--risk-pct", dest="risk_pct")

    args = ap.parse_args(argv)
    args.json = getattr(args, "json", False)
    cfg = load_config(args.config, args.profile)

    if args.cmd == "budget":
        b = budgets(cfg)
        if args.json:
            print(json.dumps(b, indent=2))
        else:
            print_budget(b, cfg.get("_active", ""))
        return 0

    args, bad = trade_figures(args)
    if bad:
        sys.exit("; ".join(bad))
    r = size_trade(cfg, args)
    if args.json:
        print(json.dumps(r, indent=2, default=str))
    else:
        print_size(r, args.stop is not None)
    return 1 if r["verdict"] == "BLOCK" else 0


if __name__ == "__main__":
    raise SystemExit(main())
