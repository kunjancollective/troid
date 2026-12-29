// The fee convention, one across troid (the calculator audit's F6, live since 2026-10-07): a unit's fees are
// fee × (entry + stop), the exit fee charged on the exit notional at the stop, so the loss at the stop, both fees in it,
// is the risk to the cent, long or short. ask troid's live tools, its candidate's, the desk's figures (audit/model.py,
// the audit's own derivation of every figure the desk shows, which audit/run.py holds the built desk to each week) and
// the MCP server (mcp/server.py) give the same quantity, notional and loss at the stop on p-size's inputs and on the
// audit's fixed long and short cases (audit/cases.py, F6 and edge 05).
// And what comes next past the stop on isolated margin (2026-12-28), named the same by ask troid, the MCP server and the desk
// skill's script (risk.py); web/test_desk.py holds the desk's own note to it.
// And Bitfunded's margin rule (2026-12-28): ask troid's check and the MCP server count every open position together, and the
// server's rule sentences are firms.json's. A trade whose own margin is already on one of its steps: ask troid's size_trade says
// so (2026-12-29) on the trades the MCP server's blocks.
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
// --- the margin rule: Bitfunded counts every open position together (the owner's card, 2026-12-28). ask troid's check and the
// MCP server's read the same plan the same way, both as the firm's page says (its steps are written out here, from Restricted
// Trading Practices s.2, not read from firms.json), and the server's rule sentences are firms.json's, word for word
const PLANS = [], OWN = ["1step", "2step_s1", "2step_s2", "instant"], OPEN = ["express", "trader_1step", "trader_express", "trader_2step"];
for (const p of [...OWN, ...OPEN]) for (const x of [[20, 4, 0], [20, 4, 80], [20, 4, 50], [20, 4, 20], [10, 3, 0], [30, 5, 0], [40, 2, 0], [30, 2, 0], [21.6666, 3, 0], [45, 3, 45], [70, 3, 0], [70, 1, 0], [70, 1, 10], [70, 3, 60],
  [50, 1, 0], [52, 1, 0], [55, 1, 0], [54.9, 1, 0], [60, 1, 0], [64.9998, 1, 0], [65, 1, 0], [74.9, 1, 0], [75, 1, 0], [89.9, 1, 0], [90, 1, 0], [95, 1, 0], [96, 1, 0], [20, 1, 0], [20, 4, 120], [0, 4, 0], [0, 4, 80], [0, 4, 30], [0, 1, 70]]) PLANS.push([p, ...x]);
const STEPS = { two: [[96, 70], [90, 65], [75, 60], [65, 50]], instant: [[96, 70], [90, 65], [75, 60], [65, 55], [55, 50]] };
const PY3 = PY.slice(0, PY.indexOf("out = []")) + `
plans, topics = json.loads(sys.argv[1]), json.loads(sys.argv[2])
size = lambda p, e, stop, risk, lev, side="short", entry=77872: S.size_trade(100000, e, e, side, entry, stop, risk_pct_of_balance=risk, leverage=lev, profile=p)
print(json.dumps({"plans": [S.check_compliance(profile=p, margin_pct_of_capital=m, open_trades=o, total_margin_pct_of_capital=t) for p, m, o, t in plans],
                  "topics": {t: S.explain_rule(t) for t in topics}, "rules": S.FIRM_RULES,
                  "sized": [size(p, e, 77872 * (1 + s / 100), 0.5, l) for p, e, s, l in json.loads(sys.argv[3])],
                  "margins": [size(p, e, stop, risk, l, side, entry) for p, e, stop, risk, l, side, entry in json.loads(sys.argv[4])],
                  "edge": size("1step", 100000, 98, 1.35148, 1, "long", 100), "odd": [S.check_compliance(profile=p, margin_pct_of_capital=60) for p in ("1-Step", "Instant")],
                  "docs": [S.explain_rule.__doc__, S.check_compliance.__doc__]}))
`;
const FJ = JSON.parse(require("fs").readFileSync(path.join(ROOT, "firms.json"), "utf8")).bitfunded;
const TOPIC5 = { concentration: ["concentration_limit"], payouts: ["payouts_note", "payout_review"], kyc: ["kyc"], earlier_challenges: ["earlier_challenges"], funded_stage: ["trader_stage_rule", "payout_review"] };
// 0.5% of $100,000 on a 0.12% stop: $249,000 of notional, 50% margin at 5×; 0.105% is 54%, 0.1% is 56%
const SIZED = [["1step", 100000, 0.1, 5], ["instant", 100000, 0.1, 5], ["1step", 100000, 0.05, 5], ["instant", 100000, 0.2, 5], ...OPEN.map((p) => [p, 100000, 0.05, 5])];
// [product, equity, stop, risk %, leverage, side, entry]: the owner's two trades of 2026-12-29, then a grid on the products with steps
const MARGINS = [["1step", 100000, 99.4, 0.5, 1, "long", 100], ["instant", 100000, 99.25, 1, 2, "long", 100]];
for (const p of OWN) for (const e of [100000, 96500]) for (const s of [0.1, 0.2, 0.35, 0.6, 0.75, 1, 2.4]) for (const l of [1, 2, 3, 5]) for (const side of ["long", "short"])
  MARGINS.push([p, e, 77872 * (1 + (side === "long" ? -s : s) / 100), 0.5, l, side, 77872]);
