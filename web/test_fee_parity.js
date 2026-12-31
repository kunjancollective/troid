// The fee convention, one across troid (the calculator audit's F6, live since 2026-10-07): a unit's fees are
// fee × (entry + stop), the exit fee charged on the exit notional at the stop, so the loss at the stop, both fees in it,
// is the risk to the cent, long or short. ask troid's live tools, its candidate's, the desk's figures (audit/model.py,
// the audit's own derivation of every figure the desk shows, which audit/run.py holds the built desk to each week) and
// the MCP server (mcp/server.py) give the same quantity, notional and loss at the stop on p-size's inputs and on the
// audit's fixed long and short cases (audit/cases.py, F6 and edge 05).
// And what comes next past the stop on isolated margin (2026-12-28), named the same by ask troid, the MCP server and the desk
// skill's script (risk.py); web/test_desk.py holds the desk's own note to it.
// And Bitfunded's margin rule (2026-12-28): ask troid's check and the MCP server count every open position together, the
// server's rule sentences are firms.json's, and each is held to the firm's own words. A trade whose own margin is already on one
// of its steps: ask troid's size_trade says so (2026-12-29) on the trades the MCP server's blocks.
//   node web/test_fee_parity.js
"use strict";
const path = require("path");
const { execFileSync } = require("child_process");
const handler = require("./api/troid.js");
const RC = handler._runTool, ROOT = path.join(__dirname, "..");
let n = 0, bad = 0;
const ok = (name, cond, got) => { n++; if (!cond) { bad++; console.log("FAIL " + name, String(JSON.stringify(got)).slice(0, 600)); } else console.log("ok   " + name); };

// each case in the desk's inputs (audit/model.py's x): p-size's question, then the audit's F6 regressions and edge 05
const BASE = { quota: 100000, equity: 100000, daystart: 100000, side: 1, entry: 60000, stop: 59400, targetR: 2, riskPct: 0.5, capPct: 35, lev: 5, mode: "cross" };
const CASES = [
  ["p-size: short 77,872 with a 0.3% stop at $96,000, 0.5% risk", { quota: 100000, equity: 96000, daystart: 96000, side: -1, entry: 77872, stop: 77872 * 1.003 }],
  ["F6: long, 1% stop", { stop: 59400 }],
  ["F6: short, 1% stop", { side: -1, stop: 60600 }],
  ["F6: long, 0.2% stop", { stop: 59880 }],
  ["F6: short, 0.2% stop", { side: -1, stop: 60120 }],
].map(([name, x]) => [name, Object.assign({}, BASE, x)]);

// the desk's figures and the MCP server's, from Python (the MCP SDK isn't needed to call the function: a stand-in for FastMCP)
const PY = `
import json, sys, types
sys.path.insert(0, "audit"); sys.path.insert(0, "mcp")
class _F:
    def __init__(self, *a, **k): pass
    def tool(self, *a, **k): return lambda f: f
    def resource(self, *a, **k): return lambda f: f
    def prompt(self, *a, **k): return lambda f: f
    def run(self, *a, **k): pass
m = types.ModuleType("mcp"); s = types.ModuleType("mcp.server"); f = types.ModuleType("mcp.server.fastmcp"); f.FastMCP = _F
sys.modules.update({"mcp": m, "mcp.server": s, "mcp.server.fastmcp": f})
import model as M, server as S
out = []
for x in json.loads(sys.argv[1]):
    d = M.model("bitfunded", "1step", x)
    t = S.size_trade(quota=x["quota"], equity=x["equity"], day_start_balance=x["daystart"], side="long" if x["side"] > 0 else "short",
                     entry=x["entry"], stop=x["stop"], target_r=x["targetR"], risk_pct_of_balance=x["riskPct"], leverage=x["lev"],
                     profile="1step", margin_mode=x["mode"])
    q = t["quantity"]
    out.append({"desk": {"quantity": d["qty"], "notional": d["notional"], "loss": d["loss"], "left": d["left"]},
                "mcp": {"quantity": q, "notional": t["notional"], "loss": q * abs(x["entry"] - x["stop"]) + 0.0004 * q * (x["entry"] + x["stop"]),
                        "left": t["losses_remaining"], "notes": t["notes"]}})
print(json.dumps(out))
`;
const py = JSON.parse(execFileSync("python3", ["-c", PY, JSON.stringify(CASES.map(([, x]) => x))], { cwd: ROOT, encoding: "utf8" }));

const r6 = (v) => Math.round(v * 1e6) / 1e6, c2 = (v) => Math.round(v * 100) / 100;
CASES.forEach(([name, x], i) => {
  const a = { firm: "bitfunded", product: "1step", quota: x.quota, equity: x.equity, day_start: x.daystart, side: x.side > 0 ? "long" : "short",
              entry: x.entry, stop: x.stop, risk_pct: x.riskPct, budget_cap_pct: x.capPct, leverage: x.lev, margin_mode: x.mode, target_r: x.targetR };
  const live = RC("size_trade", a, "live"), cand = RC("size_trade", a, "candidate");
  const lossOf = (r) => r.quantity * Math.abs(x.entry - x.stop) + 0.0004 * r.quantity * (x.entry + x.stop);
  const risk = cand.risk;
  // trade_math's position_size on the same risk, both variants
  const pm = { calc: "position_size", risk, entry: x.entry, stop: x.stop, firm: "bitfunded", product: "1step" };
  const tmL = RC("trade_math", pm, "live").result, tmC = RC("trade_math", pm, "candidate").result;
  const rows = {
    "live size_trade": [live.quantity, live.notional, c2(lossOf(live))],
    "candidate size_trade": [cand.quantity, cand.notional, cand.loss_at_stop],
    "live trade_math": [tmL.quantity, tmL.notional, c2(tmL.quantity * Math.abs(x.entry - x.stop) + 0.0004 * tmL.quantity * (x.entry + x.stop))],
    "candidate trade_math": [tmC.quantity, tmC.notional, tmC.loss_at_stop],
    "the desk (audit/model.py)": [r6(py[i].desk.quantity), c2(py[i].desk.notional), c2(py[i].desk.loss)],
    "the MCP server": [r6(py[i].mcp.quantity), py[i].mcp.notional, c2(py[i].mcp.loss)],
  };
  const ref = rows["the desk (audit/model.py)"];
  ok(`${name}: quantity ${ref[0]}, notional ${ref[1]}, loss at the stop ${ref[2]} = the risk, in all six`,
     Object.values(rows).every((v) => v[0] === ref[0] && v[1] === ref[1] && v[2] === ref[2]) && ref[2] === c2(risk), rows);
  // losses left (the owner, 2026-10-08): live, candidate, the desk and the MCP server count the same losses, this trade
  // included, and no note says "N more losses" (one too many after this trade)
  const left = { live: live.losses_remaining, candidate: cand.losses_remaining, desk: py[i].desk.left, mcp: py[i].mcp.left };
  const reach = left.desk + 1, sfx = reach % 100 >= 11 && reach % 100 <= 13 ? "th" : ["th", "st", "nd", "rd"][reach % 10] || "th";
  const fitRx = new RegExp(`^${left.desk} loss(es)? at this size fit, this one included; the ${reach}${sfx} reaches the `);
  ok(`${name}: ${left.desk} losses left in all four, the ${reach}${sfx} named as the one that reaches the limit, never "more losses"`,
     Object.values(left).every((v) => v === left.desk) && live.loss_that_reaches_limit === reach && cand.loss_that_reaches_limit === reach
     && [live.notes, cand.notes, py[i].mcp.notes].every((ns) => ns.some((t) => fitRx.test(t)) && !ns.some((t) => /\bmore losses\b/.test(t))),
     { left, live: live.notes, mcp: py[i].mcp.notes });
});
// p-size's own figures, as run 20's read and the desk give them (the live baseline gave 1.622095 before 2026-10-07)
const ps = RC("size_trade", { firm: "bitfunded", product: "1step", quota: 100000, equity: 96000, day_start: 96000, side: "short", entry: 77872, stop_pct: 0.3, risk_pct: 0.5 }, "live");
ok("live p-size: 1.621583, $126,275.91, margin $25,255.18, fees $101.17 (21.08%), cross liquidation 75.15%",
   ps.quantity === 1.621583 && ps.notional === 126275.91 && ps.margin === 25255.18 && ps.fees === 101.17 && ps.fee_share_of_risk_pct === 21.08
   && ps.circuit_breakers.find((b) => /liquidation/.test(b.event)).adverse_move_pct === 75.15
   && ps.working.find((w) => w.step === "fee per unit").formula === "(entry + stop) × 0.04%", ps);
// the MCP server's two sizing tools on a balance that can't be right (2026-12-29): an error that names the field, no figure beside
// it, as ask troid's tools answer (web/test_assistant.js). These are the values the SDK lets through to the functions; it refuses
// "102,000", a blank and a field left out itself. Until then a day start of 0 gave a daily floor of -$4,000
{ const got = JSON.parse(execFileSync("python3", ["-c", PY.slice(0, PY.indexOf("out = []")) + `
good, trade = {"quota": 100000.0, "equity": 96000.0, "day_start_balance": 96000.0}, {"side": "long", "entry": 60000.0, "stop": 59400.0, "target_r": 2.0}
def both(profile, **a):
    a = {**good, **a, "profile": profile}
    return [S.check_budget(**a), S.size_trade(**a, **trade)]
bad = {"0": 0.0, "-5": -5.0, "-102000.55": -102000.55, "nan": float("nan"), "inf": float("inf")}
wrong = [[p, k, shown, r] for p in S.PROFILES for k in good for shown, v in bad.items() for r in both(p, **{k: v})
         if r != {"error": f"{k} must be a number above zero (got {shown})"}]
print(json.dumps({"wrong": [repr(w)[:300] for w in wrong], "two": both("1step", quota=0.0, day_start_balance=-5.0), "unknown": both("ftmo", quota=0.0), "good": both("1step")}))
`], { cwd: ROOT, encoding: "utf8" }));
  ok("the MCP server: a balance of 0, below zero, NaN or infinity is an error that names the field, in both tools and every profile", !got.wrong.length, got.wrong);
  ok("the MCP server: two bad balances are both named, and an unknown profile is still the first thing said",
     got.two.every((r) => r.error === "quota must be a number above zero (got 0); day_start_balance must be a number above zero (got -5)") && got.unknown.every((r) => /^unknown profile/.test(r.error)), got);
  ok("the MCP server: $100,000 1-Step at $96,000 as before: daily floor $92,000, $2,000 of room, max drawdown first", got.good.every((r) => r.daily_floor === 92000 && r.daily_budget === 4000
     && r.effective_budget === 2000 && r.binding === "max drawdown") && got.good[1].verdict === "OK", got.good); }
// no live text left with the old convention
const src = require("fs").readFileSync(path.join(__dirname, "api", "troid.js"), "utf8"), TR = require("fs").readFileSync(path.join(ROOT, "TROID.md"), "utf8");
ok("no entry × fee × 2 left in ask troid's tools or the live TROID.md", !/entry × \$\{p\.fee\}% × 2|"entry × " \+ fee \+ "% × 2|entry \* fee \* 2|entry \* \(fee \|\| 0\) \/ 100 \* 2|entry × fee × 2|round-trip fee/.test(src)
   && /fee_unit   = fee_per_side × \(entry \+ stop\)/.test(TR) && !/entry × fee_per_side × 2/.test(TR));

// --- isolated margin: the note names what comes next past the stop, by the order audit/model.py works out. Until 2026-12-28
// all three said the exchange liquidates "before the floor", also where the daily limit comes first and fails the account; at
// 1×, where a long has no liquidation above zero, ask troid said only that and the other two said nothing.
// next: "daily" or "floor", that limit; "liq", the exchange, for the position's own margin; "all", the exchange, whose margin
// is a loss that reaches the limit by itself; "far", nothing above zero for a long, the exchange for a short
const AT95 = { equity: 95000, daystart: 95000 };
const ISO = [[1.5, "daily", {}], [2, "daily", {}], [3.9, "liq", {}], [1.5, "floor", { equity: 96000, daystart: 96000 }], [5, "floor", AT95], [8, "liq", AT95],
  [2.4, "all", {}], [6.85, "all", AT95], [1.5, "daily", { lev: 1 }], [15, "far", { lev: 1 }]]
  .flatMap(([pct, next, x]) => [1, -1].map((side) => [pct, next, Object.assign({}, BASE, { side, entry: 100, stop: 100 * (1 - side * pct / 100), mode: "isolated" }, x)]));
