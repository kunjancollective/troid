#!/usr/bin/env python3
"""troid MCP server — prop-firm risk and compliance as tools.

Connect alongside a market-data server (TradingView) and your AI can size a setup
against the real rule set and check it for disqualification risk, in conversation.

  pip install "mcp[cli]"
  python server.py                    # stdio

Design constraints, deliberate:
  - No tool places, modifies or closes an order. Ever.
  - No tool generates an entry signal. troid evaluates ideas, it doesn't produce them.
    Bitfunded ToU 9.1 prohibits purchased signals, bots and copied trading,
    so a signal tool would put users in breach of the agreement they signed.
  - No credential handling. Account state is passed in as numbers by the caller.
  - Arithmetic is shared with scripts/risk.py. Do not fork it; import it.
"""
from __future__ import annotations
import sys, math, json
from pathlib import Path

try:
    from mcp.server.fastmcp import FastMCP
except ImportError:
    sys.exit("pip install 'mcp[cli]'")

mcp = FastMCP("troid")

# Rule sets. Percentages, so they hold for every account size the firm offers.
PROFILES = {
    "1step":    {"name": "Bitfunded 1-Step",       "daily": 4.0, "maxloss": 6.0,
                 "target": 10.0, "min_days": 0},
    "2step_s1": {"name": "Bitfunded 2-Step Stage 1","daily": 5.0, "maxloss": 10.0,
                 "target": 8.0,  "min_days": 0},
    "2step_s2": {"name": "Bitfunded 2-Step Stage 2","daily": 5.0, "maxloss": 8.0,
                 "target": 5.0,  "min_days": 0},
    # Trader Stage (funded) limits by path: help centre, Challenge & Trader Stage (read 2026-09-23 via the
    # owner's research session). 80% split and 1:5 leverage on each; what disqualifies: explain_rule, funded_stage.
    "trader_1step":   {"name": "Bitfunded Trader Stage after the 1-Step", "daily": 4.0, "maxloss": 6.0,
                       "target": 0.0, "min_days": 0},
    "trader_express": {"name": "Bitfunded Trader Stage after the Express", "daily": 3.0, "maxloss": 3.0,
                       "target": 0.0, "min_days": 0},
    "trader_2step":   {"name": "Bitfunded Trader Stage after the 2-Step", "daily": 5.0, "maxloss": 8.0,
                       "target": 0.0, "min_days": 0},
    "instant":  {"name": "Bitfunded Instant Funding", "daily": 3.0, "maxloss": 6.0,
                 "target": 0.0,  "min_days": 0,
                 "_note": "Confirmed from Bitfunded blog 2026-08-28: 3% daily, 6% static, no target, "
                          "60% split. RTP: 55% concentration ladder start, 3 closed trades min."},
    "express":  {"name": "Bitfunded 1-Step Express", "daily": 3.0, "maxloss": 3.0,
                 "target": 9.0,  "min_days": 0,
                 "_note": "Daily and max are the SAME size. Crossover is the starting balance: "
                          "both ceilings bind from the first dollar lost. Target 9% per the help "
                          "centre (Challenge & Trader Stage) and the FAQ; the 28 Aug 2026 blog "
                          "says 3%; the Terms name the Express and set no target."},
}
# Bitfunded's rules in a sentence, word for word firms.json's (this server runs without the repo's data files;
# web/test_fee_parity.js holds the two together). Terms of 8 December 2026, FAQ and help centre, read 2026-12-28.
FIRM_RULES = {
    "concentration_limit":
        "All open positions count together: their combined exposure must stay below 65% of the account's "
        "available margin on a 2-Step or 1-Step, and below 55% on Instant Funding. From there the firm lists "
        "payout penalties, in steps from 50% to 70%. The majority of the margin in a single trade, fees "
        "included, is one of its examples of excessive concentration.",
    "payout_review":
        "Bitfunded reviews the trading before it grants a Trader Stage account, which it can refuse over a "
        "breach, and before it pays a payout (Terms 10.1, 10.2). A restricted practice found at a payout review "
        "brings a 50% penalty on the profit the trader could withdraw, and the margin penalties can apply as "
        "well. Repeated violations can bring further limits on the account or its payouts. A payout already made "
        "because of a restricted practice must be repaid within 14 days of a written demand (Terms 10.3). A "
        "review decision can be appealed once, in writing, within 7 days of being told of it (Terms 10.5).",
    "trader_stage_rule":
        "Breaching the daily or the maximum loss limit, floating losses included, disqualifies the account "
        "automatically, and a new challenge is required. For any other breach of its Terms or Rules, Bitfunded "
        "may disqualify the account or act in proportion: a warning, a payout penalty, trades left out, or a "
        "payout reduced or withheld. A serious or repeated breach can close every account and bring a permanent "
        "ban; a second profile, a shared account or false details count as one (Terms 10.2). A disqualified "
        "account can't be reinstated, and a payout or fee refund not yet paid is forfeited.",
    "payouts_note":
        "2-Step, 1-Step and Express: up to 2 per 30 days on one challenge and 5 across challenges; one a month "
        "after 10 in total. Instant: one a month from the start (FAQ); the first at any time with no minimum "
        "profit, 5% profit required from the second payout onward. Every other payout waits for the "
        "Profit-Sharing Day: by default 30 days after the first trade, then 30 days after each withdrawal; the "
        "trader can set it from 2 to 60. All open trades are closed that day, and it moves 7 days later if the "
        "account is at a loss. Each payout also needs closed trades in its period, 2, or 3 on Instant, each open "
        "at least 10 minutes (Restricted Trading Practices s.4).",
    "kyc":
        "Bitfunded may ask at any time for proof of identity, address, age, source of funds and any wallet or "
        "payment method. It doesn't have to pay a payout or a fee refund until that is completed to its "
        "satisfaction, and may refuse if it isn't completed within 30 days of the request. The help centre "
        "requires it once cumulative profit reaches $10,000, before any further withdrawal.",
    "earlier_challenges":
        "For a challenge bought before the Terms of 8 December 2026: a change to a product's price or parameters "
        "doesn't affect one already bought (Terms 11.3), except where legal, regulatory, security or integrity "
        "reasons require it (Terms 6.3), and targets, loss limits, leverage, instruments and profit split follow "
        "the Rules at the time of purchase (Terms 6.2). On the fee refund, these Terms prevail over any earlier "
        "refund policy (Terms 12.3). Using the service after an amendment takes effect counts as accepting it "
        "(Terms 25.2). Whether the rest, such as the restricted practices, payout limits and identity checks, "
        "follows the purchase or the current Rules isn't spelled out, so troid can't tell which applies: ask "
        "Bitfunded in writing.",
}
# The documents behind them, as firms.json's provenance names them, all read on RULES_READ, and the rules each topic states.
RULES_READ = "2026-12-28"
RULE_SOURCES = {
    "concentration_limit": "Bitfunded help centre — Restricted Trading Practices s.2, s.3",
    "payout_review": "Bitfunded help centre — Restricted Trading Practices s.8; Terms of Use 10.1, 10.2, 10.3, 10.5",
    "trader_stage_rule": "Bitfunded help centre — Challenge & Trader Stage; Terms of Use 7.3, 10.2",
    "payouts_note": "Bitfunded FAQ; help centre — How to withdraw?, Restricted Trading Practices s.4",
    "kyc": "Bitfunded help centre — How to withdraw?; Terms of Use 5.4",
    "earlier_challenges": "Bitfunded Terms of Use 6.2, 6.3, 11.3, 12.3, 25.2",
}
TOPIC_RULES = {"funded_stage": ("trader_stage_rule", "payout_review"), "concentration": ("concentration_limit",),
               "payouts": ("payouts_note", "payout_review"), "kyc": ("kyc",), "earlier_challenges": ("earlier_challenges",)}
