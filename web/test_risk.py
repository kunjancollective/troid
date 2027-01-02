#!/usr/bin/env python3
"""The desk skill's script, .claude/skills/prop-trading-desk/scripts/risk.py, on the balances in its config and the numbers of a
trade (2026-12-29).

A balance that can't be right stops it, in `budget` and in `size`, with a message that names the field and no figure printed. Until
then a day start of 0 gave a $100,000 2-Step at $96,000 a daily floor of -$5,000 and a trade that read OK. A number of the trade's
own that can't be right stops `size` the same way, by the name of its flag: until then a leverage of -5 read OK with a margin of
-$9,262.69. What can be right prints what it printed before, and the rules are ask troid's own, value by value (balances() and, from
kunjancollective/troid#102 on, tradeFigures() in web/api/troid.js).

  python web/test_risk.py          # needs node, and `npm ci` in web/, for ask troid's side of it
Its configs are config.example.json with other balances, in a temporary folder: never a real account's.
A cheap coin's entry, stop and target are checked too: in the decimals the coin needs, never all to cents, and the target is ask troid's.
"""
from __future__ import annotations

import argparse
import contextlib
import copy
import io
import itertools
import json
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / ".claude" / "skills" / "prop-trading-desk"
SCRIPT = SKILL / "scripts" / "risk.py"
sys.path.insert(0, str(SCRIPT.parent))
import risk  # noqa: E402

EXAMPLE = json.loads((SKILL / "config.example.json").read_text(encoding="utf-8"))
TMP = tempfile.TemporaryDirectory(prefix="troid-risk-")
CONFIG = Path(TMP.name) / "config.json"
FIELDS = ["initial_balance", "current_balance", "current_equity", "day_start_balance", "high_water_mark"]
OUT = object()                                             # a field left out of the config
README = ["size", "--symbol", "BTCUSDT", "--side", "long", "--entry", "78000", "--stop-atr", "1.5", "--atr", "2000", "--target-r", "2"]
COMMANDS = [["budget"], ["budget", "--json"], README, [*README, "--json"]]
TRAILING = {"drawdown_type": "trailing"}                   # no profile in the example uses the high-water mark; this makes one
fails, n = [], 0


def ok(name, cond, info=""):
    global n
    n += 1
    print(("ok   " if cond else "FAIL ") + name + ("" if cond else f"  {str(info)[:600]}"))
    if not cond:
        fails.append(name)


def write(account, rules=None):
    cfg = copy.deepcopy(EXAMPLE)
    cfg["account"].update(account)
    cfg["account"] = {k: v for k, v in cfg["account"].items() if v is not OUT}
    cfg["rules"].update(rules or {})
    CONFIG.write_text(json.dumps(cfg), encoding="utf-8")