const EN = JSON.parse(require("fs").readFileSync(path.join(__dirname, "i18n", "en.json"), "utf8"));
// the desk's own sentence, from en.json, with these figures in it, its apostrophe written as ask troid writes it
const desk = (k, v) => EN["index.js." + k].replace(/\{(\w+)\}/g, (_, x) => v[x]).replace(/’/g, "'");
const PY2 = PY.slice(0, PY.indexOf("out = []")) + `
sys.path.insert(0, ".claude/skills/prop-trading-desk/scripts")
import risk as R, run as A
L = A.Lang("en")
cfg = json.load(open(".claude/skills/prop-trading-desk/config.example.json"))
cfg["rules"]["margin_mode"] = "isolated"
def skill(x, qty, notional, stop=None):
    cfg["account"].update(initial_balance=x["quota"], current_balance=x["equity"], current_equity=x["equity"], day_start_balance=x["daystart"])
    return R.circuit_breakers(cfg, x["side"], x["entry"], stop or x["stop"], qty, x["equity"], notional, x["lev"])["warnings"]
def audit(x, d, notes):
    """What the calculator audit's comparison says of a desk that shows these isolated notes on this trade."""
    got = {"text": "", "v": d["v"], "rows": [], "notes": notes, "want_firm": "bitfunded", "want_product": "1step", "x": x}
    return [w for w, _, _ in A.compare(d, got, L) if w.startswith("note: n_isolated")]
out, asked = [], json.loads(sys.argv[1])
for x in asked["trades"]:
    d = M.model("bitfunded", "1step", x)
    t = S.size_trade(quota=x["quota"], equity=x["equity"], day_start_balance=x["daystart"], side="long" if x["side"] > 0 else "short",
                     entry=x["entry"], stop=x["stop"], target_r=x["targetR"], risk_pct_of_balance=x["riskPct"], leverage=x["lev"],
                     profile="1step", margin_mode=x["mode"])
    at = {"stop": d["dist"] / x["entry"] * 100, "daily": d["ddist"], "floor": d["fdist"], "liq": 1e9 if d["liq_none"] else d["liq"]}
    out.append({"order": sorted(at, key=at.get), "at": at, "margin": d["margin"], "eff": d["eff"], "mcp": [n for n in t["notes"] if "margin:" in n],
                "skill": skill(x, d["qty"], d["notional"])})
x = dict(asked["trades"][0], stop=97)          # $200,000 of notional: the daily limit, 2% away, is inside a 3% stop
last = {"mcp": S._breakers("isolated", 1, 100, 97, 100000, 200000, 5, 4000, 6000)["warnings"], "skill": skill(x, 2000, 200000),
        "cross": S.explain_rule("cross")}
for i, notes in asked["audit"]:
    out[i].setdefault("audit", []).append(audit(asked["trades"][i], M.model("bitfunded", "1step", asked["trades"][i]), notes))
print(json.dumps(out + [last]))
`;
const run2 = (audit) => JSON.parse(execFileSync("python3", ["-c", PY2, JSON.stringify({ trades: ISO.map(([, , x]) => x), audit })], { cwd: ROOT, encoding: "utf8" }));
const iso = run2([]), d2 = (v) => v.toFixed(2), usd2 = (v) => "$" + v.toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const DESK = [];                                                              // each trade's five sentences: the right one, each other, each other beside it
ISO.forEach(([pct, next, x], i) => {
  const { order, at, margin, eff, mcp, skill } = iso[i], side = x.side > 0 ? "long" : "short", liq = at.liq;
  const ask = ["live", "candidate"].map((v) => RC("size_trade", { firm: "bitfunded", product: "1step", quota: x.quota, equity: x.equity, day_start: x.daystart, side, entry: x.entry,
    stop: x.stop, risk_pct: x.riskPct, leverage: x.lev, margin_mode: "isolated" }, v).notes.filter((n) => /^isolated/.test(n)));
  // a 15% stop is $3,317 of notional: a long's daily limit sits 120% below entry, so nothing is reached above zero; a
  // short's price can rise that far, and the exchange (99%) comes before it
  const none = liq === 1e9, nxt = next !== "far" ? next : side === "short" ? "liq" : null, lim = at.daily <= at.floor ? "daily" : "floor";
  const [ours, theirs] = { daily: ["daily limit", "daily loss limit"], floor: ["max-loss floor", "max loss floor"] }[lim];
  const l1 = liq.toFixed(1), say = {
    liq: [`isolated: exchange liquidates at ${l1}% for the position's own margin, before the floor`,
       `Isolated margin: the exchange liquidates this position at ${l1}% adverse for its own margin, before the firm's daily limit and floor.`,
       `Isolated margin: the exchange would liquidate this position at ${l1}% adverse for its own $${Math.round(margin).toLocaleString("en-US")} margin, before the firm's daily limit and floor. A runaway costs the margin, not the account.`],
    all: [`isolated: exchange liquidates at ${l1}% for the position's own margin, and that loss reaches the ${ours}: the account fails too`,
       `Isolated margin: the exchange liquidates this position at ${l1}% adverse for its own margin, ${usd2(margin)}, and that loss reaches the ${theirs}: the account fails too.`,
       `Isolated margin: the exchange would liquidate this position at ${l1}% adverse for its own $${Math.round(margin).toLocaleString("en-US")} margin, and that loss reaches the ${theirs}. A runaway costs the account, not only the margin.`],
    limit: [`isolated: past your stop, the ${ours} comes next, at ${d2(at[lim])}%; it fails the account before the exchange would liquidate at ${d2(liq)}%`,
       `Isolated margin: past your stop, the ${theirs} comes next, at ${d2(at[lim])}% adverse, and fails the account. The exchange would liquidate this position later, at ${d2(liq)}%.`],
    none: [`isolated at ${x.lev}×: no liquidation above zero — the position's own margin covers a fall to zero`],
    none_limit: [`isolated at ${x.lev}×: no liquidation above zero — past your stop, the ${ours} comes next, at ${d2(at[lim])}%, and fails the account`,
       `Isolated margin: past your stop, the ${theirs} comes next, at ${d2(at[lim])}% adverse, and fails the account. At ${x.lev}x the exchange has no liquidation price above zero.`] };
  const kind = nxt === null ? "none" : nxt === "liq" || nxt === "all" ? nxt : none ? "none_limit" : "limit", want = say[kind];
  if (/^(limit|none_limit)$/.test(kind)) want[2] = want[1] + " A runaway costs the account, not only the margin.";
  ok(`isolated ${side} at ${x.lev}×, ${pct}% stop${x.equity < 100000 ? ", equity $" + x.equity.toLocaleString("en-US") : ""}: ask troid, the MCP server and the skill's script `
     + ({ none: "name nothing past the stop: no limit is reached above zero", liq: "name the exchange next", all: `name the exchange next, and that its margin reaches the ${ours}` }[kind] || `name the ${ours} next`),
     order[0] === "stop" && (nxt === null ? at.daily >= 100 && at.floor >= 100 && none : order[1] === (nxt === "all" ? "liq" : nxt)) && (kind !== "liq" || margin < eff) && (kind !== "all" || margin >= eff)
     && ask.every((ns) => ns.length === 1 && ns[0] === want[0]) && (nxt === null ? !mcp.length && !skill.length : mcp.length === 1 && mcp[0] === want[1] && skill.length === 1 && skill[0] === want[2]),
     { order, at, margin, want, ask, mcp, skill });
  // the desk's five sentences for this trade, from en.json: the one it shows says what ask troid says, word for word
  const v = { pct: l1, what: ours, lev: x.lev, liq: d2(liq) }, words = { liq: desk("n_isolated", v), all: desk("n_isolated_margin", v),
    limit: desk("n_isolated_limit", { ...v, pct: d2(at[lim]) }), none: desk("n_isolated_none", v), none_limit: desk("n_isolated_none_limit", { ...v, pct: d2(at[lim]) }) };
  ok(`  the desk's words for it are ask troid's`, words[kind] === want[0], { desk: words[kind], ask: want[0] });
  const real = (t) => t.replace("'", "’");
  DESK.push([i, [real(words[kind])]], ...Object.keys(words).filter((k) => k !== kind).flatMap((k) => [[i, [real(words[k])]], [i, [real(words[kind]), real(words[k])]]]));
});
// and the calculator audit's comparison (audit/run.py) accepts that sentence alone: each of the other four, or a second one beside
// it, is a mismatch
{ const verdicts = run2(DESK).slice(0, ISO.length).map((r) => r.audit);
  ok("the audit accepts the right isolated note on every trade, and refuses each other one and a second one",
     verdicts.every((v) => v.length === 9 && !v[0].length && v.slice(1).every((w) => w.length)), verdicts.map((v, i) => [ISO[i][0], ISO[i][1], v.map((w) => w.length)])); }
{ const { mcp, skill, cross } = iso[ISO.length];
  ok("isolated, the daily limit inside the stop: the DANGER line alone, in both", [mcp, skill].every((w) => w.length === 1 && /^DANGER: daily loss limit binds at 2\.00% adverse/.test(w[0])), { mcp, skill });
  ok("the MCP server's explanation of cross margin says when isolated margin saves the account, not that it always does",
     /Under isolated, the exchange would liquidate at ~20% for the position's own margin, and the account survives only if that comes before the daily limit and the floor, and takes less than either has left/.test(JSON.stringify(cross)), cross); }
// ask troid where the desk and the script have no case above: the DANGER line alone; a trailing floor by its own name; two figures
// that round alike told apart; a floor whose type is pending, placed at its loosest reading (until 2026-12-29 it had no place in the order)
{ const T = (x) => RC("size_trade", { quota: 100000, equity: 100000, day_start: 100000, side: "long", entry: 60000, risk_pct: 0.5, leverage: 5, margin_mode: "isolated", ...x }, "live").notes.filter((n) => /^isolated|^DANGER/.test(n));
  const eq = (name, x, want) => ok(name, JSON.stringify(T(x)) === JSON.stringify([want]), T(x));
  eq("ask troid, isolated at 100× with a 1.5% stop: the DANGER line alone", { firm: "crypto_fund_trader", product: "1phase", high_water_mark: 100000, stop: 59100, leverage: 100 }, "DANGER — exchange liquidation (isolated) binds at 0.50% adverse, inside your stop");
  eq("ask troid, BrightFunded's 1-Step at $95,500: the trailing floor by its name", { firm: "brightfunded", product: "1step", equity: 95500, day_start: 95500, high_at_rollover: 95500, high_water_mark: 100000, stop: 59100 },
     "isolated: past your stop, the trailing floor comes next, at 4.71%; it fails the account before the exchange would liquidate at 19.60%");
  eq("ask troid, a limit and a liquidation both 4.52% to two decimals: written to three", { firm: "crypto_fund_trader", product: "1phase", high_water_mark: 100000, stop: 59700, leverage: 20 },
     "isolated: past your stop, the daily limit comes next, at 4.519%; it fails the account before the exchange would liquidate at 4.523%");
  const cft = { firm: "crypto_fund_trader", product: "instant", quota: 10000, equity: 10000, day_start: 10000 }, loosest = "; the max-loss floor, whose drawdown type is pending for this firm, is placed at its loosest reading: a trailing floor can be nearer";
  eq("ask troid, Crypto Fund Trader's Instant at $9,500, a 1.5% stop: the max-loss floor, $100 away at its loosest reading", { ...cft, equity: 9500, day_start: 9500, stop: 59100 },
     "isolated: past your stop, the max-loss floor comes next, at 4.47%; it fails the account before the exchange would liquidate at 19.60%" + loosest);
  eq("ask troid, the same at $10,000: the daily limit, and a trailing floor can come first", { ...cft, stop: 59100 },
     "isolated: past your stop, the daily limit comes next, at 12.52%; it fails the account before the exchange would liquidate at 19.60%" + loosest + " and come first");
  eq("ask troid, the same, a 3.9% stop: the exchange, before a floor that is in the order now", { ...cft, stop: 57660 }, "isolated: exchange liquidates at 19.6% for the position's own margin, before the floor" + loosest + " and come first"); }
// --- every product's floors, room, verdict and size are the audit model's, which audit/run.py holds the desk to: accounts above and
// below the quota, each high left out, too low, at its bound and above it. Two of the model's rules (F3, a drawdown type that isn't
// recorded; F4, a high given too low) had reached the desk on 2026-09-29 and ask troid only on 2026-12-29
{ const TRADE = { side: "long", entry: 60000, stop: 58800, risk_pct: 0.5, leverage: 5, margin_mode: "cross" }, ACCOUNTS = [];
  for (const equity of [93000, 94500, 97500, 103000, 107000]) for (const day_start of [94000, 100000, 104500])
    for (const [high_water_mark, high_at_rollover] of [[], [92000, 92000], [Math.max(100000, equity), day_start], [108000, 109000]]) ACCOUNTS.push({ quota: 100000, equity, day_start, high_water_mark, high_at_rollover });
  const PY4 = PY.slice(0, PY.indexOf("out = []")) + `
T = dict(side=1, entry=60000, stop=58800, targetR=2, riskPct=0.5, capPct=35, lev=5, mode="cross")
def desk(f, p, a):
    d = M.model(f, p, dict(T, **a.get("x", {}), quota=a["quota"], equity=a["equity"], daystart=a["day_start"], hwm=a.get("high_water_mark", ""), hirollover=a.get("high_at_rollover", "")))
    return {k: d.get(k) for k in ("v", "dF", "ddF", "dB", "ddB", "eff", "qty", "loss", "left", "dd_loosest", "hwm_raised", "hi_raised", "margin", "used", "ddist", "ddist_none", "fdist", "fdist_none")}
print(json.dumps([[f, p, M.rules(f, p), [desk(f, p, a) for a in json.loads(sys.argv[1])]] for f, p in M.offered()]))
`;
  const ask = (accounts) => JSON.parse(execFileSync("python3", ["-c", PY4, JSON.stringify(accounts)], { cwd: ROOT, encoding: "utf8", maxBuffer: 1 << 26 }));
  const model = ask(ACCOUNTS), off = [], met = { v: {}, loosest: 0, hwm: 0, hi: 0 };
  const near = (a, b, t) => (a == null || b == null ? a == b : Math.abs(a - b) < t);
  for (const [firm, product, rule, want] of model) want.forEach((d, i) => {
    const a = { firm, product, ...ACCOUNTS[i] }, b = RC("check_budget", a, "live"), t = RC("size_trade", { ...a, ...TRADE }, "live");
    // the model marks a raised high on any product; it is said where the product's floor is measured from it
    const says = { "high-water mark raised": rule.dd === "trailing" && !!d.hwm_raised, "high at rollover raised": rule.basis === "max_balance_equity" && !!d.hi_raised, "drawdown type pending — sized against the loosest": !!d.dd_loosest };
    met.v[d.v] = (met.v[d.v] || 0) + 1; met.hwm += says["high-water mark raised"]; met.hi += says["high at rollover raised"]; met.loosest += !!d.dd_loosest;
    if (!([b, t].every((r) => near(r.daily_floor, d.dF, 0.006) && near(r.dd_floor, d.ddF, 0.006) && near(r.effective_budget, d.eff, 0.006) && r.binding === (d.dB <= d.ddB ? "daily loss limit" : "max drawdown")
      && Object.entries(says).every(([w, yes]) => r.notes.filter((x) => x.startsWith(w)).length === +yes)) && t.verdict === d.v && near(t.quantity, d.qty, 1e-6) && near(t.risk, d.loss, 0.006) && near(t.losses_remaining, d.left, 0.5))) off.push([a, d, b, t.verdict, t.quantity]);
  });
  ok(`ask troid's floors, room, verdict and size are the audit model's on each of the ${model.length} products, ${ACCOUNTS.length} accounts each, and it says so where a high was raised or the loosest reading used`,
     !off.length && model.length >= 16 && ["OK", "REDUCE", "BLOCK"].every((v) => met.v[v] > 50) && met.loosest === ACCOUNTS.length * model.filter(([, , rule]) => rule.dd == null).length && met.hwm > 20 && met.hi > 50, off.length ? [off.length, off[0]] : met);
  // and on balances with cents in them, where a daily limit that is a share of the day start (Crypto Fund Trader's) leaves a room that
  // isn't a whole number of cents: each figure size_trade works out from the room is the model's own, to the last place it shows.
  // Until 2026-12-29 it worked from the room to the cent, and counted a loss too many or cut a trade the desk doesn't
  const c2 = (x) => Math.round(x * 100) / 100, CENTS = [], apart = [], seen = { v: {}, fractions: 0, whole: 0 };
  for (const quota of [2500, 10000, 50000]) for (const [start, lost] of [[1.127368, 0], [1.04612, 0], [1.012017, 0], [0.988404, 0], [1.119576, 0.013172], [1.045672, 0.034444], [0.997128, 0.021336], [1.08262, 0.043304]])
    for (const [risk_pct, budget_cap_pct, leverage, margin_mode] of [[0.5, 60, 1, "cross"], [1, 25, 5, "isolated"], [1, 20, 5, "cross"], [2, 35, 2, "isolated"]]) { const day_start = c2(quota * start);
      CENTS.push({ quota, equity: c2(quota * (start - lost)), day_start, high_water_mark: day_start, high_at_rollover: day_start, trade: { ...TRADE, risk_pct, budget_cap_pct, leverage, margin_mode }, x: { riskPct: risk_pct, capPct: budget_cap_pct, lev: leverage, mode: margin_mode } }); }
  const shown = (got, want, places) => (want == null ? got == null : Math.abs(got - want) <= 0.5 * 10 ** -places + 1e-9);
  for (const [firm, product, , want] of ask(CENTS)) want.forEach((d, i) => { const { trade, x, ...account } = CENTS[i], t = RC("size_trade", { firm, product, ...account, ...trade }, "live"), sized = d.v !== "BLOCK";
    const to = (e) => ((t.circuit_breakers || []).find((c) => e.test(c.event)) || {}).adverse_move_pct;
    seen.v[d.v] = (seen.v[d.v] || 0) + 1; seen[Math.abs(d.eff - c2(d.eff)) > 1e-6 ? "fractions" : "whole"]++;
    const wrong = [["verdict", t.verdict === d.v], ["room", shown(t.effective_budget, d.eff, 2)], ["risk", shown(t.risk, d.loss, 2)], ["quantity", shown(t.quantity, d.qty, 6)], ["margin", shown(t.margin, d.margin, 2)], ["share of the budget", shown(t.consumes_pct_of_budget, d.used, 2)],
      ["losses left", !sized || t.losses_remaining === d.left], ["daily distance", !sized || d.ddist_none || shown(to(/^daily limit$/), d.ddist, 2)], ["floor distance", !sized || d.fdist_none || shown(to(/floor$/), d.fdist, 2)], ["cut", !sized || (d.v === "REDUCE") === t.notes.some((n) => /^cut from/.test(n))]].filter(([, right]) => !right).map(([what]) => what);
    if (wrong.length) apart.push([firm, product, CENTS[i], wrong, d, t.verdict, t.losses_remaining, t.quantity]); });
  ok(`  and sizes from the room itself: on ${CENTS.length} accounts and trades with cents in them, on each product, each figure is the model's to the last place shown`, !apart.length && seen.fractions > 150 && seen.whole > 500, apart.length ? [apart.length, apart[0]] : seen); }
// --- the margin rule: Bitfunded counts every open position together (the owner's card, 2026-12-28). ask troid's check and the
// MCP server's read the same plan the same way, both as the firm's page says (its steps are written out here, from Restricted
// Trading Practices s.2, not read from firms.json), and the server's rule sentences are firms.json's, word for word.
// OPEN: no margin steps recorded as the product's own, the Express's, a funded account's or Flex's (which no document gives one)
const PLANS = [], OWN = ["1step", "2step_s1", "2step_s2", "instant"], OPEN = ["flex_s1", "flex_s2", "express", "trader_1step", "trader_express", "trader_2step", "trader_flex"];
for (const p of [...OWN, ...OPEN]) for (const x of [[20, 4, 0], [20, 4, 80], [20, 4, 50], [20, 4, 20], [10, 3, 0], [30, 5, 0], [40, 2, 0], [30, 2, 0], [21.6666, 3, 0], [45, 3, 45], [70, 3, 0], [70, 1, 0], [70, 1, 10], [70, 3, 60],
  [50, 1, 0], [52, 1, 0], [55, 1, 0], [54.9, 1, 0], [60, 1, 0], [64.9998, 1, 0], [65, 1, 0], [74.9, 1, 0], [75, 1, 0], [89.9, 1, 0], [90, 1, 0], [95, 1, 0], [96, 1, 0], [20, 1, 0], [20, 4, 120], [0, 4, 0], [0, 1, 0], [0, 4, 80], [0, 4, 30], [0, 1, 70],
  // how many are open not given; one figure above half with several open; a total under one trade's margin
  [20, 0, 0], [60, 0, 0], [70, 0, 0], [20, 0, 80], [20, 0, 50], [0, 0, 70], [0, 0, 0], [60, 3, 0], [52, 2, 0], [60, 3, 60], [60, 1, 40], [20, 2, 40], [45, 3, 30],
  // a total under the one trade's own, whatever the count; the last step and past the whole account, where nothing is left to settle; one open and only its total; what
  // rounds onto a step or onto 100% told apart; a minus, which can't be read
  [60, 0, 20], [60, 1, 20], [60, 3, 20], [70, 2, 0], [70, 3, 70], [70, 0, 60], [66, 5, 65], [97, 3, 0], [97, 3, 60], [120, 3, 0], [120, 3, 60], [120, 1, 0], [0, 1, 60], [60, 1, 60], [60, 3, 62], [100.004, 1, 0], [33.3334, 3, 0], [100 / 3, 3, 0], [12.125, 5, 0],
  [20, 4, -5], [0, 1, -5], [-5, 1, 0], [-5, 4, 30], [20, -1, 0], [20, -1, 80],
  // a total alone, or one above half with four open, is no single trade's majority; exactly on the last step; between two of the firm's ranges (65–74%, 75–89%), by a half or by a hair; a sum of
  // exactly 65 that floating point stores as 64.99999999999999
  [0, 0, 60], [20, 4, 60], [96, 3, 0], [74.5, 1, 0], [74.001, 1, 0], [10, 4, 0], [20, 3, 20], [30, 0, 20], [89.5, 0, 0], [37.25, 2, 0], [20, 4, 95.5], [64.5, 1, 0], [20, 4, 7.1 + 29.2 + 28.4 + 0.3]]) PLANS.push([p, ...x]);
const STEPS = { two: [[96, 70], [90, 65], [75, 60], [65, 50]], instant: [[96, 70], [90, 65], [75, 60], [65, 55], [55, 50]] };
const PY3 = PY.slice(0, PY.indexOf("out = []")) + `
plans, topics, given = json.loads(sys.argv[1]), json.loads(sys.argv[2]), json.load(sys.stdin)
num = lambda v: float(v) if v in ("nan", "inf", "-inf") else v      # what mcp 2.x lets through as a number, and JSON can't write
size = lambda p, e, stop, risk, lev, side="short", entry=77872: S.size_trade(100000, e, e, side, entry, stop, risk_pct_of_balance=risk, leverage=lev, profile=p)
aim = lambda t: [t["target"], t["rr"], [n for n in t["notes"] if "target" in n]]
print(json.dumps({"plans": [S.check_compliance(profile=p, margin_pct_of_capital=m, open_trades=o, total_margin_pct_of_capital=t) for p, m, o, t in plans],
                  "topics": {t: S.explain_rule(t) for t in topics}, "rules": S.FIRM_RULES, "modes": {t: S.explain_rule(t)["explanation"] for t in ("leverage", "cross")},
                  "sized": [size(p, e, 77872 * (1 + s / 100), 0.5, l) for p, e, s, l in json.loads(sys.argv[3])],
                  "margins": [size(p, e, stop, risk, l, side, entry) for p, e, stop, risk, l, side, entry in json.loads(sys.argv[4])],
                  "on_step": [S.size_trade(e, e, e, side, entry, stop, risk_pct_of_balance=risk, leverage=l, profile=p) for p, e, stop, risk, l, side, entry in json.loads(sys.argv[5])],
                  "edge": size("1step", 100000, 98, 1.35148, 1, "long", 100), "odd": [S.check_compliance(profile=p, margin_pct_of_capital=60) for p in ("1-Step", "Instant")], "bare": S.check_compliance(profile="1step", margin_pct_of_capital=20),
                  "past": S.check_compliance(profile="1step", symbol="BTCUSDT", open_trades=6, hold_days=10.004), "vague": S.check_compliance(profile="1step", margin_pct_of_capital=float("nan"), open_trades=1),
                  "ten": S.check_compliance(profile="1step", symbol="BTCUSDT", hold_days=10, open_trades=1, margin_pct_of_capital=20),
                  "lost": [S.check_compliance(**{"profile": "1step", **x}) for x in (dict(margin_pct_of_capital=20, open_trades=1, total_margin_pct_of_capital=float("nan")), dict(hold_days=float("nan")), dict(hold_days=float("inf")),
                           dict(closed_trades_this_stage=-1), dict(accounts_at_this_level=-1), dict(open_trades=-2), dict(margin_pct_of_capital=float("nan"), open_trades=4, total_margin_pct_of_capital=-1), dict(open_trades=10 ** 400), dict(profile="instant", accounts_at_this_level=10 ** 400))],
                  "cut": S.size_trade(100000, 100000, 100000, "long", 100, 99.4, risk_pct_of_balance=3, leverage=2, profile="1step"),
                  "table": [S.check_compliance(**x) for x in json.loads(sys.argv[6])], "tiers": [S._asset_tier(x) for x in given["names"]], "classed": [S.asset_class(x) for x in given["classed"]],
                  "lists": {k: sorted(getattr(S, k)) if isinstance(getattr(S, k), set) else list(getattr(S, k)) for k in given["lists"]}, "gaps": [S.check_compliance(**x) for x in given["gaps"]],
                  "trades": [S.size_trade(**{k: num(v) for k, v in x.items()}) for x in given["trades"]], "costs": [S.asset_cost(**{k: num(v) for k, v in x.items()}) for x in given["costs"]],
                  "aimed": [aim(S.size_trade(100000, 100000, 100000, side, e, stop, target_r=r)) for side, e, stop, r, *_ in given["aimed"]],
                  "own": [aim(S.size_trade(100000, 100000, 100000, side, e, stop, target=t)) for side, e, stop, t in given["own"]],
                  "aimless": [aim(S.size_trade(100000, 100000, 100000, side, 60000, stop)) for side, stop in (("long", 59000), ("short", 61000))],
                  "each": [[p, m, *(aim(S.size_trade(100000, 100000, 100000, side, e, stop, target_r=2, profile=p, margin_mode=m)) for side, e, stop in (("long", 0.0821, 0.0815), ("short", 0.5, 0.9)))]
                           for p in S.PROFILES for m in ("cross", "isolated")],
                  "docs": [S.explain_rule.__doc__, S.check_compliance.__doc__]}))
`;
const FJ = JSON.parse(require("fs").readFileSync(path.join(ROOT, "firms.json"), "utf8")).bitfunded;
const TOPIC5 = { concentration: ["concentration_limit"], payouts: ["payouts_note", "payout_review"], kyc: ["kyc"], earlier_challenges: ["earlier_challenges"], funded_stage: ["trader_stage_rule", "payout_review"], restricted_practices: ["prohibited_strategies"] };
// 0.5% of $100,000 on a 0.12% stop: $249,000 of notional, 50% margin at 5×; 0.105% is 54%, 0.1% is 56%
const SIZED = [["1step", 100000, 0.1, 5], ["instant", 100000, 0.1, 5], ["1step", 100000, 0.05, 5], ["instant", 100000, 0.2, 5], ...OPEN.map((p) => [p, 100000, 0.05, 5])];
// [product, equity, stop, risk %, leverage, side, entry]: the owner's two trades of 2026-12-29, then a grid on the products with steps
const MARGINS = [["1step", 100000, 99.4, 0.5, 1, "long", 100], ["instant", 100000, 99.25, 1, 2, "long", 100]];
for (const p of OWN) for (const e of [100000, 96500]) for (const s of [0.1, 0.2, 0.35, 0.6, 0.75, 1, 2.4]) for (const l of [1, 2, 3, 5]) for (const side of ["long", "short"])
  MARGINS.push([p, e, 77872 * (1 + (side === "long" ? -s : s) / 100), 0.5, l, side, 77872]);
// and trades whose margin is exactly the first step (65%, or 55% on Instant), the risk worked out from it and typed as a decimal: in floating
// point some come to 64.99999999999997, which the MCP server let through until 2026-12-29
const ON_STEP = []; for (const [p, step] of [["1step", 65], ["2step_s1", 65], ["instant", 55]]) for (const e of [5000, 10000, 25000, 50000, 100000]) for (const l of [1, 2, 3]) for (const [entry, stop] of [[1, 0.998], [100, 99.7], [0.25, 0.2495], [3000, 3006], [60000, 59820]])
  ON_STEP.push([p, e, stop, +(step * l / entry * (Math.abs(entry - stop) + 0.0004 * (entry + stop))).toFixed(9), l, stop < entry ? "long" : "short", entry]);
// the hold limit by asset class, at the limit and half a day over it; the closed trades a payout needs, one short and enough; accounts of one size; a strategy that isn't one's own:
// [plan, clear or not, what the finding says], from the firm's page as saved on 2026-12-28 (Restricted Trading Practices s.1, s.4; FAQ; Terms 9.1)
const asMcp = ({ product = "1step", ...x }) => ({ ...(product ? { profile: product } : {}), ...x });      // product: null is a plan that names none
const HOLDS = [["BTCUSDT", 10, "major"], ["ADAUSDT", 10, "major"], ["BINANCE:ETHUSDT", 10, "major"], ["LINKUSDT", 7, "minor"], ["XAUUSD", 5, "tradfi"], ["XAGUSD", 5, "tradfi"], ["TSLA", 5, "tradfi"]];
const TABLE = [...HOLDS.flatMap(([symbol, d, tier]) => [[{ symbol, hold_days: d }, true], [{ symbol, hold_days: d + 0.5 }, false, "breach", "RTP s.1", `Position held ${d + 0.5} days exceeds the ${d}-day maximum for ${tier} assets`, "Majors 10d, other crypto 7d, TradFi 5d."]]),
  [{ symbol: "BTCUSDT", hold_days: 10.000000001 }, true],
  ...[["1step", 2], ["2step_s1", 2], ["2step_s2", 2], ["express", 2], ["instant", 3]].flatMap(([product, need]) => [[{ product, closed_trades_this_stage: need }, true],
    [{ product, closed_trades_this_stage: need - 1 }, false, "warning", "RTP s.4", `${need - 1} closed trade${need === 2 ? "" : "s"} this stage; ${need} required (each open ≥ 10 min) before a payout request.`]]),
  // several challenges of one size are allowed; one funded account is, and Instant starts funded (until 2026-12-29 two challenges weren't clear)
  [{ accounts_at_this_level: 1 }, true], [{ product: "trader_1step", accounts_at_this_level: 1 }, true],
  // and the older Terms, which let one challenge of a size be, may still hold for one bought under them (firms.json, earlier_challenges)
  ...["1step", "2step_s1", "2step_s2", "express"].map((product) => [{ product, accounts_at_this_level: 2 }, true, "info", "FAQ; ToU 6.3; the older ToU 6(b)", "2 accounts of one size. Several challenges are allowed, but only one Trader Stage account per account size can be active at a time. The Terms before 8 December 2026 allowed one per size without written consent: for a challenge bought then, ask Bitfunded in writing, and keep to one until it answers."]),
  ...["instant", "trader_1step", "trader_express", "trader_2step"].map((product) => [{ product, accounts_at_this_level: 2 }, false, "warning", product === "instant" ? "FAQ; ToU 6.3, 7.2" : "FAQ; ToU 6.3",
    "2 accounts of one size. Several challenges are allowed, but only one Trader Stage account per account size can be active at a time." + (product === "instant" ? " An Instant Funding account starts in the Trader Stage." : "")]),
  // 0 closed trades is short of a payout too, as 1 is
  ...[["1step", 2], ["2step_s1", 2], ["express", 2], ["trader_1step", 2], ["instant", 3]].map(([product, need]) => [{ product, closed_trades_this_stage: 0 }, false, "warning", "RTP s.4", `0 closed trades this stage; ${need} required (each open ≥ 10 min) before a payout request.`]),
  [{ uses_third_party_strategy: true }, false, "breach", "ToU 9.1(c), 9.1(g)", "Bots (unless permitted in writing), purchased signals, third-party account management and pass-my-challenge services are prohibited. Using one on a challenge may void the account regardless of result."],
  [{ open_trades: 5, total_margin_pct_of_capital: 40 }, true], [{ open_trades: 6, total_margin_pct_of_capital: 40 }, false, "breach", "RTP s.3", "6 simultaneous trades exceeds the 5 cap."]];
// --- the owner's card of 2026-12-29: what an asset is, however its name is written; what a plan leaves out; and what a trade can't be sized from
const LISTS = handler._assetLists, TIERS = [["major", [...LISTS.MAJORS, ...LISTS.MAJOR_NAMES]], ["minor", LISTS.OTHER_CRYPTO], ["tradfi", [...LISTS.TRADFI, ...LISTS.FIAT]]];
const WRITTEN = {      // each of the ten and the traditional pairs that begins its line was read wrongly until that day, and so were SUI/USDT and 0G; the rest hold one way of writing a name each
  major: ["BTC/USDT", "BTC-USD", "BTC/USD", "BTC USDT", "$BTC", "ETH/USDT", "SOL/USDT", "BTCUSDT.P", "BTC-PERP", "BTCUSDC", "XBT", "Bitcoin", "Ethereum", "Solana", "DOGE/USDT", "BTC/USDT:USDT", "BTC-USDT-SWAP", "BTC_USDC-PERPETUAL", "PF_XBTUSD", "XBTUSDTM", "CME:BTC1!", "Bitcoin (BTC)",
    "BNB coin", "BNB Chain", "Binance Coin", "ETHBTC", "ETH/BTC", "KRW-BTC", "BTC/USDT:USDT-250328", "BTC-28MAR25", "BTC:USDT", "BTC:PERP", "KRAKEN:XBT/USD", "Ripple", "HYPE-USD", "Bitcoin / TetherUS", "SOL, XRP", "PERP_BTC_USDC", "BTC long", "Position: BTC", "Hyperliquid: BTC", "BTCUSDT", "BINANCE:BTCUSDT", "btcusdt", "ADA", "BTC ".repeat(25),
    "Tron", "Hyperliquid", "Zcash", "Dogecoin", "Cardano", "BTCUSDTSWAP", "BTCPERP", "BTC futures", "BTC future", "BTC perps", "BTC perpetuals", "BTC contract", "BTC CFD", "Ethereum network", "BTC-20250328", "BTC-28MAR2025", "BTCUSDT.P ", "XBTUSDCM", "XBTUSDM", "BTCFDUSD", "SOLBNB", "SOLETH", "BTC/BUSD", "BTC/DAI", "ＢＴＣ", "BTC (Major Crypto Assets)", "BTC vs USDT", "BTC+ETH", "SOL & XRP", "Bitcoin / U.S. Dollar", "Bitcoin / US Dollar", "BTCUSD.cash", "BTC/USDC USDT", "BTC-EUR-PERP",
    "BTC vs ETH", "SOL coins", "coin (BTC)", "COINBASE BTCUSD", "BTC/USDT (Coinbase)", "BTC-BUSD", "Binance / Bitcoin", "Binance, BTCUSDT", "coinbase-eth", "Binance coin USDT"],
  minor: ["SUI/USDT", "0G", "0GUSDT", "1000PEPEUSDT", "kPEPE", "1000SATSUSDT", "SHIB1000USDT", "1INCH", "Bitcoin Cash", "Bitcoin Cash (BCH)", "Ethereum Classic", "Wrapped Bitcoin", "SUIBTC", "SUI/BTC", "Shiba Inu", "NEAR Protocol", "Render token", "USDC/USDT", "USD Coin", "BITGET:SUIUSDT.P", "BITFINEX:AVAX:BTC", "AVAX:BTC", "Frax Shares", "The Graph", "SushiSwap", "ETHW", "LTC", "DASHUSDT", "LINKUSDT", "AVAX", "UNI", "1000000MOGUSDT", "10000PEPEUSDT", "1MPEPEUSDT", "AVAX crypto", "LINK (minor crypto)", "SUI (major)", "Doge Chain", "Bitcoin.cash", "USD Coin / TetherUS", "USD Coin / U.S. Dollar", "KuCoin Shares", "KuCoin Shares token", "NOT coin", "NOT/USDT", "NOT token", "USDC/EUR",
    "SUI vs BTC", "SUI vs. BTC", "SUI / BTC", "Chainlink / Bitcoin", "Litecoin vs Ethereum", "wrapped-bitcoin", "Bitcoin Cash vs BTC", "NOT token perp", "NOT tokens", "KuCoin Shares/USDT", "Binance Bitcoin Cash", "Binance USDC/USDT", "stETH", "HTX", "Binance Life", "ether.fi"],
  tradfi: ["Tesla", "MSFT", "Microsoft", "Apple", "EURUSD", "NAS100", "US500", "SPX500", "Oil", "USOIL", "WTI", "COIN", "COINUSDT", "NASDAQ:TSLA", "AMEX:BTC", "META stock", "Tesla, Inc.", "S&P 500", "Dow Jones", "Natural Gas", "WTI crude oil", "USD/JPY", "USDJPY", "EUR/USDT", "OANDA:XAUUSD", "Gold (XAU/USD)", "Gold spot", "Stock: DASH", "DASH shares", "Nike, Inc.", "Coinbase", "NVDA", "NVIDIA", "AMZN", "GOOGL", "Nvidia shares", "Ford stocks", "Ford equity", "XLK ETF", "Ford Corp", "Shell plc", "Procter & Gamble stock", "K+S stock", "TSLA stock & BTC", "NYSE:F", "LSE:SHEL", "TVC:GOLD", "GBPUSD", "CHF/AUD", "AUDCAD", "Gold CFD", "Gold vs US Dollar", "XAU/USD, Gold vs US Dollar",
    "NAS100 index", "US 500 index", "US 30", "US-30", "Gold / U.S. Dollar", "EUR/U.S. Dollar", "coin/usdt", "Coin-USD", "OANDA:WTICOUSD", "XAU (Traditional Trading Pairs)", "US30.cash",
    "KuCoin stock", "KuCoin stock token", "COINBASE-28MAR25", "Coinbase.cash", "XAU (TradFi)", "Kraken EUR/USD", "Kraken gold", "XAU", "XAGUSD", "XAUUSDT", "TSLA"],
  // a coin, by the trader's own word for it, that nothing names: a coin's two limits, and never the traditional one
  crypto: ["OGN coin", "OGN token", "$OGN Coin", "META token", "PERP token", "crypto", "a coin", "meme coin", "altcoins", "coins", "altcoin vs BTC", "altcoin/BTC", "crypto / Ethereum", "BNB Chain coin", "tBTCUSD", "tBTC/USDT", "BTCBUSD", "Binance Bitcoin", "Binance Bitcoin USDT", "the Ripple USD", "minor coin (BNB chain)"],
  // on no list, or two kinds at once: named as not checked, never given a limit by a guess
  null: ["", " ", "META", "SPX", "SPXUSDT", "GAS", "CORN", "PAXG", "XAUTUSDT", "Tether Gold", "XYZ", "USDT", "USD", "AI", "CVX", "PI", "S", "T", "F", "1000XAUUSD", "B AT", "MAJOR", "TSLA stock, BTC", "Netflix, Inc., KCS", "BTC, XAU", "BTC & XAU", "BTC & EUR/USD", "BTC, SUI", "BTC, COIN", "BTC/USDT, EUR/USD", "OANDA:XAUUSD,BINANCE:BTCUSDT", "SUI, exchange: Hyperliquid", "gold token", "Tesla token", "coin", "COIN token", "not a stock", "MOVE index", "BTC现金", "BTCDOM", "BTC.D", "BTC3L", "KBTC", "KOP", "ADAPAD", "BTC-28MAR25-100000-C", "W", "比特币", "123", "constructor", "__proto__", "toString",
    "BTC/USDT / EUR/USD", "BTC/USDT EUR/USD", "BTC/USDT - EUR/USD", "EUR/USD vs BTC", "BTCUSDT EUR/USD", "BTC/USD USD/JPY", "SUI/USDT EUR/USD", "non-crypto", "non crypto asset", "trading non-crypto", "not crypto", "not a coin", "SUI (not a token)", "BTC.cash", "Coin / Token", "USD Coin / SOL",
    "USDC EUR/USD", "BTC / Coinbase", "HTX/SOL", "PYTH:BTC", "minor coin (Solana)", "Bitcoin vs gold", "Bitcoin / gold",  "DASH, not the coin", "STX not token",
    "BTC ".repeat(26)] };      // past 100 characters nothing is read as a name: 50,000 took nine seconds
// every word the reader knows, each in one way of writing a name, so none can be dropped unseen
const CURRENCIES = "EUR GBP JPY CHF AUD CAD NZD CNH CNY HKD SGD SEK NOK DKK MXN ZAR TRY PLN INR KRW BRL";
for (const [kind, write, words] of [
  ["major", (w) => `BTC ${w}`, "PERP PERPS PERPETUAL PERPETUALS SWAP SPOT FUTURE FUTURES CONTRACT CFD PF NETWORK PROTOCOL CHAIN THE SYMBOL TICKER PAIR PAIRS ASSET ASSETS MARKET INSTRUMENT POSITION TRADE TRADING LONG SHORT BUY SELL VS MAJOR"], ["null", (w) => `BTC (${w})`, "MINOR TRADITIONAL TRADFI"], ["null", (w) => `DASH (${w})`, "traditional tradfi not\u00a0the\u00a0coin"],
  ["major", (w) => `BTC/${w}`, "USD USDT USDC FDUSD BUSD TUSD USDE USDS USD1 DAI RLUSD PYUSD USDG TETHERUS USD₮ " + CURRENCIES],
  ["major", (w) => `SOL${w}`, "USD USDT USDC USDTM USDCM USDM FDUSD BTC ETH BNB " + CURRENCIES],
  ["major", (w) => `BTC-28${w}25`, "JAN FEB MAR APR MAY JUN JUL AUG SEP OCT NOV DEC"], ["major", (w) => `BTC${w}!`, "1 2"],
  ["major", (w) => `${w}:BTC`, "BINANCE BINANCEUS BYBIT OKX COINBASE KRAKEN BITSTAMP BITFINEX GEMINI KUCOIN GATE GATEIO MEXC HTX HUOBI BITGET BINGX PHEMEX DERIBIT BITMEX BITFUNDED CRYPTOCAP"],
  ["major", (w) => `${w}:DOGEUSDT`, "ASTER DYDX WOO JUPITER GMX DRIFT AEVO UNISWAP PANCAKESWAP SUSHI SUSHISWAP ORCA RAYDIUM CETUS VELODROME PYTH SYNTHETIX MYX ROBINHOOD"], ["minor", (w) => `${w}:PEPEUSDT`, "HYPERLIQUID"],
  ["minor", (w) => `SUI${w}`, "/BTC /ETH /BNB _BTC -BTC :BTC :ETH :BNB"], ["crypto", (w) => `OGN ${w}`, "COINS TOKEN TOKENS CRYPTO CRYPTOS CRYPTOCURRENCY ALTCOIN ALTCOINS MEMECOIN MEMECOINS STABLECOIN"],
  // a coin on another's chain is one nobody named, never the chain's own; a ticker beside "token" is that coin, and Doge is a memecoin itself
  // so is one priced in a coin, and "coins" beside a chain; what mines coins, or holds them, is a company; and Ripple USD is XRP or the dollar coin, whatever follows it
  ["crypto", (w) => `token / ${w}`, "BTC ETH BNB XBT Bitcoin Ethereum"], ["crypto", (w) => `altcoin ${w}`, "BTC XBT Bitcoin ETH\u00a0pair ETH\u00a0pairs"], ["crypto", (w) => `${w} coins`, "Ethereum Solana Tron Hyperliquid Cardano BNB\u00a0Chain"], ["null", (w) => `MARA crypto ${w}`, "miner miners mining company treasury"], ["crypto", (w) => `Ripple USD ${w}`, "coin token perp / (RLUSD)"],
  ["crypto", (w) => `${w} token`, "Ethereum Solana Tron Hyperliquid Cardano BNB\u00a0Chain BNB\u00a0network"], ["crypto", (w) => `Solana ${w}`, "tokens altcoin altcoins memecoin memecoins stablecoin cryptos"], ["crypto", (w) => `BNB ${w}`, "memecoin memecoins stablecoin"],
  ["major", (w) => `SOL ${w}`, "coin token tokens altcoin crypto cryptos cryptocurrency"], ["major", (w) => `${w} memecoin`, "DOGE Dogecoin"], ["major", (w) => `Bitcoin ${w}`, "coin token crypto"], ["crypto", (w) => `Bitcoin ${w}`, "memecoin stablecoin"], ["major", (w) => `Solana ${w}`, "coin crypto cryptocurrency"], ["minor", (w) => `Avalanche ${w}`, "token memecoin"],
  ["tradfi", (w) => `DASH ${w}`, "STOCK STOCKS SHARE SHARES EQUITY ETF INC CORP CORPORATION PLC LTD"], ["tradfi", (w) => `Ford, ${w}`, "Inc Corp Ltd PLC"], ["tradfi", (w) => `XAUUSD.${w}`, "P PRO ECN RAW CASH R M"],
  ["tradfi", (w) => `${w}:OGN`, "NASDAQ NASDAQGS NASDAQGM NASDAQCM XNAS NYSE XNYS NYSEAMERICAN AMEX ARCA NYSEARCA US BATS CBOE OTC LSE XETR FWB EURONEXT TSX ASX HKEX TSE NSE BSE SSE SZSE KRX COMEX NYMEX CBOT MINI TVC"],
  ["tradfi", (w) => `USD/${w}`, CURRENCIES], ["null", (w) => `DASH (${w} a stock)`, "not no non isn isnt"], ["null", (w) => `${w} crypto`, "not no non isnt isn't not\u00a0a isn't\u00a0an"], ["null", (w) => `not ${w}`, "tokens cryptos cryptocurrency altcoin altcoins memecoin memecoins stablecoin"], ["null", (w) => `${w} token`, "PAXG XAUT"], ["crypto", (w) => `${w} token`, "RIPPLEUSD tBTC"], ["crypto", (w) => `Ripple${w}USD`, "- /"], ["major", (w) => w, "Ether"], ["null", (w) => `BTC/USDT${w}EUR/USD`, ", ; | + \n"], ["null", (w) => w, "Suiswap DOGE:SUI XAU₮ XAU₮/USDT"]]) WRITTEN[kind].push(...words.split(" ").map(write));
// every name on a list in every form venues write it, and names on none, always the same ones
const FORMS = [(b) => b, (b) => b.toLowerCase(), (b) => b + "USDT", (b) => b + "/USDT", (b) => b + "-USD", (b) => b + "_USDC", (b) => b + " USDT", (b) => "$" + b, (b) => "BYBIT:" + b + "USDT.P", (b) => b + "-PERP", (b) => b + "PERP", (b) => b + "/USDT:USDT", (b) => b + "-USDT-SWAP", (b) => b + "USDTM", (b) => b + "/EUR", (b) => b + " perpetual", (b) => ` ${b} (${b}) `];
const ODD = [(b) => "K" + b, (b) => "1000" + b, (b) => b + "X", (b) => b + " coin", (b) => b + " token", (b) => b + "/BTC", (b) => b + "ETH", (b) => "NYSE:" + b, (b, c) => `${b} ${c}`, (b, c) => `${b}, ${c}`, (b, c) => b + c, (b, c) => `${b} (${c})`, (b) => b + "é", (b) => b.split("").join("."), (b) => `[${b}] ETF`, (b) => b + "-250328", (b) => b + "\u00a0USD", (b) => b + ":USDT", (b) => b + ":", (b) => ":" + b, (b) => `KRAKEN:${b}/USD`];
const LISTED = TIERS.flatMap(([tier, xs]) => xs.map((b) => [tier, b])), PLAIN = LISTED.flatMap(([tier, b]) => FORMS.map((f) => [tier, f(b)])).filter(([, x]) => x !== "coin" && x !== "RIPPLE-USD");      // COIN is Coinbase's ticker, "coin" a word; Ripple USD is a dollar coin
const NAMES = [...Object.values(WRITTEN).flat(), ...PLAIN.map(([, x]) => x), ...LISTED.flatMap(([, b], i) => ODD.filter((_, j) => (i + j) % 3 === 0).map((f) => f(b, LISTED[(i * 7 + 3) % LISTED.length][1])))];
const LIMITS = "10 days for BTC, ETH, BNB, XRP, SOL, TRX, HYPE, ZEC, DOGE and ADA, 7 days for every other crypto and 5 days for traditional pairs such as XAU, XAG and TSLA", NAME_IT = 'symbol: the asset by its ticker or its name, such as BTC, LINK or TSLA; a coin with the word "coin" after it, a stock with the word "stock"',
  COINS = "10 days for BTC, ETH, BNB, XRP, SOL, TRX, HYPE, ZEC, DOGE and ADA, and 7 days for every other crypto", NAME_COIN = "symbol: the coin by its ticker or its name, such as BTC or LINK";
const WHOLE = { open_trades: 1, margin_pct_of_capital: 20, closed_trades_this_stage: 3 }, UNSAID = { hold_days: "how many days it is held (the hold limit)", open_trades: "how many are open (the limit of 5 open positions)", closed_trades_this_stage: "how many trades are closed this stage (whether there are enough for a payout)" };
// [plan, clear or not, the finding, whole, and what it asks for]
const GAPS = [
  [{ ...WHOLE, hold_days: 8 }, false, "warning", "RTP s.1", `No asset given, so the hold limit isn't checked: it is ${LIMITS}. 8 days is within the first and past the other two, and the plan isn't clear until the asset is known.`, NAME_IT],
  [{ ...WHOLE, hold_days: 5.5 }, false, "warning", "RTP s.1", `No asset given, so the hold limit isn't checked: it is ${LIMITS}. 5.5 days is within the first two and past the third, and the plan isn't clear until the asset is known.`, NAME_IT],
  [{ ...WHOLE, hold_days: 7, symbol: "META" }, false, "warning", "RTP s.1", `troid can't tell what kind of asset "META" is, so the hold limit isn't checked: it is ${LIMITS}. 7 days is within the first two and past the third, and the plan isn't clear until the asset is known.`, NAME_IT],
  [{ ...WHOLE, hold_days: 10, symbol: "PAXG" }, false, "warning", "RTP s.1", `troid can't tell what kind of asset "PAXG" is, so the hold limit isn't checked: it is ${LIMITS}. 10 days is within the first and past the other two, and the plan isn't clear until the asset is known.`, NAME_IT],
  [{ ...WHOLE, hold_days: 10.004, symbol: "META" }, false, "breach", "RTP s.1", `Position held 10.004 days exceeds the hold limit, whatever the asset is: ${LIMITS}.`],
  [{ ...WHOLE, hold_days: 12 }, false, "breach", "RTP s.1", `Position held 12.0 days exceeds the hold limit, whatever the asset is: ${LIMITS}.`],
  [{ ...WHOLE, hold_days: 5, symbol: "META" }, true, "info", "RTP s.1", `troid can't tell what kind of asset "META" is. Held 5 days, it is within the hold limit whatever the asset is: ${LIMITS}.`],
  [{ ...WHOLE, hold_days: 1 }, true, "info", "RTP s.1", `No asset given. Held 1 day, it is within the hold limit whatever the asset is: ${LIMITS}.`],
  [{ ...WHOLE, symbol: "  some   coin nobody\n has heard of, by its long name " }, true, "info", "RTP s.1", `troid can't tell what kind of asset "some coin nobody has heard of, by its lo" is, so the hold limit isn't known: it is ${LIMITS}.`, NAME_IT],
  // a coin nothing names has a coin's two limits: 7 days whichever it is, 10 if it is one of the ten
  [{ ...WHOLE, hold_days: 7, symbol: "OGN coin" }, true, "info", "RTP s.1", `troid can't tell which coin "OGN coin" is. Held 7 days, it is within the hold limit whichever coin it is: ${COINS}.`],
  [{ ...WHOLE, hold_days: 7.25, symbol: "OGN coin" }, false, "warning", "RTP s.1", `troid can't tell which coin "OGN coin" is, so the hold limit isn't checked: it is ${COINS}. 7.25 days is within the first and past the second, and the plan isn't clear until the coin is known.`, NAME_COIN],
  [{ ...WHOLE, hold_days: 11, symbol: "OGN coin" }, false, "breach", "RTP s.1", `Position held 11.0 days exceeds the hold limit, whichever coin it is: ${COINS}.`],
  [{ ...WHOLE, symbol: "OGN coin" }, true, "info", "RTP s.1", `troid can't tell which coin "OGN coin" is, so the hold limit isn't known: it is ${COINS}.`, NAME_COIN],
  // the name is repeated without a link, a quote mark or a line break of its own, however it is spaced
  [{ ...WHOLE, hold_days: 8, symbol: '[X"](https://a.b)\u0085\ufeffis BTC\u001c `ok`' }, false, "warning", "RTP s.1", `troid can't tell what kind of asset "X(https:/a.b) is BTC ok" is, so the hold limit isn't checked: it is ${LIMITS}. 8 days is within the first and past the other two, and the plan isn't clear until the asset is known.`, NAME_IT],
  [{ ...WHOLE, hold_days: 8, symbol: "\ufeff" }, false, "warning", "RTP s.1", `No asset given, so the hold limit isn't checked: it is ${LIMITS}. 8 days is within the first and past the other two, and the plan isn't clear until the asset is known.`, NAME_IT],
  [{ ...WHOLE, hold_days: 8, symbol: "SUI/USDT" }, false, "breach", "RTP s.1", "Position held 8.0 days exceeds the 7-day maximum for minor assets (SUI/USDT). Majors 10d, other crypto 7d, TradFi 5d."],
  [{ ...WHOLE, hold_days: 6, symbol: "Tesla" }, false, "breach", "RTP s.1", "Position held 6.0 days exceeds the 5-day maximum for tradfi assets (Tesla). Majors 10d, other crypto 7d, TradFi 5d."],
  ...["BTC/USDT", "$BTC", "BTCUSDT.P", "Bitcoin"].map((symbol) => [{ ...WHOLE, hold_days: 10, symbol }, true]), [{ ...WHOLE, hold_days: 7, symbol: "0G" }, true], [{ ...WHOLE, hold_days: 0, symbol: "META" }, true, "info", "RTP s.1", `troid can't tell what kind of asset "META" is. Held 0 days, it is within the hold limit whatever the asset is: ${LIMITS}.`],
  // what nobody gave of the days, the count and the closed trades, each way: said once, and it isn't a finding against the plan
  ...[1, 2, 3, 4, 5, 6, 7].map((k) => { const gone = Object.keys(UNSAID).filter((_, i) => k & (1 << i)), all = { symbol: "BTCUSDT", hold_days: 8, ...WHOLE }, list = (xs) => xs.join(", ").replace(/, ([^,]*)$/, " and $1"), rule = { hold_days: "s.1", open_trades: "s.3", closed_trades_this_stage: "s.4" };
    return [Object.fromEntries(Object.entries(all).filter(([x]) => !gone.includes(x))), true, "info", "RTP " + gone.map((x) => rule[x]).join(", "), `Not given, so not checked: ${list(gone.map((x) => UNSAID[x]))}.`, gone]; }),
  // neither the asset nor its days: both are asked for at once
  [{ ...WHOLE }, true, "info", "RTP s.1", "Not given, so not checked: which asset it is and how many days it is held (the hold limit).", ["symbol", "hold_days"]],
  // how many accounts, where only one of a size is allowed; Instant's too, which starts funded
  ...["instant", "trader_1step", "trader_express", "trader_2step"].map((product) => [{ ...WHOLE, product, symbol: "BTC", hold_days: 8, accounts_at_this_level: undefined }, true, "info", "FAQ; ToU 6.3", "Not given, so not checked: how many accounts there are of one size (the limit on funded accounts of one size).", ["accounts_at_this_level"]]),
  // the product: the 1-Step's rules are used, which is said; and where Instant's, the strictest, would not clear the plan, it waits for the product
  ...[[{}, true], [{ margin_pct_of_capital: 54.9 }, true], [{ hold_days: 6, symbol: "TSLA" }, false], [{ margin_pct_of_capital: 70 }, false], [{ closed_trades_this_stage: 1 }, false],
    [{ margin_pct_of_capital: 60 }, false, "RTP, Excessive Risk Concentration", 'Margin at 60% of the account, checked as the only open position, is in a range the firm gives as "50% payout penalty". This product\'s ladder starts at 55%. Any other open position adds to it.'],
    [{ closed_trades_this_stage: 2 }, false, "RTP s.4", "2 closed trades this stage; 3 required (each open ≥ 10 min) before a payout request."],
    [{ accounts_at_this_level: 2 }, false, "FAQ; ToU 6.3, 7.2", "2 accounts of one size. Several challenges are allowed, but only one Trader Stage account per account size can be active at a time. An Instant Funding account starts in the Trader Stage."],
    // all three at once, the margin first in both
    [{ margin_pct_of_capital: 55, closed_trades_this_stage: 2, accounts_at_this_level: 2 }, false, "RTP, Excessive Risk Concentration; RTP s.4; FAQ; ToU 6.3, 7.2", 'Margin at 55% of the account, checked as the only open position, is in a range the firm gives as "50% payout penalty". This product\'s ladder starts at 55%. Any other open position adds to it. ' +
      "2 closed trades this stage; 3 required (each open ≥ 10 min) before a payout request. 2 accounts of one size. Several challenges are allowed, but only one Trader Stage account per account size can be active at a time. An Instant Funding account starts in the Trader Stage."]]
    .map(([x, clear, rule, why]) => [{ ...WHOLE, symbol: "BTC", hold_days: 8, ...x, product: null }, clear, why ? "warning" : "info", rule || "—", "No product given, so this was checked as the 1-Step." + (why ? ` On Instant Funding it isn't clear: ${why} So the plan isn't clear until the product is known.` : ""), "product"]),
];
// what a trade can't be sized from: [ask troid's fields, the MCP server's, the error's words in each, or null where it still sizes]. JSON carries no NaN, so ask troid's column has none
const LONG = { quota: 100000, equity: 100000, side: "long", entry: 60000, stop: 59000 }, SV = { ...LONG, day_start_balance: 100000 };
const TRADES = [
  [{}, {}, null], [{ stop: 0 }, { stop: 0 }, "stop must be a number above zero (got 0)"], [{ stop: -5 }, { stop: -5 }, "stop must be a number above zero (got -5)"], [{ entry: 0 }, { entry: 0 }, "entry must be a number above zero (got 0)"],
  [{ entry: "sixty" }, { entry: "nan" }, "entry must be a number above zero (got"], [{ stop: undefined }, { stop: "nan" }, "stop must be a number above zero (got n"], [{ leverage: "5x" }, { leverage: "nan" }, "leverage must be a number above zero (got"], [{ leverage: 0 }, { leverage: 0 }, "leverage must be a number above zero (got 0)"],
  [{ risk_pct: "half" }, { risk_pct_of_balance: "inf" }, /^risk_pct(_of_balance)? must be a number above zero \(got ("half"|inf)\)$/], [{ risk_pct: 0 }, { risk_pct_of_balance: 0 }, /^risk_pct(_of_balance)? must be a number above zero \(got 0\)$/], [{ target_r: "x" }, { target_r: "nan" }, "target_r must be a number, 0 or more (got"], [{ target_r: 0 }, { target_r: 0 }, null],
  [{ budget_cap_pct: "a third" }, { target: "-inf" }, /^(budget_cap_pct must be a number above zero \(got "a third"\)|target must be a number, 0 or more \(got -inf\))$/], [{ side: "up" }, { side: "up" }, 'side must be long or short (got "up")'], ...["long/short", "Sell or buy"].map((side) => [{ side }, { side }, `side must be long or short (got "${side}")`]), [{ margin_mode: "hedged" }, { margin_mode: "hedged" }, 'margin_mode must be cross or isolated (got "hedged")'],
  [{ stop: true }, { stop: "inf" }, "stop must be a number above zero (got"], [{ entry: [60000] }, { entry: "inf" }, "entry must be a number above zero (got"], [{ entry: 0, stop: 0, leverage: 0 }, { entry: 0, stop: 0, leverage: 0 }, "entry must be a number above zero (got 0); stop must be a number above zero (got 0); leverage must be a number above zero (got 0)"],
  [{ quota: 0, stop: 0 }, { quota: 0, stop: 0 }, "quota must be a number above zero (got 0); stop must be a number above zero (got 0)"], [{ stop: -0.1 }, { stop: -0.1 }, /^stop must be a number above zero \(got -0\.1\)$/],
  // a decimal comma is no thousands comma: "0,500" was read as 500, and "0,085" as 85
  [{ risk_pct: "0,500" }, { risk_pct_of_balance: "nan" }, /^risk_pct(_of_balance)? must be a number above zero \(got ("0,500"|nan)\)$/], [{ entry: "0,085", stop: "0,082" }, { entry: "nan", stop: "nan" }, /^entry must be a number above zero \(got ("0,085"|nan)\); stop must be a number above zero \(got ("0,082"|nan)\)$/],
  // each word for a margin mode and a side that both read, and a blank mode, which is none given
  ...["Cross Margin", "isolated-margin", " crossed", " "].map((margin_mode) => [{ margin_mode }, { margin_mode }, null]), ...["l ", " BUY", "Long"].map((side) => [{ side }, { side }, null]), [{ margin_mode: "ISO" }, { margin_mode: "ISO" }, 'margin_mode must be cross or isolated (got "ISO")'],
].map(([a, b, want]) => [{ ...LONG, day_start: 100000, ...a }, { ...SV, ...b }, want]);
// with no budget left that is the first reason, and the only one where the trade's own figures can't be read; and a target on the losing side, which only the MCP server takes (it had a reward-to-risk of 2)
const SPENT = [{ stop: 0 }, { side: "up", stop: 61000 }, { stop: 61000 }, {}], AIMS = [[{ target: 58000 }, "target must be above the entry on a long (got 58000)"], [{ target: 60000 }, "target must be above the entry on a long (got 60000)"], [{ side: "short", stop: 61000, target: 62000 }, "target must be under the entry on a short (got 62000)"],
  [{ target: 62000 }, null], [{ side: "short", stop: 61000, target: 58000 }, null], [{ target: 58000, side: "up" }, 'side must be long or short (got "up")']];
const ISOLATED = ["Isolated", " ISOLATED ", "isolated-margin", "Isolated Margin"];
// a target to as many decimals as the coin asks for (2026-12-29): until then both servers rounded one to cents, so a long from 0.0821 had 0.08, under its entry.
// [side, entry, stop, R, the target, or null where a short's comes out at or under zero]
const TARGETS = [["long", 0.0821, 0.0815, 2, 0.0833], ["short", 0.0821, 0.0827, 2, 0.0809], ["long", 0.00001234, 0.000012, 2, 0.00001302], ["long", 1.2345, 1.23, 2, 1.2435], ["short", 0.5, 0.9, 2, null], ["short", 0.5, 0.75, 2, null], ["short", 0.5, 0.7, 2.5, null], ["short", 0.5, 0.749999995, 2, null],
  ["short", 0.5, 0.905, 1.235, null], ["short", 0.5, 0.81, 1.618, null], ["short", 0.2036, 0.204, 617.1, null],
  // an R of more than four decimals: how far a short can go read 2.999997R for 3R, and it is never above the R asked for
  ["short", 0.3, 0.4, 3.333333, null], ["short", 0.5, 0.9, 1.333333, null], ["short", 0.4, 0.7, 1.333334, null],
  // finer than either price where its R asks for it, on its own side of the entry however small that is; finer than the entry, as the stop is, or than the stop, as the entry is; a target of next to nothing isn't 0
  ["long", 0.0821, 0.0815, 1.25, 0.08285], ["long", 0.0821, 0.0815, 0.05, 0.08213], ["long", 2, 1.9234, 2, 2.1532], ["long", 1.2345, 1.1, 2, 1.5035], ["short", 0.5, 0.7499, 2, 0.0002], ["long", 0.00000000123, 0.0000000012, 2, 0.00000000129],
  // a trader's own target of 0.0835, given as 2.33R, comes back as 0.0835; and a stop worked out in floating point has the decimals it was meant to
  ["long", 0.0821, 0.0815, 2.33, 0.0835], ["long", 0.0821, 0.08149999999999999, 2, 0.0833], ["long", 60000, 59999.99999999999, 2, 60000 + 2 * (60000 - 59999.99999999999)],
  // cents, as before, where they move it by no more than a hundredth of the stop distance: half a cent goes up, which the MCP server's round() didn't always do
  ["short", 77872, 78105.616, 2, 77404.77], ["long", 77872, 77303.5, 1.25, 78582.63], ["long", 187.32, 183.57, 2, 194.82], ["long", 14.23, 13.51, 1.25, 15.13],
  // and where they move it by exactly a hundredth: in floating point 31.3125 is a hair further from 31.31 than 0.0025, and 33.3125 from 33.31 isn't
  ["long", 31, 30.75, 1.25, 31.31], ["long", 33, 32.75, 1.25, 33.31], ["long", 62, 61.5, 1.25, 62.63], ["long", 64, 63.5, 1.25, 64.63]];
const OWN_TARGETS = [["long", 0.0821, 0.0815, 0.0833], ["long", 0.0821, 0.0815, 0.0833499], ["long", 0.00001234, 0.000012, 0.0000135], ["short", 60000, 61000, 0.00001], ["long", 60000, 59000, 61234.567], ["long", 1.2345, 1.23, 1.2435], ["short", 0.0821, 0.0827, 0.0809]];
// and a grid, each target beside the exact one and how many R a short can go before zero, up to the next hundredth, worked out in whole numbers of 10^-20 of a dollar
const E20 = (s) => { const [a, b = ""] = s.split("."); return BigInt(a + b.padEnd(20, "0")); }, GRID = [];
const onGrid = (side, price, stop, r) => { const e = E20(price), d = side === "long" ? e - E20(stop) : E20(stop) - e;
  if (d > 0n) GRID.push([side, +price, +stop, +r, Number(e * 100n + (side === "long" ? 1n : -1n) * BigInt(Math.round(+r * 100)) * d) / 1e22, Number((e * 100n + d - 1n) / d) / 100]); };
for (const [price, tick] of [["77872", 1], ["3512.37", 2], ["187.32", 2], ["41.237", 3], ["14.23", 2], ["5.617", 3], ["1.2345", 4], ["1.01", 4], ["0.5", 4], ["0.0821", 4], ["0.012345", 6], ["0.00041235", 8], ["0.00001234", 8], ["0.000000512", 10]])
  for (const side of ["long", "short"]) for (const pct of [0.3, 0.73, 1.5, 4, 12, 40]) for (const r of ["0.5", "1", "1.5", "2", "2.33", "3", "10"]) {
    onGrid(side, price, (+price * (1 + (side === "long" ? -pct : pct) / 100)).toFixed(tick), r);
  }
for (const price of ["31", "33", "62", "64", "107", "250"]) for (const side of ["long", "short"]) for (const by of [0.2, 0.25, 0.5]) for (const r of ["0.25", "0.75", "1.25", "2.25"]) onGrid(side, price, (+price + (side === "long" ? -by : by)).toFixed(2), r);
const COSTS = [[{ price: 60000, atr: 900 }, null], ...["price", "atr", "atr_multiple", "risk", "leverage"].flatMap((k) => [0, -1, "nan", "inf"].map((v) => [{ price: 60000, atr: 900, [k]: v }, `${k} must be a number above zero (got ${v})`])), [{ price: 60000, atr: 900, side: "x" }, 'side must be long or short (got "x")'],
  [{ price: 60000, atr: 40000 }, "atr_multiple x atr must be under the price on a long (got 60000): the stop would be at zero or below"], [{ price: 60000, atr: 40000, side: "short" }, null], [{ price: 0, atr: "nan" }, "price must be a number above zero (got 0); atr must be a number above zero (got nan)"]];
const srv = JSON.parse(execFileSync("python3", ["-c", PY3, JSON.stringify(PLANS), JSON.stringify([...Object.keys(TOPIC5), "hold_limit", "accounts", "marketed_strategies", "opposite_positions", "drawdown"]), JSON.stringify(SIZED), JSON.stringify(MARGINS), JSON.stringify(ON_STEP),
  JSON.stringify(TABLE.map(([x]) => asMcp(x)))], { cwd: ROOT, encoding: "utf8", maxBuffer: 1 << 26,
  input: JSON.stringify({ names: NAMES, classed: ["BTC/USDT", "SUI", "Tesla", "META", "", " ", "OGN coin"], lists: Object.keys(handler._assetLists), gaps: GAPS.map(([x]) => asMcp(x)), aimed: [...TARGETS, ...GRID], own: OWN_TARGETS, trades: [...TRADES.map(([, x]) => x), ...SPENT.map((x) => ({ ...SV, equity: 90000, day_start_balance: 90000, ...x })), ...AIMS.map(([x]) => ({ ...SV, ...x })), ...ISOLATED.map((margin_mode) => ({ ...SV, margin_mode })), { ...SV, leverage: 6 }], costs: COSTS.map(([x]) => x) }) }));
const plan = ([product, m, o, t], v) => RC("check_compliance", { firm: "bitfunded", product, margin_pct_of_capital: m || undefined, open_trades: o || undefined, total_margin_pct_of_capital: t || undefined }, v || "live");
const at = (p, m, o, t) => srv.plans[PLANS.findIndex((x) => x[0] === p && x[1] === m && x[2] === o && x[3] === t)];
const pen = (d) => (String(d).match(/"(\d+)% payout penalty"/) || [])[1] || null, offP = [], offT = [], offO = [], offH = [];
PLANS.forEach((x, i) => {
  const [p, m, o, t] = x, st = p === "instant" ? STEPS.instant : STEPS.two, step = (v) => String((st.find(([thr]) => v >= thr) || [])[1] || "") || null, a = plan(x), M = srv.plans[i];
  const A = a.findings.filter((f) => /Concentration|^RTP s\.3$/.test(f.rule)), B = M.findings.filter((f) => /^RTP s\.[23](?:, s\.3)?$/.test(f.rule)), top = (fs) => fs.filter((f) => f.severity !== "info").map((f) => [f.severity, pen(f.detail)]);
  // under 0 is no margin and no count: said once, and the plan isn't clear, but for what can't change the answer: this trade's own margin beside the total of a product with a ladder, and the total where none is recorded, unless it is the one open trade's only margin
  const minus = [m, o, t].some((v) => v < 0), none = OPEN.includes(p), unread = o < 0 || (m < 0 && (none || !(t > 0))) || (t < 0 && (!none || (o === 1 && !(m > 0)))) ? [["warning", null]] : [];
  if ([A, B].some((fs) => fs.filter((f) => /^Can't be read as given: /.test(f.detail)).length !== +minus || (unread.length && !/^Can't be read as given: /.test(fs[0].detail)))) offH.push([x, "a minus isn't said once", A, B]);
  if (none) {     // no ladder recorded for these: clear or not on one trade's margin alone, which the total is with one open
    const m1 = m > 0 || o !== 1 ? m : t, penalty = m1 >= 65, said = B.map((f) => f.detail).join(" "), line = !penalty ? /several open positions together aren't\.$/ : m1 > 100 ? /more than the account has\. troid hasn't recorded/ : /on the 2-Step and 1-Step, whose ladder starts at 65%\. troid hasn't recorded/;
    const own1 = A[A.length - 1] || {}, fine = !penalty && !unread.length;
    if (a.clear !== fine || M.clear !== fine || JSON.stringify(top(A)) !== JSON.stringify([...unread, ...(penalty ? [["warning", null]] : [])]) || JSON.stringify(top(B)) !== JSON.stringify([...unread, ...(penalty ? [["penalty", m1 > 100 ? null : step(m1)]] : [])]) || ((m > 0 || t > 0) && (A.length !== 1 + minus
      || !/^No concentration ladder recorded for this product/.test(own1.detail) || penalty !== /doesn't call a plan clear from 65%, where the 2-Step and 1-Step ladder starts\.$/.test(own1.detail)
      || !/troid hasn't recorded which of the firm's (?:concentration )?ladders applies to this profile\./.test(said) || !line.test(said) || /lists none|this product's ladder/.test(said)))) offO.push([x, a.clear, A, M.clear, B]);
    return;
  }
  // what the plan says of all of them together, reasoned here from the firm's rule and not from either server's code: 0 is no figure, and neither is what can't be read; with one open its total is its margin;
  // a total settles it unless it is under this trade's own, or no more than it with others open; one trade's margin settles it only when nothing else is open
  const M1 = Math.max(m, 0), T1 = +Math.max(t, 0).toFixed(8), one = M1 || (o === 1 ? T1 : 0), rest = T1 && T1 < one ? one + T1 : o * one, settled = T1 && T1 < one ? false : o > 1 ? T1 > one || !one : true, all = Math.max(one, T1), pays = (v) => (v > 100 ? null : step(v));
  const own = [...unread, ...(settled ? (step(all) ? [["penalty", pays(all)]] : []) : [step(one) ? ["penalty", pays(one)] : ["warning", pays(rest)]])];
  if (JSON.stringify(top(A)) !== JSON.stringify(own) || JSON.stringify(top(B)) !== JSON.stringify(own) || a.clear !== !own.length || M.clear !== !own.length) offP.push([x, own, top(A), top(B), a.clear, M.clear]);
  // and in the same words, up to how each names the field to give
  const words = (fs) => JSON.stringify(fs.map((f) => [f.severity, f.detail.split(" of them together is known")[0].replace(/ To check it, give (?:total_)?margin_pct_of_capital\.$/, "")]));
  if (words(A) !== words(B)) offT.push([x, A.map((f) => f.detail), B.map((f) => f.detail)]);
  // a penalty that could still be higher says so, and asks for the total; one that can't, doesn't
  const open = !settled && step(one) && one <= 100 && one < st[0][0], hedged = /The penalty isn't settled until|the penalty can be higher: it isn't settled until/;
  if ([A, B].some((fs) => fs.some((f) => f.severity === "penalty" && !!open !== hedged.test(f.detail)))) offH.push([x, A.map((f) => f.detail)]);
  // 0 for what isn't given reads as not given
  if (JSON.stringify(RC("check_compliance", { firm: "bitfunded", product: p, margin_pct_of_capital: m, open_trades: o, total_margin_pct_of_capital: t }, "live").findings) !== JSON.stringify(a.findings)) offH.push([x, "0 isn't read as none given"]);
});
ok(`the margin of every open position: ask troid and the MCP server read ${PLANS.length - OPEN.length * PLANS.length / (OWN.length + OPEN.length)} plans as the firm's page does (the finding, its penalty step, clear or not)`, !offP.length, offP);
ok("  and say it in the same words", !offT.length, offT);
ok("  a penalty that more margin could still raise says it isn't settled; at the last step, over the whole account or with every position counted, it doesn't; and 0 is no figure given", !offH.length, offH);
ok("the Express and the accounts funded after a challenge: clear or not on one trade's margin in both, which the total is with one open, and neither says the firm lists nothing for them", !offO.length, offO);
{ const none = [["express", 1], ["express", 0], ["trader_2step", 4]].map(([p, o]) => [plan([p, 0, o, 0]), at(p, 0, o, 0)].map((r) => [r.clear, ...r.findings.filter((f) => /ladder|margin/i.test(f.detail)).map((f) => [f.severity, f.detail])]));
  ok("  with no margin given each says the reason, not only that it is missing: no ladder is recorded for the product", none.every(([a, b]) => JSON.stringify(a) === JSON.stringify([true, ["info", "No margin given. No concentration ladder recorded for this product: the firm's page gives one for the 2-Step & 1-Step and one for Instant Funding. troid can't check this trade's concentration against a ladder."]])
     && JSON.stringify(b) === JSON.stringify([true, ["info", "No margin given. troid hasn't recorded which of the firm's concentration ladders applies to this profile. One trade's margin is checked against the 2-Step and 1-Step's, which starts at 65%; several open positions together aren't."]])), none); }
const said = (...x) => at(...x).findings.map((f) => f.detail).filter((d) => !/^Not given, so not checked: /.test(d)).join(" ");      // PLANS give no days and no closed trades
ok("the MCP server: 20% each with four open is not clear, and the 80% they use together is a \"60% payout penalty\"; with a total of 50% it is", !at("1step", 20, 4, 0).clear
   && /together they use 80%, in a range the firm gives as "60% payout penalty"/.test(said("1step", 20, 4, 0)) && /is known: give total_margin_pct_of_capital\. If 20% is already all of them together, give it there alone, without margin_pct_of_capital\.$/.test(at("1step", 20, 4, 0).findings[0].detail) && at("1step", 20, 4, 50).clear
   && /Margin at 50% of the account, all open positions together, is under the 65% where this product's ladder starts\./.test(said("1step", 20, 4, 50)), at("1step", 20, 4, 0));
const WORDS = [
  [["1step", 70, 1, 0], "penalty", 'Margin at 70% of the account, checked as the only open position, is in a range the firm gives as "50% payout penalty". This product\'s ladder starts at 65%. Any other open position adds to it.'],
  [["1step", 120, 1, 0], "penalty", "Margin at 120% of the account, checked as the only open position, is more than the account has. This product's ladder starts at 65%."],
  [["1step", 74.5, 1, 0], "penalty", 'Margin at 74.5% of the account, checked as the only open position, is between two of the firm\'s ranges, "50% payout penalty" up to 74% and "60% payout penalty" from 75%. This product\'s ladder starts at 65%. Any other open position adds to it.'],
  [["1step", 74.001, 1, 0], "penalty", 'Margin at 74.001% of the account, checked as the only open position, is between two of the firm\'s ranges, "50% payout penalty" up to 74% and "60% payout penalty" from 75%. This product\'s ladder starts at 65%. Any other open position adds to it.'],
  [["instant", 64.5, 1, 0], "penalty", 'Margin at 64.5% of the account, checked as the only open position, is between two of the firm\'s ranges, "50% payout penalty" up to 64% and "55% payout penalty" from 65%. This product\'s ladder starts at 55%. Any other open position adds to it.'],
  [["2step_s2", 20, 4, 95.5], "penalty", 'Margin at 95.5% of the account, all open positions together, is between two of the firm\'s ranges, "65% payout penalty" up to 95% and "70% payout penalty" from 96%. This product\'s ladder starts at 65%.'],
  [["2step_s1", 37.25, 2, 0], "warning", 'Bitfunded counts the margin of every open position together: 2 are open, this trade included, and only 37.25% is given. If that is one trade and the other uses the same, together they use 74.5%, between two of the firm\'s ranges, "50% payout penalty" up to 74% and "60% payout penalty" from 75%; this product\'s ladder starts at 65%. The plan isn\'t clear until the margin of all of them together is known.'],
  [["1step", -5, 1, 0], "warning", "Can't be read as given: this trade's margin. So the margin isn't fully checked, and the plan isn't clear until it is given as a number, 0 or more."],
  // with one open its total is its own margin, so a total that can't be read matters on a product with no ladder too
  ...["express", "trader_1step"].map((p) => [[p, 0, 1, -5], "warning", "Can't be read as given: the total margin. So the margin isn't fully checked, and the plan isn't clear until it is given as a number, 0 or more."]),
  // a count that can't be read: the limit of 5 waits for it, and so does the margin of all of them, unless their total is given
  [["1step", 20, -1, 0], "warning", "Can't be read as given: how many are open. So neither the limit of 5 open positions nor the margin of all of them together is checked, and the plan isn't clear until it is given as a number, 0 or more.",
    ["info", "Checked as the only open position. Bitfunded counts the margin of every open position together, and this product's ladder starts at 65%."]],
  [["1step", 20, -1, 80], "warning", "Can't be read as given: how many are open. So the limit of 5 open positions isn't checked, and the plan isn't clear until it is given as a number, 0 or more.",
    ["penalty", 'Margin at 80% of the account, all open positions together, is in a range the firm gives as "60% payout penalty". This product\'s ladder starts at 65%.']],
  [["1step", 70, 0, 0], "penalty", 'Margin at 70% of the account, checked as the only open position, is in a range the firm gives as "50% payout penalty". This product\'s ladder starts at 65%. Any other open position adds to it.'],
  [["2step_s1", 20, 4, 80], "penalty", 'Margin at 80% of the account, all open positions together, is in a range the firm gives as "60% payout penalty". This product\'s ladder starts at 65%.'],
  [["1step", 70, 3, 0], "penalty", 'Margin at 70% of the account, if that is all 3 together, is in a range the firm gives as "50% payout penalty". This product\'s ladder starts at 65%. If it is this trade alone, the others add to it and the penalty can be higher: it isn\'t settled until the margin of all of them together is known.'],
  [["1step", 97, 3, 0], "penalty", 'Margin at 97% of the account, whether that is this trade alone or all 3 together, is in a range the firm gives as "70% payout penalty". This product\'s ladder starts at 65%.'],
  [["1step", 66, 5, 65], "penalty", 'Margin at 66% of the account, this trade alone, is in a range the firm gives as "50% payout penalty". This product\'s ladder starts at 65%. The total given, 65%, is less than that, so it isn\'t the margin of every open position together. If it is what the other positions use, all of them together use 131%, more than the account has. The penalty isn\'t settled until the margin of all of them together is known.'],
  [["1step", 20, 4, 0], "warning", 'Bitfunded counts the margin of every open position together: 4 are open, this trade included, and only 20% is given. If that is one trade and the others use the same, together they use 80%, in a range the firm gives as "60% payout penalty"; this product\'s ladder starts at 65%. The plan isn\'t clear until the margin of all of them together is known.'],
  [["instant", 10, 3, 0], "warning", "Bitfunded counts the margin of every open position together: 3 are open, this trade included, and only 10% is given. If that is one trade and the others use the same, together they use 30%, under the 55% where this product's ladder starts. The plan isn't clear until the margin of all of them together is known."],
  [["1step", 45, 3, 45], "warning", "The total given, 45%, is no more than this one trade's margin, so it leaves nothing for the others. Bitfunded counts the margin of every open position together: 3 are open, this trade included, and only 45% is given. If that is one trade and the others use the same, together they use 135%, more than the account has; this product's ladder starts at 65%. The plan isn't clear until the margin of all of them together is known."],
  [["1step", 60, 0, 20], "warning", 'The total given, 20%, is less than this one trade\'s own 60%, so it isn\'t the margin of every open position together. If it is what the other positions use, all of them together use 80%, in a range the firm gives as "60% payout penalty"; this product\'s ladder starts at 65%. The plan isn\'t clear until the margin of all of them together is known.'],
  [["instant", 20, 4, 50], "info", "Margin at 50% of the account, all open positions together, is under the 55% where this product's ladder starts."],
  [["1step", 20, 0, 0], "info", "Checked as the only open position. Bitfunded counts the margin of every open position together, and this product's ladder starts at 65%."],
  [["1step", 0, 4, 0], "info", "No margin given, so concentration isn't checked. Bitfunded counts the margin of every open position together, and this product's ladder starts at 65%."],
  [["1step", 0, 1, 0], "info", "No margin given, so concentration isn't checked. Bitfunded counts the margin of every open position together, and this product's ladder starts at 65%."],
  [["instant", 0, 0, 0], "info", "No margin given, so concentration isn't checked. Bitfunded counts the margin of every open position together, and this product's ladder starts at 55%."],
  // this trade's margin can't be read, and the total is given: the total is what the firm counts, and settles it
  [["1step", -5, 4, 30], "info", "Can't be read as given: this trade's margin. So only the margin of every open position together is checked, which is what Bitfunded counts.", ["info", "Margin at 30% of the account, all open positions together, is under the 65% where this product's ladder starts."]],
  [["1step", 20, 1, 0], "info", "Checked as the only open position. Bitfunded counts the margin of every open position together, and this product's ladder starts at 65%."],
  [["1step", 20, 4, 60], "info", "Margin at 60% of the account, all open positions together, is under the 65% where this product's ladder starts."],
  [["1step", 0, 0, 60], "info", "Margin at 60% of the account, all open positions together, is under the 65% where this product's ladder starts."],
  [["1step", 60, 1, 0], "info", "Checked as the only open position. Bitfunded counts the margin of every open position together, and this product's ladder starts at 65%.",
    ["info", "More than half of the account's margin is in this one trade: under the 65% where this product's ladder starts, but the firm's first example of excessive concentration is \"the majority of account margin\" in a single trade, fees included."]]];
const odd = WORDS.flatMap(([x, sev, w, ...more]) => [plan(x).findings.filter((f) => /Concentration|^RTP s\.3$/.test(f.rule)), at(...x).findings.filter((f) => /^RTP s\.[23]/.test(f.rule))].map((fs) => fs.map((f) => [f.severity, f.detail.replace(/: give total_margin_pct_of_capital\.(?: If .*)?$/, ".").replace(/ To check it, give (?:total_)?margin_pct_of_capital\.$/, "")]))
  .filter((fs) => JSON.stringify(fs) !== JSON.stringify([[sev, w], ...more])).map((fs) => [x, fs]));
ok(`each of the ${WORDS.length} kinds of answer about a plan, whole, in both servers`, !odd.length, odd);
// the ladder isn't all that such a share can bring (Terms 9.1(f), 10.2): said beside every penalty, in both servers, and beside nothing else
const ALSO = "It is a restricted practice too (Terms 9.1(f)): besides the payout penalty, Bitfunded may leave the trade out of the calculation, cancel the payout or disqualify the account (Terms 10.2).";
const also = PLANS.map((x, i) => [x, ...[plan(x), srv.plans[i]].map((r) => r.findings.filter((f) => (f.severity === "penalty" && /payout penalty"/.test(f.detail) && !/hasn't recorded/.test(f.detail)) !== (f.also === ALSO) || ("also" in f && f.also !== ALSO)))]).filter(([, a, b]) => a.length || b.length);
ok("  and beside each penalty it names, that it is a restricted practice too and what else can follow, but not where the margin is more than the account has or no ladder is recorded; ask troid gives the clauses' own page and date", !also.length && !plan(["1step", 120, 1, 0]).findings.some((f) => "also" in f || (f.sources || []).some((c) => /9\.1\(f\)/.test(c.document || ""))) && plan(["1step", 70, 1, 0]).findings.find((f) => f.severity === "penalty").sources.some((c) => c.document === "Bitfunded Terms of Use 9.1(f), 10.2" && c.read_on === "2026-12-28" && /terms-of-use/.test(c.url)), also.slice(0, 3));
const named = (p, m, o, t) => at(p, m, o, t).findings.map((f) => f.rule).filter((r) => /^RTP s\.[23]/.test(r)).join();
const S23 = [[70, 3, 0], [20, 4, 80], [20, 0, 80], [20, 4, 50], [70, 0, 0], [70, 1, 0], [97, 3, 0], [70, 0, 60], [20, 4, 0], [45, 3, 45], [60, 0, 20]], S3 = [[10, 4, 0], [20, 3, 20], [30, 0, 20], [20, 1, 0], [0, 4, 0]];
ok("  a finding that gives a step names the section that counts all of them together (s.3) beside the steps' own (s.2); what only the count says names s.3, and one trade's majority s.2", S23.every((x) => named("1step", ...x) === "RTP s.2, s.3") && S3.every((x) => named("1step", ...x) === "RTP s.3")
   && named("1step", 60, 1, 0) === "RTP s.3,RTP s.2" && named("1step", 0, 1, 0) === "RTP s.3", [...S23, ...S3, [60, 1, 0]].map((x) => [x, named("1step", ...x)]));
const asks = (fs) => fs.map((f) => (f.detail.match(/(?:is known: give )?(total_margin_pct_of_capital.*?)\.?$/) || [])[1]).filter(Boolean), BOTH = PLANS.map((x, i) => [x, asks(srv.plans[i].findings), plan(x).findings.filter((f) => /Concentration/.test(f.rule)).map((f) => f.needs).filter((n) => /^total_/.test(n || "") && !/, as a number$/.test(n))]).filter(([, b, a]) => a.length || b.length);
// "that figure again, alone, if it is already all of them together": this trade's, unless a total under it was given, which can't be
const tail = (s) => s.split(". If ")[1] || "", wants = ([, m, , t]) => (m <= 0 || (t > 0 && t < m) ? /^$/ : new RegExp(`^${String(+m.toFixed(5)).slice(0, 4).replace(".", "\\.")}[\\d.]*% is already all of them together, give it there alone, without margin_pct_of_capital$`));
ok("  and both ask for the total, in the same plans, the same way: every position's margin, this trade's in it, as a percent of the account", BOTH.length > 50 && BOTH.every(([x, b, a]) => a.length === 1 && b.length === 1 && tail(a[0]) === tail(b[0]) && wants(x).test(tail(a[0].replace("12.13", "12.12")))
   && a[0].startsWith("total_margin_pct_of_capital: the margin of every open position together, this trade included, as a percent of the account")) && asks(at("1step", 45, 3, 30).findings).length === 1 && !asks(at("1step", 97, 3, 0).findings).length && !asks(at("1step", 96, 3, 0).findings).length && asks(at("1step", 0, 4, 0).findings).length === 1, BOTH.filter(([x, b, a]) => !(a.length === 1 && b.length === 1 && tail(a[0]) === tail(b[0]) && wants(x).test(tail(a[0])))));
ok("the MCP server: a plan with one open, or with how many not given, says it was checked as the only open position; 60% with three open is no single trade's majority; 70% with three open is a \"50% payout penalty\" only if it is all of theirs", /Checked as the only open position\. Bitfunded counts the margin of every open position together, and this product's ladder starts at 65%\./.test(said("1step", 20, 0, 0)) && at("1step", 20, 0, 0).clear
   && said("1step", 20, 1, 0) === said("1step", 20, 0, 0) && said("1step", 70, 1, 0) === said("1step", 70, 0, 0) && !/majority/.test(said("1step", 60, 3, 0)) && !at("1step", 60, 3, 0).clear && /^Margin at 70% of the account, if that is all 3 together, is in a range the firm gives as "50% payout penalty"\..* If it is this trade alone, the others add to it and the penalty can be higher/.test(said("1step", 70, 3, 0)) && /if that is both together, .* the other adds to it/.test(said("1step", 70, 2, 0))
   && /^Margin at 97% of the account, whether that is this trade alone or all 3 together, is in a range the firm gives as "70% payout penalty"\./.test(said("1step", 97, 3, 0)) && /^The total given, 20%, is less than this one trade's own 60%/.test(said("1step", 60, 0, 20))
   && /Checked as the only open position\./.test(srv.bare.findings.map((f) => f.detail).join(" ")) && srv.bare.clear, [srv.bare, said("1step", 20, 0, 0), said("1step", 60, 3, 0), said("1step", 70, 3, 0)]);
ok("  two open: \"the other uses\"; just under a step, it isn't rounded onto it; a total no larger than the one trade is asked about first; over 100% is more than the account has; no margin given is said",
   /If that is one trade and the other uses the same, together they use 80%/.test(said("1step", 40, 2, 0)) && /together they use 64\.9998%, under the 65%/.test(said("1step", 21.6666, 3, 0)) && /^The total given, 45%, is no more than this one trade's margin, so it leaves nothing for the others\. /.test(said("1step", 45, 3, 45))
   && /If 45% is already all of them together, give it there alone, without margin_pct_of_capital\./.test(said("1step", 45, 3, 45)) && /^Margin at 120% of the account, all open positions together, is more than the account has\./.test(said("1step", 20, 4, 120))
   && at("1step", 0, 4, 0).clear && /No margin given, so concentration isn't checked\./.test(said("1step", 0, 4, 0)), ["40x2", "21.67x3", "45x3", "20x4=120", "0x4"].map((_, i) => said("1step", ...[[40, 2, 0], [21.6666, 3, 0], [45, 3, 45], [20, 4, 120], [0, 4, 0]][i])));
ok("  one trade above half the margin and under the first step: clear, with the firm's own example said; at half, not", at("1step", 60, 1, 0).clear && /"the majority of account margin" in a single trade, fees included/.test(said("1step", 60, 1, 0))
   && at("instant", 52, 1, 0).clear && /under the 55% where/.test(said("instant", 52, 1, 0)) && !/majority/.test(said("1step", 50, 1, 0)) && !/majority/.test(said("1step", 70, 1, 0)), said("1step", 60, 1, 0));
ok("the MCP server: a figure that isn't a number is said, never read as none given and clear; more than 5 open is a breach; a hold just past the limit is never \"10.0 days exceeds\"", !srv.vague.clear && /^Can't be read as given: this trade's margin\./.test(srv.vague.findings.filter((f) => f.severity === "warning")[0].detail) && !srv.past.clear
   && ["RTP s.1", "RTP s.3"].every((r) => srv.past.findings.some((f) => f.rule === r && f.severity === "breach")) && /^Position held 10\.004 days exceeds the 10-day maximum/.test(srv.past.findings[0].detail) && srv.ten.clear, [srv.vague, srv.past, srv.ten]);
// each read clear until 2026-12-29, but the last: a total or a hold that isn't a number, a minus; two margins at once are named together, and nothing else is said of a margin not given
const LOST = [["the total margin", "the margin isn't fully checked", "RTP s.2"], ["how many days it is held", "the hold limit isn't checked", "RTP s.1"], ["how many days it is held", "the hold limit isn't checked", "RTP s.1"],
  ["how many trades are closed this stage", "whether there are enough for a payout isn't checked", "RTP s.4"], ["how many accounts there are of one size", null, "FAQ; ToU 6.3"],      // any number of challenges is allowed: said, and the plan is still clear
  ["how many are open", "neither the limit of 5 open positions nor the margin of all of them together is checked", "RTP s.2, s.3"], ["this trade's margin and the total margin", "the margin isn't fully checked", "RTP s.2"],
  // and a whole number of 400 digits, which no float holds: the call failed until 2026-12-29
  ["how many are open", "neither the limit of 5 open positions nor the margin of all of them together is checked", "RTP s.2, s.3"], ["how many accounts there are of one size", "the limit on funded accounts of one size isn't checked", "FAQ; ToU 6.3"]];
ok("the MCP server: a total, a hold, a count of closed trades, of funded accounts or of open positions that can't be read is said with its rule, and the plan isn't clear", srv.lost.length === LOST.length && srv.lost.every((r, i) => { const [name, what, rule] = LOST[i], f = r.findings.filter((x) => x.severity !== "info");
   if (!what) return r.clear && f[0].severity === "ok" && r.findings.some((x) => x.severity === "info" && x.rule === rule && x.detail === `Can't be read as given: ${name}. Several challenges are allowed, so it doesn't change this answer; only one Trader Stage account per account size can be active at a time.`);
   return !r.clear && f.length === 1 && f[0].severity === "warning" && f[0].rule === rule && f[0].detail === `Can't be read as given: ${name}. So ${what}, and the plan isn't clear until ${/ and /.test(name) ? "they are given as numbers" : "it is given as a number"}, 0 or more.` && /No margin given/.test(JSON.stringify(r.findings)) === ![0, 5, 6, 7].includes(i); }), srv.lost);
const wrongT = TABLE.flatMap(([x, clear, sev, rule, ...says], i) => [["ask troid", RC("check_compliance", { firm: "bitfunded", product: "1step", ...x }, "live")], ["the MCP server", srv.table[i]]].filter(([, r]) => { const f = r.findings.filter((y) => y.severity !== "info" && y.severity !== "ok");
  return r.clear !== clear || (clear ? f.length || (sev && !r.findings.some((y) => y.severity === sev && y.rule === rule && y.detail === says[0])) : f.length !== 1 || f[0].severity !== sev || f[0].rule !== rule || (says.length === 1 ? f[0].detail !== says[0] : !says.every((w) => f[0].detail.includes(w)))); }).map(([who, r]) => [who, x, r.clear, r.findings[0]]));
ok(`the rules a plan is held to, at the limit and past it, in both servers (${TABLE.length} plans): days held by asset, closed trades before a payout, funded accounts of one size, bots and signals, 5 open`, !wrongT.length, wrongT.slice(0, 4));
{ const older = (x) => RC("check_compliance", { firm: "bitfunded", product: "1step", accounts_at_this_level: 2, ...x }, "live").findings.find((f) => /^2 accounts/.test(f.detail)).sources.map((c) => c.document + ", " + c.read_on);
  ok("  two challenges of one size: ask troid cites the FAQ, the Terms and the older Terms, each with the day it was read; funded accounts, only the first two", older({}).join(" | ") === "Bitfunded Terms of Use, 2026-12-24 | Bitfunded FAQ, 2026-12-28 | Bitfunded Terms of Use before 8 December 2026, 2026-09-21" && older({ product: "trader_1step" }).length === 2, [older({}), older({ product: "trader_1step" })]); }
ok("the MCP server's caveat never calls a check troid made one it can't make", /A finding marked info is information, and where troid can't check a rule from the inputs it says so\./.test(srv.bare.caveat), srv.bare.caveat);
ok("  its size_trade: a size the budget cut that is still past the first step is a BLOCK, never only a REDUCE", srv.cut.verdict === "BLOCK" && srv.cut.margin_pct_of_equity > 65 && srv.cut.risk < 3000 && srv.cut.reasons.length === 1 && srv.cut.notes.some((n) => /^Cut from \$3,000\.00 to /.test(n)), srv.cut);
// what an asset is
const tier = handler._assetClass, sets = (o) => Object.fromEntries(Object.entries(o).map(([k, xs]) => [k, k === "QUOTED_IN" || k === "MAJORS" ? xs : [...xs].sort()])), misread = Object.entries(WRITTEN).flatMap(([want, xs]) => xs.map((x) => [x, want, String(tier(x)), String(srv.tiers[NAMES.indexOf(x)])])).filter(([, w, a, b]) => a !== w || b !== w);
ok(`what an asset is, however its name is written (${Object.values(WRITTEN).flat().length} names), in both servers: one of the ten, other crypto, a traditional pair, a coin nothing names, or not placed`, !misread.length, misread);
ok("  the ten are the firm's, in its order; no name is on two lists, or twice on one", LISTS.MAJORS.join() === "BTC,ETH,BNB,XRP,SOL,TRX,HYPE,ZEC,DOGE,ADA" && ["XAU", "XAG", "TSLA"].every((x) => LISTS.TRADFI.includes(x)) && new Set(LISTED.map(([, b]) => b)).size === LISTED.length, LISTED.map(([, b]) => b).filter((b, i, all) => all.indexOf(b) !== i));
ok("  both servers have the same lists", JSON.stringify(sets(srv.lists)) === JSON.stringify(sets(LISTS)), Object.keys(LISTS).filter((k) => JSON.stringify(sets(srv.lists)[k]) !== JSON.stringify(sets(LISTS)[k])));
{ const off = PLAIN.filter(([want, x], i) => tier(x) !== want), two = NAMES.map((x, i) => [x, tier(x), srv.tiers[i]]).filter(([, a, b]) => a !== b);
  ok(`  every listed name as venues write it (${PLAIN.length}) is what its list says`, PLAIN.length > 10000 && !off.length, off.slice(0, 12));
  ok(`  and both read ${NAMES.length} names alike, the odd ones too`, !two.length, two.slice(0, 12)); }
ok("  a name that isn't text is read as text, and nothing as nothing", [[null, null], [undefined, null], [123, null], [{}, null], [["BTC"], "major"]].every(([x, want]) => tier(x) === want));
{ const u = JSON.parse(require("fs").readFileSync(path.join(ROOT, "firms.json"), "utf8"))._asset_universe.groups, TIER = { "Major Crypto Assets": "major", "Minor Crypto Assets": "minor", "Traditional Trading Pairs": "tradfi" };
  const rows = u.flatMap((g) => g.symbols.flatMap(({ sym, listed_by: { bitfunded: b } }) => { const want = b ? TIER[(/\((.+)\)/.exec(b.as_listed) || [])[1]] : g.group === "crypto" ? "minor" : "tradfi"; return [sym, ...(b ? [b.as_listed] : []), sym + "/USD"].map((x) => [x, want, handler._assetClass(x)]); }));
  ok(`  every asset a firm's page names (${u.flatMap((g) => g.symbols).length}, firms.json) has the class Bitfunded's page gives it, or its group's`, rows.length > 15 && rows.every(([, want, got]) => want && got === want), rows.filter(([, want, got]) => got !== want)); }
ok("  the MCP server's asset_class says what isn't checked, with the three limits, or a coin's two, never a guess", JSON.stringify(srv.classed) === JSON.stringify(["major", "minor", "tradfi", `not checked: troid can't tell what kind of asset "META" is. The hold limit is ${LIMITS}. To check it, give ${NAME_IT}.`, ...["", " "].map(() => `not checked: no asset given. The hold limit is ${LIMITS}. To check it, give ${NAME_IT}.`), `not checked: troid can't tell which coin "OGN coin" is. The hold limit is ${COINS}. To check it, give ${NAME_COIN}.`]), srv.classed);
// what a plan leaves out
// each server's findings about it, whole: what the test of the margin and of the closed trades holds is left out here
const PRODUCTS = (list) => list.split(", ").sort().join(), ASIDE = /^(Checked as the only open position|More than half of|No concentration ladder|troid hasn't recorded|Margin at|\d+ closed trades?|\d+ accounts of one size)/;
const gapsOff = GAPS.flatMap(([{ product = "1step", ...x }, clear, sev, rule, detail, needs], i) => {
  const a = RC("check_compliance", { firm: "bitfunded", ...(product ? { product } : {}), ...x }, "live"), m = srv.gaps[i], list = [].concat(needs || []), asked = list.join(", ").replace(/, ([^,]*)$/, (z, y) => (list.length > 1 ? " and " + y : z));
  const mine = (r) => r.findings.filter((f) => (needs === "product" ? /^No product given/.test(f.detail) : f.rule !== "ToU 9.1(b)" && f.severity !== "ok" && !ASIDE.test(f.detail))), rows = (fs) => fs.map((f) => [f.severity, f.rule, f.detail]);
  const want = detail ? [[sev, rule, detail]] : [], both = /^(which asset|.*so the hold limit isn't known)/.test(detail || "");
  const notDays = both ? [["info", "RTP s.1", "Not given, so not checked: how many days it is held (the hold limit)."]] : [];      // the asset is there, its days aren't
  const fa = mine(a), fm = rows(mine(m)).filter(([, , d]) => !/^\d+ (closed|accounts)/.test(d));
  const tail = needs === "product" ? "" : needs ? ` To check ${(detail.match(/\(the limit|\(whether|\(the hold/g) || []).length > 1 ? "them" : "it"}, give ${asked}.` : "";
  // the MCP server says what to give in the sentence, and names the margin's section its own way
  const named = needs !== "product" ? fm : fm.map(([s1, r1, d1]) => { const [d2, given] = d1.split(" To check another, give profile: "); return [s1, r1.replace("RTP s.2, s.3", "RTP, Excessive Risk Concentration"), PRODUCTS((given || "").replace(/\.$/, "")) === PRODUCTS(Object.keys(FJ.products).join(", ")) ? d2 : d1]; });
  const rightNeeds = fa.every((f) => (needs === "product" ? f.needs === "product: " + Object.keys(FJ.products).join(", ") : (f.needs || "") === (notDays.length && f.detail === notDays[0][2] ? "hold_days" : list.join(", "))));
  const sourced = needs === "product" && sev === "info" ? true : fa.every((f) => f.sources.length && f.sources.every((c) => /Restricted Trading Practices|FAQ|Terms of Use/.test(c.document) && /^2026-/.test(c.read_on) && c.url));
  return [["ask troid", a.clear, rows(fa), [...want, ...notDays], rightNeeds && sourced], ["the MCP server", m.clear, named, [...want.map(([p, q, d]) => [p, q, d + tail]), ...notDays.map(([p, q, d]) => [p, q, d + " To check it, give hold_days."])], true]]
    .filter(([, c, got, w, fine]) => c !== clear || JSON.stringify(got) !== JSON.stringify(w) || !fine).map((y) => [x, ...y]); });
ok(`a plan with no asset, one troid can't place, or without its days, its count, its closed trades, its accounts or its product (${GAPS.length} plans): said whole in both servers, clear or not, and what to give`, !gapsOff.length, gapsOff.slice(0, 3));
{ const twice = GAPS.concat(PLANS.map((x) => [x])).flatMap(([x]) => (Array.isArray(x) ? plan(x) : RC("check_compliance", { firm: "bitfunded", ...x, product: x.product === null ? undefined : x.product || "1step" }, "live")).findings).filter((f) => new Set((f.sources || []).map((c) => JSON.stringify(c))).size !== (f.sources || []).length);
  ok("  and no finding of ask troid's gives the same source twice", !twice.length, twice.slice(0, 2)); }
{ const asks1 = (p, o) => [plan([p, 0, o, 0]).findings.find((f) => /^No margin given/.test(f.detail)).needs, (at(p, 0, o, 0).findings.find((f) => /^No margin given/.test(f.detail)).detail.match(/ To check it, give (\w+)\.$/) || [])[1]];
  ok("  no margin given: one open asks for this trade's, several or no count for all of them together, and the Express and the funded accounts for neither", [["1step", 1, "margin_pct_of_capital"], ["instant", 1, "margin_pct_of_capital"], ["1step", 4, "total_margin_pct_of_capital"], ["1step", 0, "total_margin_pct_of_capital"]].every(([p, o, k]) => { const [a, b] = asks1(p, o); return a.startsWith(k + ": ") && b === k; })
     && [["express", 1], ["trader_1step", 4]].every(([p, o]) => asks1(p, o).every((x) => x === undefined)), [asks1("1step", 1), asks1("express", 1)]); }
// what a trade can't be sized from
const HINT = ": give stop, or leave it out and give stop_pct", bare = (r) => (r.error ? { ...r, error: r.error.replace(HINT, "") } : r);
const sizedOff = TRADES.flatMap(([a, , want], i) => [["ask troid", bare(RC("size_trade", { firm: "bitfunded", product: "1step", ...a }, "live"))], ["the MCP server", srv.trades[i]]].filter(([, r]) => (want === null ? r.verdict !== "OK" || !(r.quantity > 0) : r.verdict || !(want instanceof RegExp ? want.test(r.error || "") : (r.error || "").startsWith(want)))).map(([who, r]) => [who, a, r.error || r.verdict, r.quantity]));
ok(`a trade with no stop, or a figure that is zero, under it, not a number or in words (${TRADES.length} trades): an error that names each in both servers, never "OK" without a size`, !sizedOff.length, sizedOff.slice(0, 5));
const costsOff = COSTS.map(([x, want], i) => [x, want, srv.costs[i]]).filter(([, want, r]) => (want === null ? r.error || !(r.quantity > 0) : r.error !== want));
ok(`  the MCP server's asset_cost too (${COSTS.length})`, !costsOff.length, costsOff.slice(0, 5));
{ const one = (x) => { const r = RC("size_trade", { firm: "bitfunded", product: "1step", ...LONG, day_start: 100000, ...x }, "live"); return r.error || [r.verdict, r.quantity, r.margin].join(); }, same = one({});
  ok("  ask troid still reads a figure written as text, a side or a margin mode in other words, and a stop as a percent; a stop of 100% below has no price", [{ entry: "60,000" }, { stop: " 59000 " }, { leverage: "5" }, { risk_pct: ".5" }, { risk_pct: "5e-1" }, { entry: " 60000.0" }, { side: "Buy" }, { side: "LONG" }, { side: undefined }, { side: " " }, { margin_mode: "Cross" }, { margin_mode: "" }, { target_r: "" }, { leverage: " " }, { risk_pct: "" }, { budget_cap_pct: "" }].every((x) => one(x) === same) && one({ side: "sell", stop: 61000 }) === one({ side: "short", stop: 61000 })
     && /^OK,/.test(one({ stop: undefined, stop_pct: 1.5 })) && one({ stop: undefined, stop_pct: 100 }) === "stop_pct must be under 100 on a long (got 100): the stop would be at zero or below" && one({ stop: undefined, stop_pct: "1.5%" }) === 'stop_pct must be a number above zero (got "1.5%")'
     && one({ stop: undefined }) === "stop must be a number above zero (got nothing): give stop, or stop_pct" && one({ stop: "1.5%" }) === 'stop must be a number above zero (got "1.5%")' + HINT && one({ stop: 0, stop_pct: 1.5 }) === "stop must be a number above zero (got 0)" + HINT && /^OK,/.test(one({ side: "short", stop: undefined, stop_pct: 120 })), [same, one({ side: "Buy" }), one({ stop: undefined, stop_pct: 100 })]);
  const NONE = /^no budget left — max drawdown already breached\.?$/i, reasons = (r) => (r.verdict === "BLOCK" ? r.reasons : [r.error || r.verdict]), spent = SPENT.map((x, i) => [reasons(RC("size_trade", { firm: "bitfunded", product: "1step", ...LONG, equity: 90000, day_start: 90000, ...x }, "live")), reasons(srv.trades[TRADES.length + i])]);
  ok("  an account with nothing left is told so, in both, and nothing else where the trade can't be read", spent.every(([a1, b1], i) => [a1, b1].every((r) => NONE.test(r[r.length - 1]) && r.length === (i === 2 ? 2 : 1))) && spent[2].every((r) => /^stop (is )?at or above entry on a long\.?$/i.test(r[0])), spent);
  const mode = (margin_mode) => RC("size_trade", { firm: "bitfunded", product: "1step", ...LONG, day_start: 100000, leverage: 5, margin_mode }, "live").notes.join(" ");
  ok("  ask troid reads isolated however it is written, and never as cross", ["Isolated", " ISOLATED ", "isolated-margin", "Isolated Margin"].every((x) => mode(x) === mode("isolated")) && /isolated/.test(mode("isolated")) && !/isolated/.test(mode("cross")) && mode("cross") === mode("") && mode("cross") === mode("Crossed"), [mode("Isolated"), mode("cross")]);
  const other = RC("size_trade", { firm: "ftmo", product: "1step", ...LONG, stop: 0, leverage: "5x" }, "live");
  ok("  a firm troid doesn't cover is the whole answer: nothing of the trade's figures beside it", /^unknown firm/.test(other.error) && !/stop|leverage/.test(other.error), other);
  const refused = ["", undefined, "long"].map((side) => RC("size_trade", { firm: "bitfunded", product: "1step", ...LONG, day_start: 100000, side, stop: 61000 }, "live"));
  ok("  a stop on the wrong side of the entry, with no side given: ask troid says that long was its own reading", refused.every((r) => r.verdict === "BLOCK" && r.reasons.join() === "stop at or above entry on a long") && refused.map((r) => /^side long — troid's default, not an input you gave$/.test((r.assumptions || [])[0] || "")).join() === "true,true,false", refused.map((r) => r.assumptions));
  const said1 = (side) => (RC("size_trade", { firm: "bitfunded", product: "1step", ...LONG, day_start: 100000, side }, "live").assumptions || []).filter((x) => /^side long/.test(x));
  ok("  and a trade sized with no side given says that long was troid's default, once; given, it says nothing of it", [undefined, null, "", " "].every((side) => said1(side).join() === "side long — troid's default, not an input you gave") && !said1("long").length && !said1("BUY").length, [said1(""), said1("long")]);
  const over = srv.trades[srv.trades.length - 1];
  ok("  the MCP server blocks a leverage over the firm's 5x, and says so", over.verdict === "BLOCK" && over.reasons.join() === "Leverage 6x exceeds the 5.0x firm cap.", over);
  const isolated = (margin_mode) => srv.trades[TRADES.length + SPENT.length + AIMS.length + ISOLATED.indexOf(margin_mode)].circuit_breakers.margin_mode;
  ok("  the MCP server reads isolated however it is written too", ISOLATED.every((x) => isolated(x) === "isolated"), ISOLATED.map(isolated));
  const aims = AIMS.map(([, want], i) => [want, srv.trades[TRADES.length + SPENT.length + i]]);
  ok("  the MCP server refuses a target on the losing side of the entry", aims.every(([want, r]) => (want ? r.error === want : r.verdict === "OK" && r.rr === 2)), aims.map(([w, r]) => [w, r.error, r.rr])); }
// targets, in both servers
{ const aimed = (v, all) => all.map(([side, entry, stop, target_r]) => { const r = RC("size_trade", { firm: "bitfunded", product: "1step", quota: 100000, equity: 100000, day_start: 100000, side, entry, stop, target_r }, v), row = (s) => r.working.find((w) => w.step === s).value;
    return { target: r.target, shown: row("target"), says: r.notes.filter((n) => /target/.test(n)), adds: r.quantity * (row("stop distance") + row("fee per unit")) / r.loss_at_stop }; });
  const live = aimed("live", [...TARGETS, ...GRID]), n = TARGETS.length, far = (i) => [i < n ? TARGETS[i] : GRID[i - n], live[i], srv.aimed[i]];
  const off = TARGETS.map((x, i) => [x, live[i].target, live[i].shown, srv.aimed[i][0]]).filter(([x, a, shown, b]) => a !== x[4] || b !== x[4] || shown !== (x[4] == null ? "none above zero" : x[4]));
  ok(`a target has the decimals its coin needs, the same in both servers (${n} trades, those it was found on first)`, !off.length, off);
  const never = (r, most) => `This target can't be reached: ${r}R below the entry is at or under zero, and no price is. With this stop a short can gain less than ${most}R, before fees.`;
  const never_off = [[0.9, 2, 1.25], [0.75, 2, 2], [0.7, 2.5, 2.5], [0.905, 1.235, 1.235], [0.81, 1.618, 1.613], [0.204, 617.1, 509], [0.4, 3.333333, 3], [0.9, 1.333333, 1.25], [0.7, 1.333334, 1.333334]].map(([stop, r, most]) => [never(r, most), TARGETS.findIndex((x) => x[2] === stop && x[3] === r)]).filter(([want, i]) => live[i].says.join() !== want || srv.aimed[i][2].join() !== want || srv.aimed[i][1] !== null);
  ok("  a short's target at or under zero: no price and no reward-to-risk, and both say in the same words that it can't be reached, and how far a short can go: never above the R it was given", !never_off.length, never_off.map(([want, i]) => [want, live[i], srv.aimed[i]]));
  const wrong = GRID.map((x, j) => { const [side, entry, stop, r, exact, most_r] = x, a = live[n + j], b = srv.aimed[n + j], d = Math.abs(entry - stop), cents = Math.round(exact * 100) / 100;
    if (a.target !== b[0] || a.says.join() !== b[2].join()) return ["the servers differ", x, a, b];
    if (exact > 0 && !(Math.abs(b[1] - r) <= 0.005 + 1e-9)) return ["the reward-to-risk isn't the R given", x, a, b];
    if (exact <= 0) return a.target === null && a.says.join() === never(r, most_r) && b[1] === null ? null : ["at or under zero, and not said so", x, a, b];
    const most = Math.min(d, r * d, exact) / 100 * (1 + 1e-6), tie = Math.abs(Math.abs(exact - cents) - 0.005) < 1e-9;
    return a.says.length || (side === "long" ? a.target <= entry : a.target >= entry) || Math.abs(a.target - exact) > most ? ["not the target", x, a, b]
      : Math.abs(cents - exact) <= most && !tie && a.target !== cents ? ["cents were close enough", x, a, b] : null; }).filter(Boolean);
  ok(`  over ${GRID.length} trades from $77,872 to $0.000000512: the same in both, on its own side of the entry, within a hundredth of the stop distance, and in cents wherever those are`, GRID.length > 1000 && !wrong.length, wrong.slice(0, 3));
  const adds = live.map((x, i) => [i, x.adds]).filter(([, x]) => !(Math.abs(x - 1) < 0.002));
  ok("  and the stop distance and the fee per unit in ask troid's working are fine enough to give its size back: 0.00001234 with a stop at 0.000012 showed 0 for both", !adds.length, adds.slice(0, 3).map(([i, x]) => [far(i), x]));
  ok("  staged and patched ask troid the same", ["candidate", "patch"].every((v) => JSON.stringify(aimed(v, TARGETS)) === JSON.stringify(live.slice(0, n))));
  ok("  a target given to the MCP server as a price comes back as it was given, in cents where those are close enough, with its own reward-to-risk", OWN_TARGETS.every(([, e, stop, t], i) => srv.own[i][0] === (t === 61234.567 ? 61234.57 : t)
     && Math.abs(srv.own[i][1] - Math.abs(t - e) / Math.abs(e - stop)) <= 0.005 + 1e-9 && !srv.own[i][2].length), srv.own);
  ok("  and with none given it says nothing of one", srv.aimless.every(([t, rr, said]) => t === null && rr === null && !said.length), srv.aimless);
  // not on Bitfunded's 1-Step alone, nor on cross margin alone
  const right = ([up, down]) => up[0] === 0.0833 && !up[2].length && down[0] === null && down[2].join() === never(2, 1.25);
  ok(`  the same on every profile the MCP server has, cross and isolated (${srv.each.length})`, srv.each.length >= 16 && srv.each.every(([, , ...x]) => right(x) && x[0][1] === 2 && x[1][1] === null), srv.each.filter(([, , ...x]) => !right(x)));
  const every = Object.entries(JSON.parse(require("fs").readFileSync(path.join(ROOT, "firms.json"), "utf8"))).filter(([k, f]) => !k.startsWith("_") && f.products).flatMap(([firm, f]) => Object.keys(f.products).flatMap((product) => ["cross", "isolated"].map((margin_mode) => [firm, product, margin_mode])))
    .map(([firm, product, margin_mode]) => [firm, product, margin_mode, ...[["long", 0.0821, 0.0815], ["short", 0.5, 0.9]].map(([side, entry, stop]) => RC("size_trade", { firm, product, quota: 100000, equity: 100000, day_start: 100000, side, entry, stop, target_r: 2, margin_mode }, "live"))]);
  const sized = every.filter(([, , , a]) => a.verdict === "OK" || a.verdict === "REDUCE"), missed = sized.filter(([, , , ...x]) => !right(x.map((r) => [r.target, null, r.notes.filter((n) => /target/.test(n))])));
  ok(`  and on every firm and product ask troid sizes, cross and isolated (${sized.length} of ${every.length}, ${new Set(sized.map(([f]) => f)).size} firms)`, sized.length >= 16 && new Set(sized.map(([f]) => f)).size >= 3 && !missed.length, missed.map(([f, p, m, a, b]) => [f, p, m, a.target, b.target, b.notes])); }
{ const md = require("fs").readFileSync(path.join(ROOT, "mcp", "README.md"), "utf8"), tools = [...require("fs").readFileSync(path.join(ROOT, "mcp", "server.py"), "utf8").matchAll(/^@mcp\.tool\(\)\ndef (\w+)/gm)].map((m) => m[1]), rows = [...md.matchAll(/^\| `(\w+)` \|/gm)].map((m) => m[1]);
  ok("mcp/README.md's table lists every tool the server has, once", tools.length === 7 && JSON.stringify([...tools].sort()) === JSON.stringify([...rows].sort()), { tools, rows });
  const row = (t) => md.split("\n").find((l) => l.startsWith(`| \`${t}\` |`)) || "";
  ok("  an asset troid can't place is \"not checked\", a plan's missing figures are named as not checked, all but the one it can't tell from a no, and the ATR multiple is the one that keeps fees under 5%", /one troid can't place is "not checked", with the limits it could have \|$/.test(row("asset_class")) && /, and names what wasn't given as not checked, except bots and purchased signals, which are taken as not used unless you say so \|$/.test(row("check_compliance"))
     && /the ATR multiple that keeps them under 5% \|$/.test(row("asset_cost")) && Object.keys(srv.costs[0]).includes("min_atr_multiple_for_5pct_drag"), ["asset_class", "check_compliance", "asset_cost"].map(row)); }
const NOT_SEEN = ["Copied, mirrored or coordinated trading is prohibited, between accounts, between traders or with any third-party account. troid cannot check this from the inputs.",
  "Opposite positions on the same asset are prohibited, within one account or across accounts, such as a long on one and a short on another. troid cannot check this from the inputs."];
ok("what no plan shows is said on every one, in both servers, in the Terms' own reach (9.1(b)): between accounts, between traders, any third party's; one account or several", [plan(["1step", 20, 1, 0]), at("1step", 20, 1, 0)].every((r) =>
   JSON.stringify(r.findings.filter((f) => f.rule === "ToU 9.1(b)").map((f) => [f.severity, f.detail])) === JSON.stringify(NOT_SEEN.map((d) => ["info", d]))), at("1step", 20, 1, 0).findings);
ok("a product neither knows by that name (\"1-Step\", \"Instant\") is an error in both, never a clear plan", srv.odd.every((r) => /^unknown profile\. options: 1step/.test(r.error || "")) && ["live", "candidate", "patch"].every((v) =>
   ["1-Step", "Instant"].every((p) => /^unknown product for Bitfunded\. options: 1step/.test(plan([p, 60, 1, 0], v).error || ""))), [srv.odd, plan(["1-Step", 60, 1, 0])]);
ok("the MCP server's rule sentences are firms.json's, word for word, and its explain_rule states each", Object.keys(srv.rules).length === 7 && Object.entries(srv.rules).every(([k, x]) => x === FJ[k])
   && Object.entries(TOPIC5).every(([t, ks]) => ks.every((k) => srv.topics[t].explanation.includes(FJ[k]))), srv.topics);
const P0 = FJ.provenance, cites = (k) => { const d = [...new Set(P0.fields[k].src.map((id) => P0.sources[id].read_on))].sort(); return `${P0.fields[k].section}, read ${d.length > 1 ? d.slice(0, -1).join(", ") + " and " : ""}${d.at(-1)}`; };
ok("  each with the document it is in and every day troid read it, as firms.json has them", Object.entries(TOPIC5).every(([t, ks]) => JSON.stringify(srv.topics[t].sources) === JSON.stringify(ks.map(cites))), Object.keys(TOPIC5).map((t) => srv.topics[t].sources));
ok("  and its tools' descriptions name the topics and say what each figure is: this trade counted in, percent of the account, and that several open with one trade's margin isn't clear", [...Object.keys(TOPIC5), "cross"].every((t) => new RegExp(`\\b${t}\\b`).test(srv.docs[0])) && ["open_trades: open positions at once, this trade included; 0 if not known.", "margin_pct_of_capital: this trade's margin, as a percent of the account.",
   "total_margin_pct_of_capital: the margin of every open position together, this trade included, as a percent of the account.", "a plan with several open and only one trade's margin isn't clear."].every((x) => srv.docs[1].replace(/\s+/g, " ").includes(x)), srv.docs);
const four = ["concentration", "payouts", "kyc", "earlier_challenges", "restricted_practices"], texts = four.map((t) => [srv.topics[t].explanation, RC("explain_rule", { topic: t }, "live").explanation]);
ok("and on the topics new that day it explains exactly what ask troid explains", texts.every(([x, y]) => x === y), texts.filter(([x, y]) => x !== y));
// the help centre's Margin Mode page: 'Bitfunded has two different margin modes: "Isolated" and "Cross" margin modes. Users are free to use either margin mode.' (read 2026-12-30)
{ const field = P0.fields.margin_modes || { src: [] }, page = P0.sources[field.src[0]] || {}, from = `help centre, Margin Mode, read ${page.read_on}`, says = { leverage: `Bitfunded lets the trader use either, cross or isolated (${from}).`, cross: `(Bitfunded lets the trader use either, cross or isolated: ${from};` };
  const both = Object.keys(says).map((t) => [t, srv.modes[t], RC("explain_rule", { topic: t }, "live")]);
  ok("leverage and cross margin: both servers say, in the same words, that Bitfunded lets the trader use either margin mode, with the page and its read date; neither says troid has no source for it, and ask troid lists the page",
     FJ.margin_modes.join() === "cross,isolated" && /\/margin-mode$/.test(page.url) && both.every(([t, m, a]) => [m, a.explanation].every((x) => x.includes(says[t]) && !/no recorded source/.test(x))
       && a.sources.some((s) => /^margin modes: /.test(s.rule) && s.document_section === field.section && s.read_on.join() === page.read_on && s.urls.join() === page.url)), both); }
const blk = srv.sized.map((b) => b.reasons.filter((x) => /^Margin is/.test(x)));
ok("the MCP server blocks a size from its product's own first step: 55% on Instant, 65% on the others, 65% itself too", !blk[0].length && blk[1].length === 1 && /start at 55% on this product, all open positions together \(Restricted Trading Practices s\.2, s\.3\)\.$/.test(blk[1][0]) && srv.sized[1].verdict === "BLOCK"
   && blk[2].length === 1 && /start at 65% on this product/.test(blk[2][0]) && !blk[3].length && srv.edge.verdict === "BLOCK" && srv.edge.reasons.some((x) => /^Margin is 65% of capital/.test(x)), [srv.sized, srv.edge.reasons]);
ok("  and Flex, the Express and funded accounts from 65%, saying whose line that is", blk.slice(4).every((b, i) => srv.sized[i + 4].verdict === "BLOCK" && b.length === 1
   && /start at 65% on the 2-Step and 1-Step .*troid hasn't recorded which of the firm's ladders applies to this profile, and blocks at that one\.$/.test(b[0])), blk.slice(4));

// a trade's own margin already on a step (the owner, 2026-12-29): the MCP server blocks it; ask troid keeps the verdict it had and
// says so in a note, on the same trades and at the same share. The server doesn't cut a size above equity, ask troid does (to 100%)
{ const noted = [0, 0], off = [], shares = (r, rx) => r.map((t) => rx.exec(t)).filter(Boolean).map((m) => +m[1]);
  MARGINS.forEach(([product, equity, stop, risk_pct, leverage, side, entry], i) => { const M = srv.margins[i], block = shares(M.reasons, /^Margin is (\d+)% of capital/);
    for (const v of ["live", "candidate", "patch"]) { const r = RC("size_trade", { firm: "bitfunded", product, quota: 100000, equity, day_start: equity, side, entry, stop, risk_pct, leverage }, v), note = shares(r.notes, /^margin is ([\d.]+)% of the account/);
      noted[block.length]++;
      if (note.length !== block.length || r.verdict === "BLOCK" || (block.length && (M.verdict !== "BLOCK" || Math.abs(note[0] - Math.min(block[0], 100)) > 0.51))) off.push([MARGINS[i], v, M.verdict, M.reasons, r.verdict, r.notes]); } });
  ok(`a trade's own margin on one of the firm's steps: of ${MARGINS.length} trades, ask troid's size_trade notes the ${noted[1] / 3} the MCP server blocks for it, at the same share, and says nothing on the other ${noted[0] / 3}`,
     !off.length && noted[1] / 3 >= 50 && noted[0] / 3 >= 50 && srv.margins.slice(0, 2).every((M) => M.verdict === "BLOCK"), off); }

{ const at = ON_STEP.map(([product, equity, stop, risk_pct, leverage, side, entry], i) => { const step = product === "instant" ? 55 : 65, M = srv.on_step[i], whole = Math.abs(M.margin / equity * 100 - step) < 0.01,
      r = RC("size_trade", { firm: "bitfunded", product, quota: equity, equity, day_start: equity, side, entry, stop, risk_pct, leverage }, "live");
      return { whole, mcp: M.verdict === "BLOCK" && M.reasons.some((t) => t.startsWith(`Margin is ${step}% of capital, and Bitfunded's payout penalties start at ${step}%`)), ask: r.notes.some((t) => t.startsWith(`margin is ${step}% of the account: from ${step}%`)), of: [ON_STEP[i], M.verdict, M.margin] }; });
  const on = at.filter((x) => x.whole);
  ok(`a margin exactly on the first step is on it: the MCP server blocks and ask troid notes each of ${on.length} such trades`, on.length === ON_STEP.length && on.every((x) => x.mcp && x.ask), on.filter((x) => !x.mcp || !x.ask).map((x) => x.of)); }

// Each rule sentence held to the firm's own page: what troid says, beside the firm's words as read on 2026-12-28. Written out here, not read from firms.json: a wrong
// reading put the same in the record and in both servers passed every test until 2026-12-29
const SAYS = {
  marketed_strategies: [["unless permitted in writing", "Terms: bots, expert advisors, scripts, API automation or any other automated trading tool, unless expressly permitted in writing"]],      // its bots
  concentration: [
    ["counts margin across the whole account, not one trade at a time (Restricted Trading Practices s.3)", "RTP s.3: The combined exposure of these open positions must also stay within the risk concentration limits"],
    ["All open positions count together: their combined exposure must stay below 65% of the account's available margin on a 2-Step or 1-Step, and below 55% on Instant Funding", "RTP s.3: below 65% of the account's available margin for 2‑Step and 1‑Step Challenges, and below 55% for Instant Funding"],
    ["From there the firm lists payout penalties, in steps from 50% to 70%", "RTP s.2: 65% – 74%: 50% payout penalty … 96% – 100%: 70% payout penalty"],
    ["The majority of the margin in a single trade, fees included, is one of its examples of excessive concentration", "RTP s.2: Allocating the majority of account margin into a single trade; including the fees"],
    ["four positions of 2,000 USDT each, open at once on a 10,000 USDT account: 80% (s.2)", "RTP s.2: A Trader with a 10,000 USDT account opening four positions of 2,000 USDT each at the same time would be using 80% of total account exposure"],
    ["warns against several highly correlated positions (s.2)", "RTP s.2: avoid excessive concentration of account margin into a single trade or multiple highly correlated positions"],
    ["which apply to the Express, to Flex, or to an account funded after a challenge, troid hasn't recorded", "RTP s.2: Applies to 2-Step & 1-Step … Instant Funding Evaluation"],
    ["It doesn't define exposure; troid reads it as margin posted", "no words: the page never says what exposure is"]],
  payouts: [
    ["2-Step, 1-Step and Express: up to 2 per 30 days on one challenge and 5 across challenges; one a month after 10 in total", "FAQ: up to 2 payouts per 30 days on the same challenge, and up to 5 per 30 days across different challenges. Once you've taken 10 payouts in total, it becomes one a month from there on"],
    ["Instant: one a month from the start (FAQ; the help centre's 2 per 30 days doesn't except Instant, so this is the stricter)", "FAQ: one payout a month from the start … WD: each user can request a maximum of two (2) payouts every 30 days"],
    ["the first at any time with no minimum profit, 5% profit required from the second payout onward", "WD: A payout can be requested at any time for the first withdrawal, with no minimum profit requirement … From the second payout onward, traders must reach 5% profit"],
    ["Every payout but Instant's first waits for the Profit-Sharing Day: by default 30 days after the first trade, then 30 days after each withdrawal", "WD: By default, the profit-sharing date is set to 30 days after your first trade … the next Profit-sharing date to 30 days later by default"],
    ["can set it from 2 to 60 days, and move it up to three times in any 30 days", "WD: as early as 2 days after your first trade or extend it up to 60 days … up to three times within any 30‑day period"],
    ["All open trades are closed that day, and it moves 7 days later if the account is at a loss", "WD: All open trades will be automatically closed and settled … rescheduled 7 days later"],
    ["needs closed trades in its period, 2, or 3 on Instant, each open at least 10 minutes (Restricted Trading Practices s.4)", "RTP s.4: a minimum of 2 closed trades (3 closed trades for Instant Funding Accounts) … must remain open for at least 10 minutes"],
    ["Any identity check asked for must be complete, and a payout goes only to a wallet in the trader's own name (Terms 14.1, 14.4)", "Terms: completion of identity verification under Section 5.4 … paid in USDT to a wallet in the Trader’s own name"],
    ["The account's balance is adjusted after each payout (Terms 14.5)", "Terms: After each payout the simulated balance of the account is adjusted"],
    ["On Instant no single pair may make up 60% or more of the period's net profit: one that does brings a 50% penalty on the withdrawable profit", "WD: Profit Concentration Limit (Instant Funding only): No single trading pair may account for 60% or more of your total net profit in the payout period … a 50% penalty is applied to the withdrawable profit"]],
  kyc: [
    ["(Terms 5.4; help centre, How to withdraw?)", "Terms: 5.4 Identity verification (KYC)"],
    ["may ask at any time for proof of identity, address, age, source of funds and any wallet or payment method", "Terms: Bitfunded may at any time … ask you to verify your identity, address, age, source of funds and any wallet or payment method"],
    ["doesn't have to pay a payout or a fee refund until that is completed to its satisfaction, and may refuse if it isn't completed within 30 days of the request", "Terms: not obliged to pay any Performance Reward or Entry Fee reimbursement until verification has been completed to its satisfaction, and may refuse to do so where verification is not completed within thirty (30) days of the request"],
    ["requires it once cumulative profit reaches $10,000, before any further withdrawal", "WD: Traders who reach or exceed $10,000 in cumulative profit will be required to complete a Know Your Customer (KYC) verification process before processing any further withdrawals"]],
  earlier_challenges: [
    ["For a challenge bought before the Terms of 8 December 2026", "Terms: 8 December 2026"],
    ["a change to a product's price or parameters doesn't affect one already bought (Terms 11.3), except where legal, regulatory, security or integrity reasons require it (Terms 6.3)", "Terms: 11.3 Bitfunded may change prices and parameters of products at any time. Changes do not affect products already purchased … Changes do not affect products already purchased except where required for legal, regulatory, security or integrity reasons"],
    ["targets, loss limits, leverage, instruments, profit split and other parameters follow the Rules at the time of purchase (Terms 6.2)", "Terms: 6.2 The trading objectives, profit targets, daily and maximum loss limits, leverage, available instruments, profit split percentages and other parameters of each product are set out in the Rules applicable at the time of purchase"],
    ["takes effect when published or on the date it states; using the service after that counts as accepting it, and payouts already completed aren't affected (Terms 25.1, 25.2)", "Terms: 25.2 Amendments take effect on publication or on the date stated in them … Continued use of the Services after an amendment takes effect constitutes acceptance. Amendments do not apply retroactively to completed Performance Rewards"],
    ["The Terms don't say whether the restricted practices, payout limits and identity checks count as parameters fixed at purchase: ask Bitfunded in writing, and until it answers follow whichever rule is stricter, the older or the current", "no words: no clause says"],
    ["stricter in at least four places: a minimum of 5 trading days, on the 1-Step and on each stage of the 2-Step; no change of strategy between the evaluation and the funded account", "no words here: its Terms of 24 March 2026, 9(a) and 14(d)(ix), as the owner's session read them on 2026-09-23"],
    ["no marketed strategy, or one from someone else, to pass an evaluation; and one active account per challenge level (an account size) without written consent", "no words here: its older Terms, 14(d)(v) and 6(b), as troid's first ledger recorded them on 2026-09-21"],
    ["The older Terms promised the whole fee back on every challenge level they listed, once the trader completed it and reached the first profit split day; they named neither the Express nor Instant", "no words here: its older Terms, 9(a), read 2026-09-23 and 2026-10-18 (firms.json tou_1018, rule_changes), and 2026-11-24 for Instant (blog_1124)"],
    ["the help centre and the FAQ gave the refund on the 2-Step only", "no words here: both as read before 8 December, the help centre on 2026-09-23 and the FAQ on 2026-10-18 (firms.json trader_stage_1018, faq_1018)"],
    ["The current Terms pay it on the 2-Step only, with the third successful payout (Terms 12.2), prevail over any earlier version of the Refund and Cancellation Policy (Terms 12.3) and are, with the Rules and two policies, the entire agreement (Terms 28.1)", "Terms: 12.2 For 2-Step Challenges only, the Entry Fee paid for that Challenge will be reimbursed together with the Trader’s third successful Performance Reward … 12.3 These Terms prevail over any earlier version of the Refund and Cancellation Policy … 28.1 Entire agreement and order of precedence. These Terms, the Rules, the Privacy Policy and the Refund and Cancellation Policy form the entire agreement between you and Bitfunded"],
    ["Until Bitfunded answers, don't count on a refund outside the 2-Step.", "no words: troid's own advice"]],
  funded_stage: [
    ["after the 1-Step 4% daily / 6% max, after the Express 3% / 3%, after the 2-Step 5% / 8%, each with an 80% split; Instant 3% / 6% with a 60% split; leverage 1:5 on each", "CTS: Criteria | Stage 1 | Trader Stage … Profit Share Ratio | - | 80% … Leverage Ratio | 1:5 | 1:5 … Max. Daily Loss | 4% | 4% … Max. Loss | 6% | 6% … Max. Daily Loss | 3% | 3% … Max. Loss | 3% | 3% … Max. Daily Loss | 5% | 5% | 5% … Max. Loss | 10% | 8% | 8% … Profit Share Ratio | 60% … Max. Daily Loss | 3% … Max. Loss | 6%"],
    ["Breaching the daily or the maximum loss limit, floating losses included, disqualifies the account automatically, and a new challenge is required", "Terms: 7.3 Disqualification. An Account is disqualified automatically if it breaches the daily loss limit or the maximum loss limit, calculated in accordance with the Rules (including floating losses) … CTS: requiring the trader to retake a new challenge"],
    ["For any other breach of its Terms or Rules, Bitfunded may disqualify the account or act in proportion: a warning, a payout penalty, trades left out, or a payout reduced, withheld or cancelled", "Terms: and may be disqualified by Bitfunded for any breach of these Terms or the Rules … at its discretion and in proportion to the breach: (a) issue a warning; (b) apply the risk adjustments or payout penalties set out in the Rules; (c) exclude the affected trades from any calculation; (d) refuse to grant a Trader Stage account; (e) reduce, withhold or cancel any Performance Reward; (f) disqualify or close the affected Account"],
    ["A serious or repeated breach can close every account of the trader and of any linked person, with a permanent ban (Terms 10.2)", "Terms: in cases of serious or repeated breach, including any breach of Section 5, close all Accounts and User Profiles of the Trader and of any linked person … permanently ban the Trader from the Services"],
    ["Any breach of section 5 of the Terms counts as one: a second profile; sharing, selling or transferring an account; trading one that isn't yours; buying one for someone else, or having someone buy yours; sharing a device, IP address, payment method or wallet with another trader to operate accounts; giving false details", "Terms: in cases of serious or repeated breach, including any breach of Section 5 … Each individual may hold only one (1) User Profile … (a) allow any other person to access or trade any Account … (b) trade any Account belonging to another person … (c) purchase an Account for another person or have another person purchase one for you … (d) share devices, IP addresses, payment methods or wallets with other Traders for the purpose of operating Accounts … (e) sell, transfer or assign any User Profile or Account … Providing false, inaccurate, misleading or third-party information is a material breach of these Terms"],
    ["A chargeback can also close every account, unless Bitfunded was first given 15 days to resolve it, and either the payment wasn't authorised or the account never arrived (section 13)", "Terms: give Bitfunded at least fifteen (15) days to resolve the matter … Legitimate causes are limited to genuinely unauthorised use of your payment method or non-delivery of the purchased Account … immediately suspend or close all your Accounts"],
    ["can also end an account without a breach: at once for legal, security or payment-partner reasons; or, for any other reason, on notice, paying what is already validly earned and refunding the fee of a challenge not yet used (Terms 23.2)", "Terms: (a) immediately, for any breach of these Terms or the Rules, for legal, regulatory, sanctions, fraud or security reasons, or where required by a payment partner … (b) for any other reason on notice, in which case Bitfunded will pay any Performance Reward already validly earned and refund the Entry Fee of any Challenge that has not yet been used"],
    ["A disqualified account can't be reinstated, and a payout or fee refund not yet paid is forfeited", "Terms: A disqualified Account cannot be reinstated, and all rights attached to it, including any pending Performance Reward and any Entry Fee reimbursement not yet paid, are forfeited"]],
  restricted_practices: [
    ["Bitfunded prohibits (Terms 9.1): more than one profile, or a shared account; hedging, including opposite positions on the same asset, in one account or across accounts; coordinated, copied or mirrored trading, between accounts, between traders or with any third-party account", "Terms: operating more than one User Profile, or any account sharing … hedging, including opposite positions on the same asset within one Account or across Accounts, and coordinated, copy or mirrored trading between Accounts, between Traders or with any third-party account"],
    ["bots, scripts, API automation or any other automated trading tool, unless permitted in writing", "Terms: the use of bots, expert advisors, scripts, API automation or any other automated trading tool, unless expressly permitted in writing"],
    ["exploiting pricing errors, delayed or off-market prices, latency, malfunctions or any other system weakness; high-frequency trading, tick-scalping, arbitrage, or any strategy aimed at exploiting the simulation rather than at genuine trading", "Terms: exploiting pricing errors, delayed or off-market prices, latency, platform malfunctions or any other system weakness … high-frequency, tick-scalping, arbitrage or any strategy aimed at exploiting the simulated nature of the platform rather than demonstrating genuine trading skill"],
    ["purchased signals, third-party account management, pass-my-challenge services or anyone else trading the account; non-public information, front-running or market manipulation", "Terms: using third-party account management, “pass-my-challenge” services, purchased signals or any other person to trade an Account … using non-public information, front-running or any form of market manipulation"],
    ["going past the limits on margin, holding time or open positions, or closing fewer trades in a payout period than the Rules require (2, or 3 on Instant, each open at least 10 minutes)", "Terms: excessive risk concentration (“all-in” trading), holding positions beyond the maximum holding duration, exceeding the maximum number of simultaneous open positions or failing the minimum trading activity requirement … RTP s.4: a minimum of 2 closed trades (3 closed trades for Instant Funding Accounts) … must remain open for at least 10 minutes"],
    ["any other conduct Bitfunded reasonably considers abusive, against genuine trading or the spirit of the Rules, or harmful to it or to other traders", "Terms: any other conduct that Bitfunded reasonably considers to be abusive, inconsistent with genuine trading, contrary to the spirit of the Rules or harmful to Bitfunded or other Traders"],
    ["troid can't see most of these in a trade plan, so it can't check them. What a breach can bring is under the topics funded_stage and payouts.", "no words: troid's own"]],
  hold_limit: [
    ["10 days, other crypto 7, TradFi 5", "RTP s.1: Every 10 days … Every 7 days … Every 5 days"],
    ["counted in exact hours (FAQ). The limit follows the asset, not the product.", "FAQ: 10 days on major crypto, 7 on minor crypto, 5 on traditional pairs, counted in exact hours"],
    ["Holding longer is a restricted practice (Terms 9.1(f)): found at a payout review, it brings a 50% penalty on the profit the trader could withdraw (Restricted Trading Practices s.8), and Bitfunded may also leave the trade out of the calculation, cancel the payout or disqualify the account (Terms 10.2).", "Terms: holding positions beyond the maximum holding duration … exclude the affected trades from any calculation … reduce, withhold or cancel any Performance Reward … disqualify or close the affected Account … RTP s.8: a 50% penalty will be applied to the profit withdrawable"]],
  drawdown: [["profit widens the buffer until it is withdrawn", "Terms: After each payout the simulated balance of the account is adjusted"]],
  accounts: [
    ["account per account size", "FAQ: In the Trader Stage you can hold several funded accounts at once, but only one per account size"],
    ["(FAQ; ToU 6.3 lets Bitfunded set that limit)", "Terms: 6.3 Bitfunded may limit the number or total simulated size of Accounts held by a Trader, including by allowing only one Trader Stage account per account size at a time"],
    ["An account is personal: it can't be shared, sold or transferred, traded by or for someone else, or bought for or by someone else, and no device, IP address, payment method or wallet may be shared with another trader to operate accounts", "Terms: Your User Profile and Accounts are personal to you … (a) allow any other person to access or trade any Account … (b) trade any Account belonging to another person … (c) purchase an Account for another person or have another person purchase one for you … (d) share devices, IP addresses, payment methods or wallets with other Traders for the purpose of operating Accounts … (e) sell, transfer or assign any User Profile or Account"],
    ["Bitfunded may treat profiles that share a device, network, payment method, wallet or trading pattern as one person's, unless the trader proves otherwise (section 5 of its Terms)", "Terms: Bitfunded may treat any User Profiles or Accounts that share personal data, identity documents, devices, IP addresses, networks, payment methods, wallets or trading patterns as linked and controlled by the same person, unless you prove otherwise"],
    ["the account, the device it runs on and the wallet may not be shared with anyone (Restricted Trading Practices s.7)", "RTP s.7: Users must not share their Bitfunded account, trading access, the device used to access or operate the account, or their cryptocurrency wallet with another User or third party"],
    ["A VPN is allowed but discouraged: it can make activity look connected to another user, which triggers an account integrity review (FAQ)", "FAQ: but discouraged. They can make your activity look connected to another user, which triggers an account integrity review"],
    ["Using one to hide a location, or to reach Bitfunded from a restricted place, is prohibited (Terms 4.4)", "Terms: You must not use a VPN, proxy or other tool to conceal your location or to access the Services from a Restricted Jurisdiction"]] };
// Flex is on the firm's home page alone (the owner, 2026-12-29): its limits are that page's, and no document gives its split
SAYS.funded_stage.push(
  ["After Flex 4% / 4%, leverage 1:5 (home page, Challenge Plans, read 2026-12-29)", "home page, Flex tab, Trader Stage: Max Daily Loss 4% … Max Loss 4% … Max Leverage 1:5"],
  ["its split is pending, since no document states it", "Terms: 14.2 … currently 80% for 2-Step, 1-Step and 1-Step Express accounts and 60% for Instant Funding Accounts"]);
// its payout limits are the help centre's, which are each user's and name no product: never the FAQ's, which names the others (2026-12-30)
SAYS.payouts.push(
  ["Flex: at most 2 per 30 days on one challenge and 5 across challenges; one a month after 10 in total (the help centre's limits name no product, so troid applies them to Flex)",
   "WD: each user can request a maximum of two (2) payouts every 30 days using same Challenge and up to five (5) using different Challenges … Users who reach a total of 10 or more payouts will then be eligible for a maximum of one (1) payout per month moving forward"]);
const flexSaid = PLANS.map((x, i) => [x[0], ...[srv.plans[i], plan(x, "live")].map((r) => r.findings.filter((f) => f.rule === "RTP (Flex)").map((f) => [f.severity, f.detail]))]);
ok("a plan on Flex: both servers say, in the same words, that the firm's page of limits doesn't name Flex and that checking it against them is the stricter reading; on no other product",
  flexSaid.every(([p, s, t]) => JSON.stringify(s) === JSON.stringify(t) && (/flex/.test(p) ? s.length === 1 && s[0][0] === "info" && /names the 2-Step, the 1-Step and Instant, not Flex \(read 2026-12-28\)\. .*, the stricter reading: ask Bitfunded in writing\.$/.test(s[0][1]) : !s.length)),
  flexSaid.filter(([p, s, t]) => JSON.stringify(s) !== JSON.stringify(t) || !!s.length !== /flex/.test(p)));
// what a payout review is, stated by both topics
for (const t of ["payouts", "funded_stage"]) SAYS[t].push(
  ["reviews the trading before it grants a Trader Stage account, which it can refuse over a breach, and before it pays a payout (Terms 10.1, 10.2)", "Terms: will review it before granting a Trader Stage account and before paying any Performance Reward … refuse to grant a Trader Stage account"],
  ["A withdrawal marked \"Approved\" still goes to a final review before it is paid (help centre, How to withdraw?)", "WD: Once a withdrawal is marked as \"Approved\" on your Dashboard, it will proceed to a final review by the Risk Team"],
  ["may ask for explanations or documents, and not answering in full and in time can count as a breach (Terms 10.4)", "Terms: Failure to respond fully within the period requested may be treated as a breach"],
  ["Repeated trading without a stop loss or take profit may be classed as excessive risk-taking (Restricted Trading Practices s.5)", "RTP s.5: Repeated trading without an appropriate Stop Loss and/or Take Profit may be classified as excessive risk-taking behavior"],
  ["found at a payout review brings a 50% penalty on the profit the trader could withdraw, and the margin penalties can apply as well; repeated violations can bring further limits on the account or its payouts (Restricted Trading Practices s.8)", "RTP s.8: a 50% penalty will be applied to the profit withdrawable … The applicable payout penalties outlined may be applied … Repeated or consistent violations of restricted trading practices may result in additional account limitations, payouts restrictions"],
  ["paid because of fraud, a breach of section 5 of the Terms or a restricted practice must be repaid within 14 days of a written demand, and Bitfunded may take it from what it still owes (Terms 10.3)", "Terms: was paid as a result of fraud, a breach of Section 5 or a Restricted Trading Practice, the Trader shall repay it within fourteen (14) days of written demand, and Bitfunded may set it off against any amount otherwise payable"],
  ["A review decision can be appealed once, in writing, within 7 days of being told of it (Terms 10.5)", "Terms: may submit one written appeal against a review decision, through the official support channel, within seven (7) days of being notified of it"]);
const unsaid = Object.entries(SAYS).flatMap(([t, xs]) => { const both = [srv.topics[t].explanation, RC("explain_rule", { topic: t }, "live").explanation]; return xs.flatMap(([x], i) => both.flatMap((e, j) => (e.includes(x) ? [] : [[t, i, j ? "ask troid" : "the MCP server", x]]))); });
const SAID = [...new Map(Object.values(SAYS).flat()).entries()], WORDLESS = SAID.filter(([, w]) => /^no words/.test(w));
ok(`both servers say each of Bitfunded's rules as its page has it: ${SAID.length} statements, ${SAID.length - WORDLESS.length} of them beside the firm's own words, and ${WORDLESS.length} that say why they have none`,
   Object.keys(SAYS).length === 10 && SAID.every(([x, w]) => x.length > 20 && w.length > 10) && WORDLESS.length <= 8 && WORDLESS.every(([, w]) => /^no words(?: here)?: \S/.test(w)) && !unsaid.length, unsaid);
// and every clause, section or page a rule's text names is among the documents listed under it (a review found two that weren't: Terms 7.3, and
// Restricted Trading Practices s.4). The topics are the ones that list their documents; the older Terms' own clauses are named by no text
const clausesIn = (t) => { const x = t.replace(/Restricted Trading Practices/g, "RTP").replace(/\(section (\d+)(?: of its Terms)?\)/g, "Terms section $1"), out = new Set();
  for (const m of x.matchAll(/(?:Terms|ToU) ((?:\d+\.\d+(?:\([a-z]\))*(?:, | and )?)+)/g)) for (const c of m[1].match(/\d+\.\d+/g)) out.add("Terms " + c);
  for (const m of x.matchAll(/Terms section (\d+)/g)) out.add("section " + m[1]);
  for (const m of x.matchAll(/RTP ((?:s\.\d+(?:, )?)+)/g)) for (const c of m[1].match(/s\.\d+/g)) out.add("RTP " + c);
  if (/\bFAQ\b/.test(x)) out.add("FAQ"); if (/How to withdraw\?/.test(x)) out.add("How to withdraw?"); if (/Challenge & Trader Stage/.test(x)) out.add("Challenge & Trader Stage");
  return [...out]; };
const clausesListed = (docs) => { const x = docs.join("; ").replace(/Restricted Trading Practices/g, "RTP"), out = new Set(["FAQ", "How to withdraw?", "Challenge & Trader Stage"].filter((k) => x.includes(k)));
  for (const m of x.matchAll(/(?:Terms of Use|ToU) ([^;]*)/g)) { for (const c of m[1].match(/\d+\.\d+/g) || []) out.add("Terms " + c); for (const s of m[1].matchAll(/sections? (\d+)(?: and (\d+))?/g)) [s[1], s[2]].filter(Boolean).forEach((c) => out.add("section " + c)); }
  for (const m of x.matchAll(/RTP ((?:s\.\d+(?:, )?)+)/g)) for (const c of m[1].match(/s\.\d+/g)) out.add("RTP " + c);
  return out; };
const unlisted = Object.keys(srv.topics).filter((t) => t !== "drawdown").flatMap((t) => { const a = RC("explain_rule", { topic: t }, "live"), pairs = [["the MCP server", srv.topics[t].explanation, srv.topics[t].sources || []], ["ask troid", a.explanation, a.sources.map((s) => `${s.document_section || s.rule}`)]];
  return pairs.flatMap(([who, text, docs]) => { const have = clausesListed(docs); return clausesIn(text).filter((c) => !have.has(c)).map((c) => [t, who, c]); }); });
ok(`each clause, section and page named in ${Object.keys(srv.topics).length - 1} of the rules' texts is in the documents under it, on both servers`, !unlisted.length && clausesIn(srv.topics.payouts.explanation).length >= 8 && clausesIn(srv.topics.funded_stage.explanation).length >= 9, unlisted);

console.log(`RESULT: ${bad ? "FAILED" : "0 failed"} (${n} checks)`);
process.exitCode = bad ? 1 : 0;