FEE_PER_SIDE = 0.0004        # 0.04% on notional, each side
MAX_LEVERAGE = 5.0
MAX_OPEN_TRADES = 5          # Restricted Trading Practices s.3
MAJORS = {"BTC","ETH","BNB","XRP","SOL","TRX","HYPE","ZEC","DOGE","ADA"}
HOLD_DAYS = {"major": 10, "minor": 7, "tradfi": 5}      # RTP s.1, tiered by asset class
# RTP s.2: margin% threshold -> payout penalty %, the margin of every open position together (RTP s.3)
PENALTY_LADDER = [(65,50),(75,60),(90,65),(96,70)]
PENALTY_LADDER_IF = [(55,50),(65,55),(75,60),(90,65),(96,70)]   # Instant Funding
MIN_CLOSED_TRADES = {"default": 2, "instant": 3}         # RTP s.4, per stage, each open >= 10 min
MMR = 0.005                  # maintenance margin rate; Bitfunded's exact figure unconfirmed
BUDGET_CAP_PCT = 35.0        # troid default: cap a trade at this share of remaining budget


def _ladder(profile):
    """The margin steps troid checks a profile against, and whether troid has recorded them as that profile's own.
    The firm's page heads one ladder "2-Step & 1-Step" and one "Instant Funding". troid hasn't recorded which one applies
    to the Express, or to an account funded after a challenge (its owner's to settle, asked 2026-12-28), so there it goes
    on checking one trade's margin against the 2-Step & 1-Step's, and says so."""
    return (PENALTY_LADDER_IF if profile == "instant" else PENALTY_LADDER), not (profile == "express" or profile.startswith("trader_"))


def _budgets(quota, equity, day_start, prof):
    p = PROFILES[prof]
    daily_limit = quota * p["daily"] / 100            # FIXED from initial (Bitfunded FAQ)
    daily_floor = day_start - daily_limit
    dd_floor = quota * (1 - p["maxloss"] / 100)
    daily_budget = equity - daily_floor
    dd_budget = equity - dd_floor
    if daily_budget <= dd_budget:
        binding, eff = "daily loss limit", daily_budget
    else:
        binding, eff = "max drawdown", dd_budget
    # equity at which the two ceilings swap, on a fresh day
    crossover = dd_floor + daily_limit
    return dict(profile=p["name"], daily_floor=daily_floor, daily_budget=daily_budget,
                dd_floor=dd_floor, dd_budget=dd_budget, binding=binding,
                effective_budget=eff, crossover_equity=crossover)