def run(command, profile="1step"):
    """(exit code, stdout, stderr) of a command on the config just written, as the command line gives them."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = risk.main(["--config", str(CONFIG), "--profile", profile, *command])
        except SystemExit as e:                            # sys.exit("words"): Python prints them on stderr and exits 1
            print(e.code, file=sys.stderr)
            code = 1
        except Exception as e:                             # noqa: BLE001  (what was a traceback)
            code = f"traceback: {type(e).__name__}: {e}"
    return code, out.getvalue(), err.getvalue()


def every(account, rules=None, profile="1step"):
    """What each command gives on this account, the --json ones as what they say: 101000.0 is 101000."""
    write(account, rules)
    got = [run(c, profile) for c in COMMANDS]
    return [(code, json.loads(out) if "--json" in c and out else out, err) for c, (code, out, err) in zip(COMMANDS, got)]


def refusal(*said):
    return 1, "", f"{CONFIG}: " + "; ".join(f"{field} must be a number above zero (got {got})" for field, got in said) + "\n"


# --- a balance that can't be right, as a config would hold it: the message gives it back the same way
AT = {"initial_balance": 100000, "current_balance": 96000, "current_equity": 96000, "day_start_balance": 102000, "high_water_mark": 100000}
BAD = ["0", "0.0", "-5", "-102000.55", "NaN", "Infinity", "-Infinity", '""', '" "', '"0"', '"0.00"', '"-5"', '"+5"', '"abc"', '"$102,000"', '"€102,000"',
       '"102,00"', '"0,500"', '"1,02,000"', '"1234,567"', '"102.000,50"', '"102 000"', '"102000."', '".5"', '"1e5"', '"0x10"', '"102_000"', '"nan"', '"inf"', '"١٠٢٠٠٠"',
       "true", "false", "null", "[102000]", "{}"]
profiles = itertools.cycle(EXAMPLE["profiles"])            # the check knows nothing of the profile: each takes its turn
for text in BAD:
    wrong = []
    for field in FIELDS:
        write({**AT, field: json.loads(text)})
        wrong += [(field, p, c[0], got) for c, p in zip(COMMANDS, profiles) if (got := run(c, p)) != refusal((field, text))]
    ok(f"a balance of {text} stops budget and size, text and --json, by the name of the field, with no figure: each of the five", not wrong, wrong)
for field, text in (("day_start_balance", "0"), ("current_equity", '""'), ("initial_balance", "null")):
    write({**AT, field: json.loads(text)})
    got = [subprocess.run([sys.executable, str(SCRIPT), "--config", str(CONFIG), *c], capture_output=True, text=True, encoding="utf-8") for c in COMMANDS]
    ok(f"the same from the command line: {field} at {text} exits 1 with that one line on stderr and nothing on stdout",
       all((r.returncode, r.stdout, r.stderr) == refusal((field, text)) for r in got), got)

wrong = [(field, got) for field in ("initial_balance", "current_balance") for got in every({**AT, field: OUT}) if got != refusal((field, "nothing"))]
ok("initial_balance or current_balance left out stops it by name: nothing stands in for either", not wrong, wrong)
two = refusal(("initial_balance", "nothing"), ("current_balance", "nothing"))
CONFIG.write_text(json.dumps({k: v for k, v in EXAMPLE.items() if k != "account"}), encoding="utf-8")
ok("  and both are named when the config has no account at all", all(run(c) == two for c in COMMANDS), run(COMMANDS[0]))
got = every({**AT, "initial_balance": "", "day_start_balance": 0, "high_water_mark": None})
ok("every bad balance is named, one the profile doesn't use among them", all(g == refusal(("initial_balance", '""'), ("day_start_balance", "0"), ("high_water_mark", "null")) for g in got), got)
got = [every({**AT, "current_equity": v})[0] for v in ("x" * 500, 10 ** 400)]
ok("a long value, or a number too long to be one, is cut to 40 characters", got == [refusal(("current_equity", '"' + "x" * 39)), refusal(("current_equity", "1" + "0" * 39))], got)
write({**AT, "day_start_balance": 0})
got = run(["budget"], "trader")
ok("an unknown profile is still the first thing said", got[0] == 1 and got[1] == "" and got[2].startswith("Unknown profile 'trader'. Available: 1step, "), got)

# --- one that can: the five apart from each other, on a trailing drawdown, so that each of them moves a figure
FIVE = {"initial_balance": 100000, "current_balance": 101000, "current_equity": 101250.5, "day_start_balance": 100500, "high_water_mark": 102000}
base = every(FIVE, TRAILING)
still = [field for field in FIELDS if every({**FIVE, field: FIVE[field] + 250}, TRAILING) == base]
ok("  (each of the five moves a figure on this account)", not still and all(code == 0 and not err for code, _, err in base), still or base)
for how, as_text in (("with commas", "{:,}".format), ("without", str), ("with cents", "{:,.2f}".format), ("with spaces round it", " {:,} ".format)):
    wrong = [(field, as_text(FIVE[field])) for field in FIELDS if every({**FIVE, field: as_text(FIVE[field])}, TRAILING) != base]
    ok(f"a balance written as text {how} (\"{as_text(FIVE['current_equity'])}\") is that number, in each of the five", not wrong, wrong)
write({**AT, "day_start_balance": "102,000"})
ok("  so a day start of \"102,000\" at $96,000 on the 1-Step is $2,000 past the limit, and size says BLOCK",
   "\nDaily budget      $-2,000.00\n" in run(["budget"])[1] and run(README)[1].startswith("BLOCK — binding constraint is daily loss limit\n"), run(README))
for left, other in (("day_start_balance", "current_balance"), ("current_equity", "current_balance"), ("high_water_mark", "initial_balance")):
    ok(f"{left} left out is {other}, as before", every({**FIVE, left: OUT}, TRAILING) == every({**FIVE, left: FIVE[other]}, TRAILING), every({**FIVE, left: OUT}, TRAILING))

# --- a cheap coin's prices. Until 2026-12-29 all three were printed to cents: a long from 0.0821 with a stop at 0.0815 read "Entry 0.08, Stop 0.08,
# Target 0.08 (2.00R)", and a short from 0.5 with one at 0.9 had a target of -0.30. The figures by hand: entry ± R × the stop distance
write(dict.fromkeys(FIELDS, 100000))


def sized(side, entry, stop, *aim):
    """The size command's text and its --json on one trade, or the line it stops with and None."""
    c = ["size", "--symbol", "X", "--side", side, "--entry", entry, "--stop", stop, *aim]
    out, err = run(c)[1:]
    return (out, json.loads(run([*c, "--json"])[1])) if out else (err, None)


def lines(out):
    """Its Entry, Stop and Target lines."""
    return {w[0]: w[1].strip() for w in (x.split(" ", 1) for x in out.splitlines()) if w[0] in ("Entry", "Stop", "Target")}


for side, entry, stop, away, target in (("long", "0.0821", "0.0815", "0.73%", "0.0833"), ("short", "0.0821", "0.0827", "0.73%", "0.0809"),
                                        ("long", "0.00001234", "0.000012", "2.76%", "0.00001302"), ("long", "1.2345", "1.23", "0.36%", "1.2435"), ("long", "1.2345", "1.1", "10.90%", "1.5035"),
                                        ("long", "0.0000000123", "0.000000012", "2.44%", "0.0000000129"), ("long", "0.00763227069", "0.00603991189459", "20.86%", "0.01081698828082"), ("long", "77872", "77303.5", "0.73%", "79,009.00"),
                                        ("short", "0.5", "0.7499", "49.98%", "0.0002")):
    out, js = sized(side, entry, stop, "--target-r", "2")
    shown = {"77872": "77,872.00", "77303.5": "77,303.50", "1.1": "1.10", "0.5": "0.50"}         # cents at least
    want = {"Entry": shown.get(entry, entry), "Stop": f"{shown.get(stop, stop)}  ({away} away)", "Target": f"{target}  (2.00R)"}
    ok(f"a {side} from {entry} with a stop at {stop}: the 2R target is {target}, printed with the entry and the stop, and in --json",
       lines(out) == want and js["target"] == float(target.replace(",", "")) and abs(js["rr"] - 2) < 1e-9 and js["target_unreachable"] is False
       and not any("target" in x for x in js["notes"]), (out, js.get("target"), js.get("rr")))
