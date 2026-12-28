// The fee convention, one across troid (the calculator audit's F6, live since 2026-10-07): a unit's fees are
// fee × (entry + stop), the exit fee charged on the exit notional at the stop, so the loss at the stop, both fees in it,
// is the risk to the cent, long or short. ask troid's live tools, its candidate's, the desk's figures (audit/model.py,
// the audit's own derivation of every figure the desk shows, which audit/run.py holds the built desk to each week) and
// the MCP server (mcp/server.py) give the same quantity, notional and loss at the stop on p-size's inputs and on the
// audit's fixed long and short cases (audit/cases.py, F6 and edge 05).
// And what comes next past the stop on isolated margin (2026-12-28), named the same by ask troid, the MCP server and the desk
// skill's script (risk.py); web/test_desk.py holds the desk's own note to it.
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
// that round alike told apart; a floor whose type is pending, which has no place in the order
{ const T = (x) => RC("size_trade", { quota: 100000, equity: 100000, day_start: 100000, side: "long", entry: 60000, risk_pct: 0.5, leverage: 5, margin_mode: "isolated", ...x }, "live").notes.filter((n) => /^isolated|^DANGER/.test(n));
  const eq = (name, x, want) => ok(name, JSON.stringify(T(x)) === JSON.stringify([want]), T(x));
  eq("ask troid, isolated at 100× with a 1.5% stop: the DANGER line alone", { firm: "crypto_fund_trader", product: "1phase", high_water_mark: 100000, stop: 59100, leverage: 100 }, "DANGER — exchange liquidation (isolated) binds at 0.50% adverse, inside your stop");
  eq("ask troid, BrightFunded's 1-Step at $95,500: the trailing floor by its name", { firm: "brightfunded", product: "1step", equity: 95500, day_start: 95500, high_at_rollover: 95500, high_water_mark: 100000, stop: 59100 },
     "isolated: past your stop, the trailing floor comes next, at 4.71%; it fails the account before the exchange would liquidate at 19.60%");
  eq("ask troid, a limit and a liquidation both 4.52% to two decimals: written to three", { firm: "crypto_fund_trader", product: "1phase", high_water_mark: 100000, stop: 59700, leverage: 20 },
     "isolated: past your stop, the daily limit comes next, at 4.519%; it fails the account before the exchange would liquidate at 4.523%");
  const off = "; the max-loss floor, whose drawdown type is pending for this firm, isn't in this order and can come first", cft = { firm: "crypto_fund_trader", product: "instant", quota: 10000, equity: 9500, day_start: 9500 };
  eq("ask troid, Crypto Fund Trader's Instant, a 1.5% stop: the daily limit, and the pending floor can come first", { ...cft, stop: 59100 },
     "isolated: past your stop, the daily limit comes next, at 12.52%; it fails the account before the exchange would liquidate at 19.60%" + off);
  eq("ask troid, the same, a 3.9% stop: before the daily limit, never \"before the floor\"", { ...cft, stop: 57660 }, "isolated: exchange liquidates at 19.6% for the position's own margin, before the daily limit" + off); }
console.log(`RESULT: ${bad ? "FAILED" : "0 failed"} (${n} checks)`);
process.exitCode = bad ? 1 : 0;