@mcp.tool()
def check_budget(quota: float, equity: float, day_start_balance: float,
                 profile: str = "1step") -> dict:
    """How much room is left, and which of the two loss ceilings actually binds.

    A funded account has two ceilings that bind at different times. Traders blow
    challenges by sizing against the one that isn't currently binding. Below the
    crossover equity the static max loss governs and the advertised daily limit is
    irrelevant.

    profile: 1step | 2step_s1 | 2step_s2 | express | instant | trader_1step | trader_express | trader_2step
    """
    if profile not in PROFILES:
        return {"error": f"unknown profile. options: {', '.join(PROFILES)}"}
    b = _budgets(quota, equity, day_start_balance, profile)
    b["note"] = (f"Size against {b['binding']}: ${b['effective_budget']:,.2f}. "
                 f"Ceilings swap at ${b['crossover_equity']:,.2f} equity.")
    return b


def _breakers(mode, side, entry, stop, equity, notional, leverage, daily_budget, dd_budget):   # a helper, not a tool
    stop_pct = abs(entry - stop) / entry * 100
    daily_pct = daily_budget / notional * 100
    floor_pct = dd_budget / notional * 100
    # adverse move = (m - MMR) / (1 - MMR) long, (m - MMR) / (1 + MMR) short: the maintenance margin is charged on the
    # notional at the liquidation price. m = 1/leverage isolated, equity/notional cross. <= 0: already below maintenance.
    m = 1 / leverage if mode == "isolated" else (equity / notional if notional > 0 else None)
    liq = (m - MMR) / (1 - side * MMR) * 100 if m is not None else 1e9
    # A long can't fall more than 100%: at 100% or more it has no liquidation above zero, and says so in place of the
    # figure (cross with equity above the notional, isolated at 1x). A short can rise without limit; its figure stands.
    none_above_zero = side > 0 and m is not None and liq >= 100 - 1e-9
    liq_name = f"exchange liquidation ({mode})"
    # With none above zero the liquidation never stops you, so it sorts last, as troid's desk sorts it (review
    # 2026-09-30: sorted by its raw 100%+ figure it came ahead of a max-loss floor past 100%, one that can bind). The
    # output below names it before its infinite figure would be read.
    order = sorted([("your stop", stop_pct), ("daily loss limit", daily_pct),
                    ("max loss floor", floor_pct), (liq_name, float("inf") if none_above_zero else max(liq, 0))],
                   key=lambda e: e[1])
    warn = []
    if order[0][0] != "your stop":
        warn.append(f"DANGER: {order[0][0]} binds at {order[0][1]:.2f}% adverse, inside your "
                    f"{stop_pct:.2f}% stop. The stop cannot save you at this size.")
    if mode == "cross" and liq > floor_pct:
        warn.append("Cross margin: nothing cuts a runaway position before the firm's floor. "
                    "Your stop is the only circuit breaker in front of it.")
    if mode == "isolated":
        # What comes next past the stop. The exchange takes the position's own margin alone only if it comes before both of
        # the firm's limits and that margin is less than either has left: a floating loss counts toward each, so a limit that
        # comes first fails the account, and so does a margin that reaches one. Until 2026-12-28 this compared the liquidation
        # with the floor alone, and said nothing at 1x, where a long has none above zero.
        limit, limit_pct = min(("daily loss limit", daily_pct), ("max loss floor", floor_pct), key=lambda e: e[1])
        margin = notional / leverage
        if not none_above_zero and liq < limit_pct:
            warn.append(f"Isolated margin: the exchange liquidates this position at {liq:.1f}% adverse for its own margin, "
                        + ("before the firm's daily limit and floor." if margin < min(daily_budget, dd_budget) - 1e-9
                           else f"${margin:,.2f}, and that loss reaches the {limit}: the account fails too."))
        elif order[0][0] == "your stop" and (side < 0 or limit_pct < 100 - 1e-9):     # a long can't fall 100% or more
            warn.append(f"Isolated margin: past your stop, the {limit} comes next, at {limit_pct:.2f}% adverse, and fails "
                        "the account. " + (f"At {leverage:g}x the exchange has no liquidation price above zero." if none_above_zero
                                           else f"The exchange would liquidate this position later, at {liq:.2f}%."))
    return {"margin_mode": mode, "first_to_bind": order[0][0],
            "order": [{"event": e, "adverse_move_pct": "none above zero" if e == liq_name and none_above_zero
                       else round(v, 2) if v < 1e8 else None} for e, v in order],
            "runaway_max_loss": round(notional / leverage if mode == "isolated" else min(notional, dd_budget), 2),
            "warnings": warn}