# kunjancollective/troid#111 stops size on a target at or under zero, by the name of its flag, before any figure. This passes with that in the script or without
STOPS, FAR = "def trade_figures(" in SCRIPT.read_text(encoding="utf-8"), " With this stop a short can gain less than 1.25R, before fees."
for aim, what, stop in ((("--target-r", "2"), "2R below the entry", "0.9"), (("--target-r", "1.25"), "1.25R below the entry", "0.9"), (("--target-pct", "120"), "120% below the entry", "0.9"),
                        (("--target", "-0.3"), "-0.3", "0.9"), (("--target", "0"), "0", "0.9"), (("--target-r", "1.235"), "1.235R below the entry", "0.905"),
                        (("--target-r", "1.333333"), "1.333333R below the entry", "0.9"), (("--target-r", "1.333334"), "1.333334R below the entry", "0.875"), (("--target-r", "1.618"), "1.618R below the entry", "0.81"),
                        (("--target-r", "2"), "2R below the entry", "0.749999995")):
    out, js = sized("short", "0.5", stop, *aim)
    if STOPS:
        ok(f"a short from 0.5 with a stop at {stop} and {' '.join(aim)} is stopped, by the name of {aim[0]}", js is None and out.startswith(aim[0] + " "), out)
        continue
    most = {"0.9": FAR, "0.905": FAR.replace("1.25R", "1.235R"), "0.875": FAR.replace("1.25R", "1.333334R"), "0.81": FAR.replace("1.25R", "1.613R"), "0.749999995": FAR.replace("1.25R", "2R")}[stop]
    note = f"This target can't be reached: {what} is at or under zero, and no price is.{most}"
    ok(f"a short from 0.5 with a stop at {stop} and {' '.join(aim)}: no target and no reward-to-risk; it says why, and how far a short can go",
       lines(out).get("Target") == "none above zero" and f"\n  note: {note}\n" in out and js["target"] is None and js["rr"] is None
       and js["target_unreachable"] is True and [x for x in js["notes"] if "target" in x] == [note], (out, js["notes"]))
for side, entry, stop, typed, shown in (("long", "0.0821", "0.0779", "0.09053", "0.09053  (2.01R)"), ("long", "0.5", "0.4775", "0.56753", "0.56753  (3.00R)"), ("short", "77872", "78450.5", "76543.217", "76,543.217  (2.30R)")):
    out, js = sized(side, entry, stop, "--target", typed)
    ok(f"a target typed as {typed} comes back as it was typed, printed and in --json", lines(out).get("Target") == shown and js["target"] == float(typed), (out, js.get("target")))
odd = [run(["size", "--symbol", "X", "--side", "short", "--entry", "inf", "--stop", "0.5", *aim]) for aim in (("--target-r", "2"), ("--target", "-1"), ("--target", "1"))]
ok("an entry of inf is said to be wrong in words, never by a Python error", all(code == 1 and (err.startswith("--entry ") if STOPS else "  BLOCK: Stop 0.50 is at or below entry inf on a short.\n" in out) for code, out, err in odd), odd)
out, js = sized("long", "0.0821", "0.0815")
ok("with no target given it still stops the trade for want of one, and says of none that it can't be reached", js["verdict"] == "BLOCK" and js["reasons"] == ["No take profit set, and the firm requires one on every order."]
   and js["target"] is None and js["target_unreachable"] is False and not any("target" in x for x in js["notes"]), (out, js))
got = [sized("long", "0.0821", "0.0827")[0], sized("short", "0.00001234", "0.000012")[0]]
# a stop worked out from a percent or an ATR isn't typed: to cents where those are close enough, as before, and on a cheap coin to more
worked = [lines(run(["size", "--symbol", "X", "--side", "long", "--entry", entry, *stop, "--target-r", "2"])[1])["Stop"].split()[0] for entry, *stop in
       (("79812.53", "--stop-pct", "1.1"), ("77872.25", "--stop-atr", "1.5", "--atr", "1234.567"), ("0.0821", "--stop-pct", "0.73"), ("0.00001234", "--stop-atr", "1.5", "--atr", "0.0000004"))]
ok("a stop worked out from a percent or an ATR is to cents where those are close enough, and to more on a cheap coin; one that was typed is as typed",
   worked == ["78,934.59", "76,020.40", "0.08150067", "0.00001174"] and lines(sized("long", "79812.53", "78934.59217", "--target-r", "2")[0])["Stop"] == "78,934.59217  (1.10% away)", worked)
ok("a stop on the wrong side is refused with both prices as they are", "  BLOCK: Stop 0.0827 is at or above entry 0.0821 on a long.\n" in got[0]
   and "  BLOCK: Stop 0.000012 is at or below entry 0.00001234 on a short.\n" in got[1], got)