const srv = JSON.parse(execFileSync("python3", ["-c", PY3, JSON.stringify(PLANS), JSON.stringify(Object.keys(TOPIC5)), JSON.stringify(SIZED), JSON.stringify(MARGINS)], { cwd: ROOT, encoding: "utf8" }));
const plan = ([product, m, o, t], v) => RC("check_compliance", { firm: "bitfunded", product, margin_pct_of_capital: m || undefined, open_trades: o, total_margin_pct_of_capital: t || undefined }, v || "live");
const pen = (d) => (String(d).match(/"(\d+)% payout penalty"/) || [])[1] || null, offP = [], offT = [], offO = [];
PLANS.forEach((x, i) => {
  const [p, m, o, t] = x, st = p === "instant" ? STEPS.instant : STEPS.two, step = (v) => String((st.find(([thr]) => v >= thr) || [])[1] || "") || null, a = plan(x), M = srv.plans[i];
  const A = a.findings.filter((f) => /Concentration/.test(f.rule)), B = M.findings.filter((f) => /^RTP s\.[23]$/.test(f.rule)), top = (fs) => fs.filter((f) => f.severity !== "info").map((f) => [f.severity, pen(f.detail)]);
  if (OPEN.includes(p)) {     // no ladder recorded for these: clear or not as it always was, on one trade's margin alone, a total or not
    const penalty = m >= 65, said = B.map((f) => f.detail).join(" ");
    if (a.clear !== !penalty || M.clear !== !penalty || top(A).length || JSON.stringify(top(B)) !== JSON.stringify(penalty ? [["penalty", step(m)]] : []) || ((m || t) && (A.length !== 1
      || !/^No concentration ladder recorded for this product/.test(A[0].detail) || !/troid hasn't recorded which of the firm's (?:concentration )?ladders applies to this profile\./.test(said) || /lists none|this product's ladder/.test(said)))) offO.push([x, a.clear, A, M.clear, B]);
    return;
  }
  const whole = o < 2 || t > m, used = Math.max(m, t), own = step(used) ? [["penalty", used > 100 ? null : step(used)]] : !whole && m ? [["warning", o * m > 100 ? null : step(o * m)]] : [];
  if (JSON.stringify(top(A)) !== JSON.stringify(own) || JSON.stringify(top(B)) !== JSON.stringify(own) || a.clear !== !own.length || M.clear !== !own.length) offP.push([x, own, top(A), top(B), a.clear, M.clear]);
  // and in the same words, up to how each names the field to give
  const words = (fs) => JSON.stringify(fs.map((f) => [f.severity, f.detail.split(" of them together is known")[0]]));
  if (words(A) !== words(B)) offT.push([x, A.map((f) => f.detail), B.map((f) => f.detail)]);
});
ok(`the margin of every open position: ask troid and the MCP server read ${PLANS.length - OPEN.length * PLANS.length / 8} plans as the firm's page does (the finding, its penalty step, clear or not)`, !offP.length, offP);
ok("  and say it in the same words", !offT.length, offT);
ok("the Express and the accounts funded after a challenge: clear or not as before in both, a total or not, and neither says the firm lists nothing for them", !offO.length, offO);
const at = (p, m, o, t) => srv.plans[PLANS.findIndex((x) => x[0] === p && x[1] === m && x[2] === o && x[3] === t)], said = (...x) => at(...x).findings.map((f) => f.detail).join(" ");
ok("the MCP server: 20% each with four open is not clear, and the 80% they use together is a \"60% payout penalty\"; with a total of 50% it is", !at("1step", 20, 4, 0).clear
   && /together they use 80%, in a range the firm gives as "60% payout penalty"/.test(said("1step", 20, 4, 0)) && /is known: give total_margin_pct_of_capital\.$/.test(at("1step", 20, 4, 0).findings[0].detail) && at("1step", 20, 4, 50).clear, at("1step", 20, 4, 0));
ok("  two open: \"the other uses\"; just under a step, it isn't rounded onto it; a total no larger than the one trade is asked about first; over 100% is more than the account has; no margin given is said",
   /If that is one trade and the other uses the same, together they use 80%/.test(said("1step", 40, 2, 0)) && /together they use 64\.9998%, under the 65%/.test(said("1step", 21.6666, 3, 0)) && /^The total given, 45%, is no more than this one trade's margin, so it leaves nothing for the others\. /.test(said("1step", 45, 3, 45))
   && /If 45% is already all of them together, give it there alone, without margin_pct_of_capital\./.test(said("1step", 45, 3, 45)) && /^Margin at 120% of the account, all open positions together, is more than the account has\./.test(said("1step", 20, 4, 120))
   && at("1step", 0, 4, 0).clear && /No margin given, so concentration isn't checked\./.test(said("1step", 0, 4, 0)), ["40x2", "21.67x3", "45x3", "20x4=120", "0x4"].map((_, i) => said("1step", ...[[40, 2, 0], [21.6666, 3, 0], [45, 3, 45], [20, 4, 120], [0, 4, 0]][i])));
ok("  one trade above half the margin and under the first step: clear, with the firm's own example said; at half, not", at("1step", 60, 1, 0).clear && /"the majority of account margin" in a single trade, fees included/.test(said("1step", 60, 1, 0))
   && at("instant", 52, 1, 0).clear && /under the 55% where/.test(said("instant", 52, 1, 0)) && !/majority/.test(said("1step", 50, 1, 0)) && !/majority/.test(said("1step", 70, 1, 0)), said("1step", 60, 1, 0));
ok("a product neither knows by that name (\"1-Step\", \"Instant\") is an error in both, never a clear plan", srv.odd.every((r) => /^unknown profile\. options: 1step/.test(r.error || "")) && ["live", "candidate", "patch"].every((v) =>
   ["1-Step", "Instant"].every((p) => /^unknown product for Bitfunded\. options: 1step/.test(plan([p, 60, 1, 0], v).error || ""))), [srv.odd, plan(["1-Step", 60, 1, 0])]);
ok("the MCP server's rule sentences are firms.json's, word for word, and its explain_rule states each", Object.keys(srv.rules).length === 6 && Object.entries(srv.rules).every(([k, x]) => x === FJ[k])
   && Object.entries(TOPIC5).every(([t, ks]) => ks.every((k) => srv.topics[t].explanation.includes(FJ[k]))), srv.topics);
const P0 = FJ.provenance, cites = (k) => `${P0.fields[k].section}, read ${P0.fields[k].src.map((id) => P0.sources[id].read_on).sort().pop()}`;
ok("  each with the document it is in and the day troid read it, as firms.json has them", Object.entries(TOPIC5).every(([t, ks]) => JSON.stringify(srv.topics[t].sources) === JSON.stringify(ks.map(cites))), Object.keys(TOPIC5).map((t) => srv.topics[t].sources));
ok("  and its tools' descriptions name the topics and the total", Object.keys(TOPIC5).every((t) => srv.docs[0].includes(t)) && /total_margin_pct_of_capital: the margin of every open position together/.test(srv.docs[1]), srv.docs);
const four = ["concentration", "payouts", "kyc", "earlier_challenges"], texts = four.map((t) => [srv.topics[t].explanation, RC("explain_rule", { topic: t }, "live").explanation]);
ok("and on the topics new that day it explains exactly what ask troid explains", texts.every(([x, y]) => x === y), texts.filter(([x, y]) => x !== y));
const blk = srv.sized.map((b) => b.reasons.filter((x) => /^Margin is/.test(x)));
ok("the MCP server blocks a size from its product's own first step: 55% on Instant, 65% on the others, 65% itself too", !blk[0].length && blk[1].length === 1 && /start at 55% on this product/.test(blk[1][0]) && srv.sized[1].verdict === "BLOCK"
   && blk[2].length === 1 && /start at 65% on this product/.test(blk[2][0]) && !blk[3].length && srv.edge.verdict === "BLOCK" && srv.edge.reasons.some((x) => /^Margin is 65% of capital/.test(x)), [srv.sized, srv.edge.reasons]);
ok("  and the Express and funded accounts at 65%, as before, saying whose line that is", blk.slice(4).every((b, i) => srv.sized[i + 4].verdict === "BLOCK" && b.length === 1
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

console.log(`RESULT: ${bad ? "FAILED" : "0 failed"} (${n} checks)`);
process.exitCode = bad ? 1 : 0;