@mcp.tool()
def size_trade(quota: float, equity: float, day_start_balance: float,
               side: str, entry: float, stop: float,
               target: float = 0.0, target_r: float = 0.0,
               risk_pct_of_balance: float = 0.5, leverage: float = 5.0,
               profile: str = "1step", margin_mode: str = "cross") -> dict:
    """Size a trade the user is considering, net of fees, against the binding ceiling.

    This evaluates an idea the user brings. It does not generate one. Returns a
    verdict (OK / REDUCE / BLOCK), position size, margin, the fee share of risk, and
    how many further losses the account survives at this size.

    side: "long" or "short". Give target OR target_r, not both.
    margin_mode: "cross" (Bitfunded default) or "isolated". Changes only the order of
    circuit breakers, never the risk arithmetic.
    """
    if profile not in PROFILES:
        return {"error": f"unknown profile. options: {', '.join(PROFILES)}"}
    s = 1 if side.lower().startswith("l") else -1
    b = _budgets(quota, equity, day_start_balance, profile)
    d = abs(entry - stop)
    blocks, notes = [], []

    if s > 0 and stop >= entry:
        blocks.append("Stop is at or above entry on a long.")
    if s < 0 and stop <= entry:
        blocks.append("Stop is at or below entry on a short.")
    if d <= 0:
        blocks.append("Stop distance is zero.")
    if b["effective_budget"] <= 0:
        blocks.append(f"No budget left — {b['binding']} already breached.")
    if leverage > MAX_LEVERAGE:
        blocks.append(f"Leverage {leverage}x exceeds the {MAX_LEVERAGE}x firm cap.")
    if blocks:
        return {"verdict": "BLOCK", "reasons": blocks, **b}

    intended = risk_pct_of_balance / 100 * equity
    cap = BUDGET_CAP_PCT / 100 * max(b["effective_budget"], 0)
    risk = min(intended, cap)
    reduced = risk < intended - 1e-9

    # The exit fee is charged on the exit notional, quantity x stop at the stop, so the fee per unit is
    # fee x (entry + stop), and the loss at the stop with both fees is the risk to the cent, long or short.
    fee_unit = FEE_PER_SIDE * (entry + stop)
    qty = risk / (d + fee_unit)
    notional = qty * entry
    margin = notional / leverage
    fees = qty * fee_unit
    fee_share = fees / risk * 100 if risk else 0.0
    tgt = target if target else (entry + s * target_r * d if target_r else 0.0)
    rr = abs(tgt - entry) / d if tgt else None
    consumes = risk / b["effective_budget"] * 100
    # Losses that leave equity above the floor: a breach is reaching the limit, so a loss that lands exactly on it
    # isn't one more left ($4,000 at $500 leaves 7, not 8). The epsilon reads 4.000000000000001 as 4.
    losses_left = math.ceil(b["effective_budget"] / risk - 1e-9) - 1 if risk > 0 else 0

    margin_pct = margin / equity * 100
    ladder, listed = _ladder(profile)
    if margin_pct >= ladder[0][0]:
        blocks.append(f"Margin is {margin_pct:.0f}% of capital, and Bitfunded's payout penalties start at {ladder[0][0]}%"
                      + (" on this product, all open positions together (Restricted Trading Practices s.2, s.3)." if listed else
                         " on the 2-Step and 1-Step (Restricted Trading Practices s.2). troid hasn't recorded which of the "
                         "firm's ladders applies to this profile, and blocks at that one."))
    if fee_share > 15:
        notes.append(f"Fees are {fee_share:.0f}% of risk (${fees:,.2f} on ${notional:,.0f} "
                     f"notional). Notional scales inversely with stop distance, so tight "
                     f"stops are punished hardest.")
    if reduced:
        notes.append(f"Cut from ${intended:,.2f} to ${risk:,.2f} — the {b['binding']} "
                     f"budget caps it at {BUDGET_CAP_PCT:.0f}% of what remains.")
    # "N more losses" after this trade counted one too many (the owner, 2026-10-08): the count includes this trade
    if losses_left > 0:
        reach = losses_left + 1
        suffix = "th" if 11 <= reach % 100 <= 13 else {1: "st", 2: "nd", 3: "rd"}.get(reach % 10, "th")
        notes.append(f"{losses_left} {'loss' if losses_left == 1 else 'losses'} at this size fit, this one included; "
                     f"the {reach}{suffix} reaches the {b['binding']}.")
    else:
        notes.append(f"A loss at this size reaches the {b['binding']}.")
    notes.append(f"Leverage does not change this loss. At the stop you lose ${risk:,.2f} "
                 f"whether you use 2x or 25x; leverage sets margin and liquidation distance.")

    cb = _breakers(margin_mode, s, entry, stop, equity, notional, leverage,
                   b["daily_budget"], b["dd_budget"])
    notes.extend(cb["warnings"])
    verdict = "BLOCK" if blocks else ("REDUCE" if reduced else "OK")
    return {"verdict": verdict, "reasons": blocks, "notes": notes, "circuit_breakers": cb,
            "quantity": round(qty, 8), "notional": round(notional, 2),
            "margin": round(margin, 2), "margin_pct_of_equity": round(margin_pct, 2),
            "risk": round(risk, 2), "fees": round(fees, 2),
            "fee_share_of_risk_pct": round(fee_share, 2),
            "stop_distance_pct": round(d / entry * 100, 3),
            "target": round(tgt, 2) if tgt else None,
            "rr": round(rr, 2) if rr else None,
            "consumes_pct_of_budget": round(consumes, 1),
            "losses_remaining": losses_left, **b}