# the target is ask troid's size_trade's, with its words where there is none (web/test_fee_parity.js holds the MCP server's to it, web/test_desk.py the desk's)
GRID = [[side, e, f"{float(e) * (1 + (pct if side == 'short' else -pct) / 100):.{len(e.partition('.')[2]) + 3}f}", r]
        for e in ("79812.5", "2455.31", "117.47", "31", "13.205", "1.2345", "0.5", "0.38215", "0.0821", "0.012345", "0.0000987", "0.00001234", "0.0000000123")
        for pct in (0.1, 0.9, 2.5, 45) for side in ("long", "short") for r in ("0.5", "1.25", "2", "3.3")]
AIM = """
const run = require("./api/troid.js")._runTool, at = { firm: "bitfunded", product: "1step", quota: 100000, equity: 100000, day_start: 100000, risk_pct: 0.5, leverage: 5 };
console.log(JSON.stringify(JSON.parse(process.argv[1]).map(([side, e, s, r]) => { const x = run("size_trade", { ...at, side, entry: +e, stop: +s, target_r: +r }, "live"); return [x.target, x.notes.filter((n) => /target/.test(n))]; })));
"""
r = subprocess.run(["node", "-e", AIM, json.dumps(GRID)], cwd=ROOT / "web", capture_output=True, text=True, encoding="utf-8")
asked = json.loads(r.stdout) if r.returncode == 0 else []
gives = [js and [js["target"], [x for x in js["notes"] if "target" in x]] for js in (sized(*t[:3], "--target-r", t[3])[1] for t in GRID)]
wrong = [x for x in zip(GRID, asked, gives) if x[1] != x[2] and not (STOPS and x[1][0] is None and x[2] is None)]
ok(f"over {len(GRID)} trades from $79,812.50 to a millionth of a cent its target is ask troid's, and so are its words where a short can't reach one ({sum(a[0] is None for a in asked)})",
   len(asked) == len(GRID) and sum(a[0] is None for a in asked) == 13 and not wrong, wrong[:3] or r.stderr)

# --- what the script printed before the check, whole (its output at 6251885)
START = dict.fromkeys(FIELDS, 100000)
for name, account, rules, profile, command, code, want in (
    ("config.example.json as it is, budget", START, {}, "1step", ["budget"], 0, """\
Profile           1-Step (Expert $100k, $999)
Equity            $100,000.00
Daily floor       $96,000.00   (basis $4,000.00)
Daily budget      $4,000.00
Drawdown floor    $94,000.00   (static)
Drawdown budget   $6,000.00

BINDING: daily loss limit — $4,000.00 of room
"""),
    ("config.example.json as it is, README.md's size", START, {}, "1step", README, 0, """\
OK — binding constraint is daily loss limit

Size        0.163335 BTCUSDT  ($12,740.10 notional, $2,548.02 margin at 5x)
Entry       78,000.00
Stop        75,000.00  (3.85% away)
Target      84,000.00  (2.00R)
Risk        $500.00  ($490.00 at stop + $10.00 fees, 2% fees)
Budget      $4,000.00 remaining (floor $94,000.00)
Consumes    12% of what's left
Breakers    [cross]  your stop 3.85%  →  daily loss limit 31.40%  →  max loss floor 47.10%  →  exchange liquidation (cross) none above zero

  note: 7 losses at this size fit, this one included; the 8th reaches the daily loss limit.
  note: Cross margin: exchange liquidation is beyond the firm's floor. Nothing cuts a runaway position before the firm fails you; your stop is the only circuit breaker in front of the floor.
"""),
    ("a 2-Step at $96,000 on a day that began at $102,000, budget", AT, {}, "2step_s1", ["budget"], 0, """\
Profile           2-Step Stage 1 (Expert $100k, $799 covers both)
Equity            $96,000.00
Daily floor       $97,000.00   (basis $5,000.00)
Daily budget      $-1,000.00
Drawdown floor    $90,000.00   (static)
Drawdown budget   $6,000.00

BINDING: daily loss limit — $-1,000.00 of room
"""),
    ("  the same, budget --json", AT, {}, "2step_s1", ["budget", "--json"], 0, """\
{
  "equity": 96000,
  "daily_floor": 97000.0,
  "daily_basis": 5000.0,
  "daily_budget": -1000.0,
  "drawdown_floor": 90000.0,
  "drawdown_type": "static",
  "drawdown_budget": 6000.0,
  "effective_budget": -1000.0,
  "binding": "daily loss limit"
}
"""),
    ("  the same, size", AT, {}, "2step_s1", README, 1, """\
BLOCK — binding constraint is daily loss limit

  BLOCK: No budget left — daily loss limit is already breached or at the line.
"""),
    ("a trailing drawdown from a high of $104,000, budget", {**AT, "current_balance": 101000, "current_equity": 101000, "day_start_balance": 100500, "high_water_mark": 104000},
     TRAILING, "1step", ["budget"], 0, """\
Profile           1-Step (Expert $100k, $999)
Equity            $101,000.00
Daily floor       $96,500.00   (basis $4,000.00)
Daily budget      $4,500.00
Drawdown floor    $98,000.00   (trailing)
Drawdown budget   $3,000.00

BINDING: max drawdown — $3,000.00 of room
"""),
    ("a short by percent, with its own risk and leverage", START, {}, "2step_s1",
     "size --symbol ETHUSDT --side short --entry 2500 --stop-pct 4 --target-pct 10 --risk-usd 400 --leverage 3".split(), 0, """\
OK — binding constraint is daily loss limit

Size        3.92003 ETHUSDT  ($9,800.08 notional, $3,266.69 margin at 3x)
Entry       2,500.00
Stop        2,600.00  (4.00% away)
Target      2,250.00  (2.50R)
Risk        $400.00  ($392.00 at stop + $8.00 fees, 2% fees)
Budget      $5,000.00 remaining (floor $90,000.00)
Consumes    8% of what's left
Breakers    [cross]  your stop 4.00%  →  daily loss limit 51.02%  →  max loss floor 102.04%  →  exchange liquidation (cross) 1014.83%

  note: 12 losses at this size fit, this one included; the 13th reaches the daily loss limit.
  note: Cross margin: exchange liquidation is beyond the firm's floor. Nothing cuts a runaway position before the firm fails you; your stop is the only circuit breaker in front of the floor.
"""),
    ("a long by price at 2% risk, cut by the budget", START, {}, "instant",
     "size --symbol BTCUSDT --side long --entry 60000 --stop 58800 --target 63000 --risk-pct 2".split(), 0, """\
REDUCE — binding constraint is daily loss limit

Size        0.84167 BTCUSDT  ($50,500.19 notional, $10,100.04 margin at 5x)
Entry       60,000.00
Stop        58,800.00  (2.00% away)
Target      63,000.00  (2.50R)
Risk        $1,050.00  ($1,010.00 at stop + $40.00 fees, 4% fees)
Budget      $3,000.00 remaining (floor $94,000.00)
Consumes    35% of what's left
Breakers    [cross]  your stop 2.00%  →  daily loss limit 5.94%  →  max loss floor 11.88%  →  exchange liquidation (cross) none above zero

  note: Cut from $2,000.00 to $1,050.00 — the daily loss limit budget caps it.
  note: 2 losses at this size fit, this one included; the 3rd reaches the daily loss limit.
  note: Cross margin: exchange liquidation is beyond the firm's floor. Nothing cuts a runaway position before the firm fails you; your stop is the only circuit breaker in front of the floor.
"""),
    ("a leverage over the firm's cap", START, {}, "1step", "size --symbol BTCUSDT --side long --entry 60000 --stop 59400 --target-r 2 --leverage 10".split(), 1, """\
BLOCK — binding constraint is daily loss limit

  BLOCK: Leverage 10.0x exceeds the 5x cap.
"""),
    ("no target", START, {}, "1step", "size --symbol BTCUSDT --side long --entry 60000 --stop 59400".split(), 1, """\
BLOCK — binding constraint is daily loss limit

  BLOCK: No take profit set, and the firm requires one on every order.
"""),
):
    write(account, rules)
    got = run(command, profile)
    ok(f"{name}, prints what it did", got == (code, want, ""), got)