@mcp.tool()
def asset_class(symbol: str) -> str:
    """major | minor | tradfi, per Bitfunded's hold-duration tiers."""
    base = symbol.upper().split(":")[-1].replace("USDT","").replace("USD","")
    if base in MAJORS: return "major"
    if base in {"XAU","XAG","GOLD","SILVER","TSLA","NVDA","AAPL","NDX","DJI","SPX"} or len(base) <= 4 and not base.isalpha(): return "tradfi"
    return "minor"


@mcp.tool()
def check_compliance(hold_days: float = 0.0, open_trades: int = 1,
                     margin_pct_of_capital: float = 0.0, trading_days_so_far: int = 0,
                     uses_third_party_strategy: bool = False,
                     accounts_at_this_level: int = 1, profile: str = "1step",
                     symbol: str = "BTCUSDT", closed_trades_this_stage: int = 0,
                     total_margin_pct_of_capital: float = 0.0) -> dict:
    """Check a trade plan against the firm's restricted practices: holding time, open positions, margin,
    closed trades before a payout, third-party strategies, funded accounts per size.

    These are the rules people breach without knowing, because they live in the Terms and the help
    centre rather than on the challenge page. Returns findings with severity and section refs.

    open_trades: open positions at once, this trade included.
    margin_pct_of_capital: this trade's margin, as a percent of the account.
    total_margin_pct_of_capital: the margin of every open position together, this trade included. The firm
    counts them all together, so give it whenever more than one is open: on a 2-Step, 1-Step or Instant, a plan
    with several open and only one trade's margin isn't clear.
    """
    if profile not in PROFILES:      # it fell back to the 1-Step: an Instant plan at 60% read clear under "Instant"
        return {"error": f"unknown profile. options: {', '.join(PROFILES)}"}
    p = PROFILES[profile]
    findings = []
    cls = asset_class(symbol); cap_days = HOLD_DAYS[cls]
    if hold_days > cap_days:
        findings.append({"severity": "breach", "rule": "RTP s.1",
            "detail": f"Position held {hold_days:.1f} days exceeds the {cap_days}-day maximum "
                      f"for {cls} assets ({symbol}). Majors 10d, other crypto 7d, TradFi 5d."})
    if open_trades > MAX_OPEN_TRADES:
        findings.append({"severity": "breach", "rule": "RTP s.3",
            "detail": f"{open_trades} simultaneous trades exceeds the {MAX_OPEN_TRADES} cap."})
    # Bitfunded counts the margin of every open position together (RTP s.3, read 2026-12-28): 20% each with four open is
    # 80%. A "total" no larger than this trade's own margin leaves nothing for the others: it isn't one.
    (ladder, listed), one, total = _ladder(profile), margin_pct_of_capital, total_margin_pct_of_capital
    start, several, together, counts = ladder[0][0], open_trades > 1, open_trades * one, []
    short = several and one > 0 and 0 < total <= one
    whole, used = not several or (total > 0 and not short), max(one, total) if listed else one
    step = lambda m: next((pct for thr, pct in reversed(ladder) if m >= thr), None)
    def show(v):        # two decimals, or more where two would put the figure on the other side of a step (64.9998% isn't 65%)
        d = 2
        while d < 8 and step(round(v, d)) != step(v):
            d += 1
        return f"{round(v, d):.{d}f}".rstrip("0").rstrip(".") + "%"
    says = lambda m: "more than the account has" if m > 100 else f'in a range the firm gives as "{step(m)}% payout penalty"'
    if step(used) and not listed:
        findings.append({"severity": "penalty", "rule": "RTP s.2",
            "detail": f"Margin at {show(used)} of the account is {says(used)} on the 2-Step and 1-Step, whose ladder starts at "
                      f"{start}%. troid hasn't recorded which of the firm's ladders applies to this profile."})
    elif step(used):
        what = " in this trade alone, before the other open positions," if not whole else \
            ", all open positions together," if several or total else ""
        findings.append({"severity": "penalty", "rule": "RTP s.2",
            "detail": f"Margin at {show(used)} of the account{what} is {says(used)}. This product's ladder starts at {start}%."})
    elif listed and not whole and one > 0:
        findings.append({"severity": "warning", "rule": "RTP s.3",
            "detail": (f"The total given, {show(total)}, is no more than this one trade's margin, so it leaves nothing for the "
                       f"others. " if short else "") +
                      f"Bitfunded counts the margin of every open position together: {open_trades} are open, and only {show(one)} "
                      f"is given. If that is one trade and the other{'s use' if open_trades > 2 else ' uses'} the same, together "
                      f"they use {show(together)}, " + (f"{says(together)}; this product's ladder starts at {start}%" if step(together)
                      else f"under the {start}% where this product's ladder starts") +
                      ". The plan isn't clear until the margin of all of them together is known: give total_margin_pct_of_capital" +
                      (f". If {show(total)} is already all of them together, give it there alone, without margin_pct_of_capital."
                       if short else ".")})
    elif listed and several and not used:
        counts.append({"severity": "info", "rule": "RTP s.3",
            "detail": f"No margin given, so concentration isn't checked. Bitfunded counts the margin of every open position "
                      f"together, and this product's ladder starts at {start}%."})
    elif not listed and (one > 0 or total > 0):
        counts.append({"severity": "info", "rule": "RTP s.2",
            "detail": f"troid hasn't recorded which of the firm's concentration ladders applies to this profile. One trade's margin is "
                      f"checked against the 2-Step and 1-Step's, which starts at {start}%; several open positions together aren't."})
    if listed and one > 50 and not step(used):      # under the ladder, and still the firm's first example of it
        counts.append({"severity": "info", "rule": "RTP s.2",
            "detail": f"More than half of the account's margin is in this one trade: under the {start}% where this product's ladder "
                      f"starts, but the firm's first example of excessive concentration is \"the majority of account margin\" in "
                      f"a single trade, fees included."})
    need = MIN_CLOSED_TRADES["instant" if profile == "instant" else "default"]
    if 0 < closed_trades_this_stage < need:
        findings.append({"severity": "warning", "rule": "RTP s.4",
            "detail": f"{closed_trades_this_stage} closed trades this stage; {need} required "
                      f"(each open >= 10 min) before a payout request."})
    if uses_third_party_strategy:
        findings.append({"severity": "breach", "rule": "ToU 9.1(c), 9.1(g)",
            "detail": "Bots, purchased signals, third-party account management and "
                      "pass-my-challenge services are prohibited. Using one on a challenge "
                      "may void the account regardless of result."})
    if accounts_at_this_level > 1:
        findings.append({"severity": "warning", "rule": "ToU 6.3",
            "detail": f"{accounts_at_this_level} accounts of one size. Several challenges are "
                      f"allowed, but only one Trader Stage account per account size can be active."})
    if p["min_days"] and 0 < trading_days_so_far < p["min_days"]:
        findings.append({"severity": "warning", "rule": "Rules",
            "detail": f"{trading_days_so_far} trading days so far; {p['min_days']} required "
                      f"to clear the stage."})
    clear = not findings
    findings = findings or [{"severity": "ok", "rule": "—",
                             "detail": "No breach detected against the rules modelled here."}]
    findings += counts
    # Prohibited practices a trade plan cannot show: stated every time, as information.
    findings += [{"severity": "info", "rule": "ToU 9.1(b)",
                  "detail": "Copy, mirrored or coordinated trading between accounts or traders "
                            "is prohibited. troid cannot check this from the inputs."},
                 {"severity": "info", "rule": "ToU 9.1(b)",
                  "detail": "Opposite positions across connected accounts are prohibited, such as a "
                            "long on one account and a short on the same asset on another. troid "
                            "cannot check this from the inputs."}]
    return {"profile": p["name"], "clear": clear, "findings": findings,
            "caveat": "Checks only the rules modelled above; findings marked info are rules troid "
                      "cannot check from the inputs. Not a substitute for reading the firm's "
                      "Terms. Verify anything material with the firm directly."}