# --- the trade's own numbers: one that can't be right stops size, by the name of its flag, on config.example.json as it is
FLAGS = ["--entry", "--stop", "--stop-pct", "--stop-atr", "--atr", "--target", "--target-r", "--target-pct", "--leverage", "--risk-usd", "--risk-pct"]
LONG = {"--side": "long", "--entry": "60000", "--stop": "59400", "--target-r": "2"}
SHORT = {"--side": "short", "--stop": "60600"}
ATR = {"--stop": OUT, "--stop-atr": "1.5", "--atr": "400"}
USED = {"--stop-pct": {"--stop": OUT}, "--stop-atr": ATR, "--atr": ATR, "--target": {"--target-r": OUT}, "--target-pct": {"--target-r": OUT}}      # what else LONG changes so that the number is used


def size(trade, joined=False):
    """size on LONG with these changes, a flag and its value in two words or in one ("--stop=59400")."""
    pairs = [(flag, value) for flag, value in {**LONG, **trade}.items() if value is not OUT]
    return ["size", "--symbol", "BTCUSDT", *(word for flag, value in pairs for word in ([f"{flag}={value}"] if joined else [flag, value]))]


def stopped(*said):
    return 1, "", "; ".join(said) + "\n"


def above_zero(flag, got):
    return f"{flag} must be a number above zero (got {got})"


write(START)
NUMBERS = ["0", "0.00", "-0", "-5", "-0.5", "-1.2e-05", "nan", "NaN", "-nan", "inf", "-inf", "Infinity", "1e999"]             # said as typed
TEXTS = ["", " ", "abc", "5x", "2%", "$60,000", "60k", "60,00", "0,500", "6,0000", "1,02,000", "60.000,50", "60 000", "-5,000", "0x10"]      # and these in quotes
for text in NUMBERS + TEXTS:
    got = text if text in NUMBERS else json.dumps(text)
    wrong = [(c, r) for flag in FLAGS for trade in ({**USED.get(flag, {}), flag: text}, {flag: text}) for c in (size(trade), [*size(trade, joined=True), "--json"])
             if (r := run(c)) != stopped(above_zero(flag, got))]
    ok(f"a number of {got} stops size, text and --json, by the name of its flag, whether the trade uses it or not: each of the {len(FLAGS)}", not wrong, wrong)