@mcp.tool()
def explain_rule(topic: str) -> dict:
    """Explain a prop-firm rule and why it matters, with the arithmetic.

    topics: crossover, reset, fees, leverage, drawdown, ladder, ruin, min_days,
            hold_limit, accounts, marketed_strategies, strategy_switching,
            opposite_positions, funded_stage, concentration, payouts, kyc,
            earlier_challenges
    """
    t = topic.lower().strip().replace(" ", "_")
    lib = {
      "crossover": "A funded account has two loss ceilings. Under Bitfunded the daily limit "
        "is a FIXED amount from the initial balance (FAQ); the max loss is a fixed floor from "
        "your starting quota. They swap where the day-start balance equals "
        "quota*(1 - maxloss + daily). On a $100k 1-Step that is $98,000 — only $2,000 below "
        "the start. A day that starts below $98,000 is bound by the max-loss floor, and the "
        "4% daily limit is not the constraint that day; above it, the daily limit binds. "
        "Intraday, which ceiling binds depends on that day's starting balance, not on equity "
        "alone. Size against the smaller of the two, always.",
      "reset": "Bitfunded's trading day resets at 00:00 UTC+8, which is 16:00 UTC all year "
        "(UTC+8 is a fixed offset). Not midnight. Local clocks move with daylight saving and UTC "
        "doesn't, so a local hour for the reset holds only for the date it was converted for. "
        "Because of the platform's settlement process the reset can take effect any time between "
        "00:00 and 00:10 UTC+8 (help centre, Criteria to be Success): 16:00-16:10 UTC. Those ten "
        "minutes are ambiguous: a fresh daily budget is certain only from 16:10 UTC. For a trader "
        "in New York the reset lands mid-session in every season, so a loss at 15:45 UTC and a "
        "loss at 16:15 UTC fall on different trading days and draw on different daily budgets. "
        "The trap: a floating "
        "loss that survives the reset counts in full against the new day, because the prior "
        "day's profit does not carry over, so a position inside the limit just before the "
        "reset can breach just after it without price moving.",
      "fees": "0.04% per side on notional: on the entry notional, and on the exit notional, "
        "which at the stop is quantity x stop. So the fee per unit is f x (entry + stop), and "
        "the fee share of risk is f(2 - s)/(s + f(2 - s)) on a long, f(2 + s)/(s + f(2 + s)) on a "
        "short, s the stop distance as a fraction of entry. Notional scales inversely with stop "
        "distance, so tight stops are punished hardest. At a 3.9% stop that's about 2% of risk; "
        "at a 0.3% scalp stop about 21%, either side.",
      "leverage": "Leverage does not determine your loss — the stop does. risk = "
        "|entry-stop| x quantity, and leverage appears nowhere in it. What leverage changes "
        "is margin posted and liquidation distance. Under ISOLATED margin a long is liquidated "
        "near entry x (1 - 1/leverage) and a short near entry x (1 + 1/leverage): a distance of "
        "about entry / leverage, ~20% at 5x, a little less after the exchange's maintenance "
        "margin. Under CROSS margin the whole account "
        "backs the position, so at any size a 5x cap allows the firm's own 4%/6% floors are "
        "breached long before exchange liquidation. troid models cross margin by default; it "
        "has no recorded source for which margin modes Bitfunded offers. See 'cross'.",
      "cross": "Under cross margin, troid's default model (troid has no recorded source for "
        "Bitfunded's margin modes; the 5x leverage cap is from the help centre, Challenge & "
        "Trader Stage), every position is backed by the entire account balance. Consequence one: exchange liquidation never binds — even at the 65% "
        "margin cap it sits at ~31% adverse move while the 6% floor binds at 1.85%. The firm's "
        "floors ARE your liquidation model. Consequence two: nothing cuts a runaway position "
        "before the firm fails you. Under isolated, the exchange would liquidate at ~20% for "
        "the position's own margin, and the account survives only if that comes before the "
        "daily limit and the floor, and takes less than either has left: a floating loss counts "
        "toward both, and on a large position the daily limit comes first. Your stop is the only circuit breaker in "
        "front of the firm's. Consequence three, the danger zone: at the 65% margin cap the "
        "daily limit binds at a 1.23% adverse move — TIGHTER than a normal 1.66% stop. At that "
        "size your stop sits behind the breach line and cannot save you.",
      "drawdown": "Bitfunded's max loss is STATIC — measured from the account quota, not a "
        "high-water mark. So profit permanently widens the buffer: up $3,000 and the floor "
        "is unchanged while your room grows. The opening stretch is the dangerous one, and "
        "the account gets structurally safer the further ahead it gets. Trailing drawdown "
        "(BrightFunded 1-Step, Crypto Fund Trader 1-Phase) works the opposite way: the floor "
        "follows the high-water mark up until it locks at the initial balance after +6%. "
        "Crypto Fund Trader's 2-Phase is static from the initial balance. A drawdown type "
        "belongs to a product, not a firm.",
      "ladder": "Scaling in does not increase position size at fixed risk — it decreases it. "
        "With the stop anchored to the first entry's structure, later tranches sit further "
        "from the stop and earn less quantity. Five strength tranches hold about 34% LESS "
        "than a single entry at the same risk. The benefit is conditionality: you fill more "
        "on trades that work than on trades that don't.",
      "ruin": "Under a proportional cap (risk at most c of the REMAINING budget), budget "
        "after n losses is B(1-c)^n — it approaches zero without reaching it, so ruin by "
        "realized losses is unreachable and the real failure mode is a stalled account. "
        "Uncapped, a fixed fraction f of quota reaches the floor in ceil(maxloss/f) losses: "
        "12 at 0.5%, 6 at 1%, 3 at 2%, and reaching it is the breach. At a professional "
        "+0.35R edge, 1% uncapped blows up 68% of the time within a year; 2% is 100% "
        "(MODELLED: income_math.py). Under a cap, zero.",
      "min_days": "No minimum number of trading days (FAQ; the help centre shows none). The Terms "
        "before 8 December 2026 said five; the current Terms state no number. A payout needs at "
        "least 2 closed trades in the period, 3 on Instant, each open 10 minutes (RTP s.4).",
      "hold_limit": "The hold limit is tiered by asset (help centre, Restricted Trading "
        "Practices s.1): majors (" + ", ".join(sorted(MAJORS)) + ") 10 days, other crypto 7, "
        "TradFi 5. The limit follows the asset, not the product. Profits from a breaching "
        "trade can be removed from payout eligibility.",
      "accounts": "One User Profile per person (ToU 5.1), and one active Trader Stage account per "
        "account size (ToU 6.3). Across seven sizes that caps funded capital at $355,000 — not ten copies "
        "of the largest account, which is what most multi-account plans assume.",
      "marketed_strategies": "ToU 9.1 prohibits purchased signals, bots, copied or mirrored "
        "trading, third-party account management and pass-my-challenge services. Using one on a "
        "challenge may place you in breach regardless of how it performs.",
      "strategy_switching": "The Terms before 8 December 2026 prohibited switching strategies "
        "between assessment and funded accounts. The current Terms do not state that rule.",
      "opposite_positions": "ToU 9.1(b) prohibits opposite positions on one asset, within or across "
        "accounts: a long on one account and a short on the same asset on another. Hedged "
        "pairs cancel each other's market risk while each account keeps its own chance of "
        "passing, which is why firms prohibit them. troid cannot see connected accounts.",
      "funded_stage": "Trader Stage limits depend on the path (help centre, Challenge & Trader "
        "Stage): after the 1-Step 4% daily / 6% max, after the Express 3% / 3%, after the "
        "2-Step 5% / 8%, each with an 80% split; Instant 3% / 6% with a 60% split; leverage "
        "1:5 on each. " + FIRM_RULES["trader_stage_rule"] + " " + FIRM_RULES["payout_review"],
      "concentration": "Bitfunded counts margin across the whole account, not one trade at a time "
        "(Restricted Trading Practices s.3). " + FIRM_RULES["concentration_limit"] + " Another is "
        "four positions of 2,000 USDT each, open at once on a 10,000 USDT account: 80% (s.2). The page "
        "also warns against several highly correlated positions (s.2). It doesn't define exposure; troid "
        "reads it as margin posted.",
      "payouts": "Bitfunded's payouts, by product. " + FIRM_RULES["payouts_note"] + " On Instant "
        "no single pair may make up 60% or more of the period's net profit: one that does brings a 50% "
        "penalty on the withdrawable profit. " + FIRM_RULES["payout_review"],
      "kyc": "Bitfunded's identity checks (Terms 5.4; help centre, How to withdraw?). " + FIRM_RULES["kyc"],
      "earlier_challenges": "Bitfunded's Terms on a challenge already bought. " + FIRM_RULES["earlier_challenges"],
    }
    if t not in lib:
        return {"error": f"unknown topic. options: {', '.join(sorted(lib))}"}
    return {"topic": t, "explanation": lib[t],
            "tier": "DERIVED or SOURCED — run verify_claims.py in the repo to reproduce.",
            **({"sources": [f"{RULE_SOURCES[k]}, read {RULES_READ}" for k in TOPIC_RULES[t]]} if t in TOPIC_RULES else {})}


@mcp.tool()
def asset_cost(price: float, atr: float, atr_multiple: float = 1.5,
               risk: float = 500.0, leverage: float = 5.0, side: str = "long") -> dict:
    """What a given asset costs you to trade, from its price and ATR.

    Fee drag depends only on stop distance as a percentage of price, and slightly on the
    side (the exit fee is charged at the stop, below entry on a long, above it on a short)
    — the instrument is irrelevant. But with ATR-based stops the asset's normalised
    volatility sets that percentage, so the asset decides your drag indirectly. Works on
    any instrument the firm lists, crypto or otherwise.

    side: "long" or "short", priced at entry = price.
    """
    s = 1 if side.lower().startswith("l") else -1
    atr_pct = atr / price * 100
    stop_dist = atr_multiple * atr
    stop_frac = stop_dist / price
    stop = price - s * stop_dist
    fee_unit = FEE_PER_SIDE * (price + stop)          # fee x (entry + stop), as size_trade prices it
    qty = risk / (stop_dist + fee_unit)
    notional = qty * price
    drag = fee_unit / (stop_dist + fee_unit) * 100
    # the stop fraction x at which drag is D = 5%: f(2 - s*x)(1 - D) = D*x, so x = 2f(1 - D) / (D + s*f(1 - D))
    min_stop_5 = 2 * FEE_PER_SIDE * 0.95 / (0.05 + s * FEE_PER_SIDE * 0.95)
    return {
        "atr_pct_of_price": round(atr_pct, 3),
        "stop_pct": round(stop_frac * 100, 3),
        "fee_drag_pct_of_risk": round(drag, 2),
        "quantity": round(qty, 8),
        "notional": round(notional, 2),
        "margin": round(notional / leverage, 2),
        "min_atr_multiple_for_5pct_drag": round(min_stop_5 / (atr / price), 2),
        "note": (f"A {stop_frac*100:.2f}% stop hands {drag:.1f}% of your risk to fees. "
                 f"Keep drag under 5% by stopping wider than {min_stop_5*100:.2f}% of "
                 f"price, which on this asset is {min_stop_5/(atr/price):.2f}x ATR."),
    }


@mcp.tool()
def list_profiles() -> dict:
    """List the challenge rule sets troid models, with the crossover for each."""
    out = {}
    for k, p in PROFILES.items():
        cross = (1 - p["maxloss"] / 100) + p["daily"] / 100
        out[k] = {"name": p["name"], "daily_loss_pct": p["daily"],
                  "max_loss_pct": p["maxloss"], "profit_target_pct": p["target"],
                  "min_trading_days": p["min_days"],
                  "crossover_pct_of_quota": round(cross * 100, 2),
                  "room_before_max_loss_binds_pct": round((1 - cross) * 100, 2)}
    out["_note"] = ("Express is the tightest structure (3% daily, 3% maximum: its crossover is the starting "
                    "balance), then Instant (3% daily), then the 1-Step (4%, 6%, the highest target). Sizing that "
                    "clears a tighter structure clears a looser one on the same account.")
    return out


if __name__ == "__main__":
    mcp.run()