for flag, text, shown in (("--leverage", "-5", "-5"), ("--stop", "-1.2e-05", "-1.2e-05"), ("--entry", "", '""')):
    got = [subprocess.run([sys.executable, str(SCRIPT), "--config", str(CONFIG), *c], capture_output=True, text=True, encoding="utf-8") for c in (size({flag: text}), [*size({flag: text}), "--json"])]
    ok(f"the same from the command line: {flag} at {shown} exits 1 with that one line on stderr and nothing on stdout",
       all((r.returncode, r.stdout, r.stderr) == stopped(above_zero(flag, shown)) for r in got), got)
got = run(["size", "--help"])[1]
ok(f"  (those {len(FLAGS)} are every number size takes)", set(re.findall(r"(--[a-z-]+) [A-Z]", got)) - {"--symbol"} == set(FLAGS), got)
got = run(size({"--risk-pct": "1,0", "--leverage": "-5", "--entry": "nan"}))
ok("every bad number is named, in one line", got == stopped(above_zero("--entry", "nan"), above_zero("--leverage", "-5"), above_zero("--risk-pct", '"1,0"')), got)
got = [run(size({"--entry": text})) for text in ("x" * 500, "9" * 400)]
ok("a long one is cut to 40 characters", got == [stopped(above_zero("--entry", '"' + "x" * 39)), stopped(above_zero("--entry", "9" * 40))], got)
write(AT)
got = run(size({"--leverage": "-5"}), "2step_s1")
ok("one is named on an account with no budget left too: the check comes before any figure", got == stopped(above_zero("--leverage", "-5")), got)
write({**AT, "day_start_balance": 0})
got = run(size({"--leverage": "-5"}))
ok("a balance that can't be right is said first", got == refusal(("day_start_balance", "0")), got)

# numbers above zero that still can't make a trade: a price at zero or below, or a target where the trade loses
write(START)
for flag, trade, refused, says, taken in (                 # refused: each value, and what the message says it got
    ("--stop-pct", {"--stop": OUT}, {"100": "100", "150": "150"}, "--stop-pct must be under 100 on a long (got {}): the stop would be at zero or below", "99.9"),
    ("--stop-atr", ATR, {"150": "60000", "200": "80000"}, "--stop-atr x --atr must be under the entry on a long (got {}): the stop would be at zero or below", "149.9"),
    ("--target", {"--target-r": OUT}, {"60000": "60000", "59999.99": "59999.99", "50,000": "50,000"}, "--target must be above the entry on a long (got {})", "60000.01"),
    ("--target", {**SHORT, "--target-r": OUT}, {"60000": "60000", "60000.01": "60000.01", "70,000": "70,000"}, "--target must be under the entry on a short (got {})", "59999.99"),
    ("--target-pct", {**SHORT, "--target-r": OUT}, {"100": "100", "150": "150"}, "--target-pct must be under 100 on a short (got {}): the target would be at zero or below", "99.9"),
    ("--target-r", {**SHORT, "--stop": "90000"}, {"2": "60000", "3": "90000"}, "--target-r x the stop distance must be under the entry on a short (got {}): the target would be at zero or below", "1.9"),
):
    wrong = [(value, r) for value, got in refused.items() for form in ([], ["--json"]) if (r := run(size({**trade, flag: value}) + form)) != stopped(says.format(got))]
    got = run(size({**trade, flag: taken}))
    ok(f"{says.format(', '.join(refused.values()))}; {flag} {taken} there is a trade", not wrong and got[0] == 0 and got[1].startswith("OK") and not got[2], wrong or got)
# exactly zero, where the sum leaves a hair above it (1.1e-16 and 4.5e-13): the two trades in the correction log, 2027-01-02
for name, trade, says in (
    ("a long's stop: 10 x an ATR of 0.09 under 0.9", {"--entry": "0.9", "--stop": OUT, "--stop-atr": "10", "--atr": "0.09"}, "--stop-atr x --atr must be under the entry on a long (got 0.9): the stop would be at zero or below"),
    ("a short's target: 10R on a stop 10% away, at 1,550.79", {**SHORT, "--entry": "1550.79", "--stop": OUT, "--stop-pct": "10", "--target-r": "10"}, "--target-r x the stop distance must be under the entry on a short (got 1550.79): the target would be at zero or below"),
):
    wrong = [r for form in ([], ["--json"]) if (r := run(size(trade) + form)) != stopped(says)]
    ok(f"  and one that works out at exactly zero by a sum that leaves a hair above it is stopped too: {name}", not wrong, wrong)
got = run(size({**SHORT, "--target-r": OUT, "--target": "0.001"}))
ok("  a target typed next to zero isn't worked out: it is a note, as before, and never a Python error", got[0] == 0 and "\n  note: This target can't be reached: 0.001 is " in got[1] and not got[2], got)
got = run(size({**SHORT, "--entry": "62", "--stop": "63.55", "--target-r": "40"}))
ok("  and the message on one that works out at exactly zero gives the entry itself, never a number a hair under it", got == stopped("--target-r x the stop distance must be under the entry on a short (got 62): the target would be at zero or below"), got)
fine = [{**SHORT, "--stop": OUT, "--stop-pct": "150", "--target-r": "0.5"}, {**SHORT, **ATR, "--stop-atr": "200", "--target-r": "0.5"}, {"--target-r": OUT, "--target-pct": "150"}, {"--stop": "30000", "--target-r": "3"}]
got = [run(size(trade)) for trade in fine]
ok("  and on the other side, where the price only goes up, those percents and distances are trades", all(code == 0 and out.startswith("OK") and not err for code, out, err in got), got)
for name, trade, want in (
    ("a stop on the wrong side is the BLOCK it was", {"--stop": "60600"}, "Stop 60,600.00 is at or above entry 60,000.00 on a long."),
    ("  also where 2R of it would put a short's target below zero: it is the stop that is wrong", {"--side": "short", "--stop": "20000"}, "Stop 20,000.00 is at or below entry 60,000.00 on a short."),
):
    got = run(size(trade))
    ok(name, got == (1, f"BLOCK — binding constraint is daily loss limit\n\n  BLOCK: {want}\n", ""), got)
got = run(size({"--stop": "60600", "--target-r": OUT, "--target": "58000"}))
ok("  and with a target price on the wrong side as well, the target is named, as the MCP server names it", got == stopped("--target must be above the entry on a long (got 58000)"), got)

# and one that can be right, however it is written. 1,000 in each of the eleven, in a trade that uses it
THOUSAND = {"--entry": {"--stop": "990"}, "--stop": {"--entry": "1010"}, "--stop-pct": {**SHORT, "--stop": OUT, "--target-r": "0.05"}, "--stop-atr": {**ATR, "--atr": "0.6"}, "--atr": ATR,
            "--target": {**SHORT, "--target-r": OUT}, "--target-pct": {"--target-r": OUT}}
plain = {flag: run(size({**THOUSAND.get(flag, {}), flag: "1000"})) for flag in FLAGS}
still = [flag for flag in FLAGS if plain[flag][2] or plain[flag] == run(size({**THOUSAND.get(flag, {}), flag: "1100"}))]
ok("  (1000 is taken in each of the eleven, and moves a figure)", not still, [plain[flag] for flag in still])
for text in ("1,000", "1,000.00", " 1,000 ", "1e3", "+1000", "1000.", "1_000"):
    wrong = [(flag, r) for flag in FLAGS if (r := run(size({**THOUSAND.get(flag, {}), flag: text}))) != plain[flag]]
    ok(f'"{text}" is 1000 in each of the {len(FLAGS)}' + ("" if "," in text else ", as before"), not wrong, wrong)
ok("  and .5 is 0.5, as before", run(size({"--risk-pct": ".5"})) == run(size({"--risk-pct": "0.5"})) == run(size({})), run(size({"--risk-pct": ".5"})))

# one left out does what it did
ok("no leverage is the firm's 5x, and no risk 0.5% of the balance", run(size({})) == run(size({"--leverage": "5", "--risk-pct": "0.5"})) and " margin at 5x)" in run(size({}))[1], run(size({})))
for name, trade, want in (("no stop", {"--stop": OUT}, "Give a stop: --stop, --stop-atr (with --atr), or --stop-pct"),
                          ("--stop-atr with no --atr", {"--stop": OUT, "--stop-atr": "1.5"}, "--stop-atr needs --atr <value> (fetch ATR from TradingView first)")):
    ok(f"{name} says what is missing, as before", run(size(trade)) == stopped(want), run(size(trade)))
got = run(size({"--entry": OUT}))
ok("no entry is argparse's to say, as before", not got[1] and "the following arguments are required: --entry" in got[2], got)

# --- a config that isn't JSON, a balance typed 102,000 without quotes say: one line that gives its place, and no traceback
for name, text, says in (("with 102,000 typed without quotes", (SKILL / "config.example.json").read_text(encoding="utf-8").replace('"day_start_balance": 100000,', '"day_start_balance": 102,000,'), "line {} column "),
                         ("with nothing in it", "", "line 1 column 1 ")):
    CONFIG.write_text(text, encoding="utf-8")
    place = says.format(1 + text[:text.find("102,000")].count("\n"))
    got = [run(c) for c in COMMANDS]
    ok(f"a config {name} stops budget and size on one line, which says where: {place.strip()}",
       all(code == 1 and out == "" and err.startswith(f"{CONFIG} isn't valid JSON: ") and place in err and err.count("\n") == 1 for code, out, err in got), got)

# --- the rule is ask troid's: the same values taken, for the same numbers, and the same refused
# The other balances are next to nothing there, so that none of them raises a high-water mark given below it (kunjancollective/troid#105)
ASK = """
const run = require("./api/troid.js")._runTool, { texts, fields } = JSON.parse(process.argv[1]);
const at = { firm: "brightfunded", product: "1step", quota: 0.001, equity: 0.001, day_start: 0.001, high_water_mark: 0.001 };
const value = (t) => ({ NaN, Infinity, "-Infinity": -Infinity })[t] ?? JSON.parse(t);
const taken = (r) => [...r.working[0].value, r.working.find((w) => w.step === "high-water mark").value];     // quota, equity, day start, high-water mark
console.log(JSON.stringify(fields.map((k, i) => texts.map((t) => { const r = run("check_budget", { ...at, [k]: value(t) }, "live"); return r.error ? null : taken(r)[i]; }))));
"""
GOOD = ["102000", "102000.5", "1.02e5", "0.01", '"102000"', '"102,000"', '"102,000.50"', '" 102,000 "', '"\\u00a0102,000\\n"', '"1,234,567.89"', '"0102000"', '"5"']
PAIRS = {"initial_balance": "quota", "current_equity": "equity", "day_start_balance": "day_start", "high_water_mark": "high_water_mark"}


def taken(field, text):
    """The number risk.py takes this for, or None where it stops."""
    write({**FIVE, field: json.loads(text)})
    try:
        return risk.load_config(str(CONFIG), "1step")["account"][field]
    except SystemExit:
        return None


def ask(script, **given):
    return subprocess.run(["node", "-e", script, json.dumps(given)], cwd=ROOT / "web", capture_output=True, text=True, encoding="utf-8")


# From kunjancollective/troid#102 on, ask troid checks a trade's own numbers (tradeFigures()) and refuses "0,500", which it reads as
# 500 until then. Both are compared once that is in its code, and left out before: this passes either way.
SINCE_102 = "function tradeFigures(" in (ROOT / "web/api/troid.js").read_text(encoding="utf-8")
texts = [t for t in GOOD + BAD if SINCE_102 or t != '"0,500"']
r = ask(ASK, texts=texts, fields=list(PAIRS.values()))
asked = {field: dict(zip(texts, row)) for field, row in zip(PAIRS, json.loads(r.stdout))} if r.returncode == 0 else {}
ok("ask troid's rule runs on the same values (node, web/api/troid.js)", len(asked) == len(PAIRS), r.stderr)
wrong = [(field, t, asked[field][t], taken(field, t)) for field in asked for t in texts if t != "null" and asked[field][t] != taken(field, t)]
ok(f"risk.py takes the {len(GOOD)} ask troid takes, as the same numbers, and refuses the {len(texts) - len(GOOD) - 1} it refuses, in each field both have",
   asked and not wrong and all(asked[f][t] is not None for f in asked for t in GOOD), wrong)
ok("  of those, only null differs: ask troid takes it as left out in a day start or a high-water mark, risk.py stops on it in every field",
   asked and [asked[f]["null"] is not None for f in PAIRS] == [False, False, True, True] and all(taken(f, "null") is None for f in FIELDS), asked)

# and a trade's own, in the six both have: each in a trade where any number above zero can stand
ASK_TRADE = """
const run = require("./api/troid.js")._runTool, { texts, trades } = JSON.parse(process.argv[1]);
const at = { firm: "bitfunded", product: "1step", quota: 1e5, equity: 1e5, day_start: 1e5 };
const read = (r) => { const [, trade, plan] = r.working.filter((w) => w.step === "inputs").map((w) => w.value);
  return { entry: trade[1], stop: trade[2], stop_pct: r.stop_distance_pct, target_r: trade[3], risk_pct: plan[0], leverage: plan[2] }; };
console.log(JSON.stringify(Object.keys(trades).map((k) => texts.map((t) => { const r = run("size_trade", { ...at, ...trades[k], [k]: t }, "live"); return r.error ? null : read(r)[k]; }))));
"""
ANY = {"side": "long", "entry": 1e9, "stop": 1e-9, "target_r": 1}
TRADES = {**dict.fromkeys(["entry", "stop", "target_r", "risk_pct", "leverage"], ANY), "stop_pct": {"side": "short", "entry": 1e9, "target_r": 1e-9}}


def read(name, text):
    """The number size takes this for, or None where it stops."""
    given = {**dict.fromkeys(["side", *risk.TRADE_FIGURES]), **{k: str(v) for k, v in TRADES[name].items()}, name: text}
    trade, bad = risk.trade_figures(argparse.Namespace(**given))
    return None if bad else getattr(trade, name)


if SINCE_102:
    READ = ["1000", "1,000", "1,000.50", " 1,000 ", "1e3", "+1000", "1000.", ".5"]
    texts = READ + NUMBERS + TEXTS
    r = ask(ASK_TRADE, texts=texts, trades=TRADES)
    asked = {(name, t): got for name, row in zip(TRADES, json.loads(r.stdout)) for t, got in zip(texts, row)} if r.returncode == 0 else {}
    differ = {(name, t) for (name, t), got in asked.items() if got != read(name, t)}
    known = {*itertools.product(["target_r", "risk_pct", "leverage"], ["", " "]), *itertools.product(["target_r"], ["0", "0.00", "-0"]), *itertools.product(TRADES, ["0x10"])}
    ok(f"of {len(texts)} texts in a trade's own numbers, size takes and refuses what ask troid does, as the same number, in each of the {len(TRADES)} both have, but for "
       "a blank (left out there), 0 as a target (the entry there) and 0x10 (16 there), which stop it",
       asked and differ == known and all(asked[name, t] is not None for name in TRADES for t in READ), r.stderr or differ ^ known)
else:
    print("     (a trade's own numbers aren't compared yet: ask troid checks them from kunjancollective/troid#102 on)")

TMP.cleanup()
print(f"\nRESULT: {len(fails)} failed ({n} checks)" + (f"; FAILED: {fails}" if fails else ""))
sys.exit(1 if fails else 0)
