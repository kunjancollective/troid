"use strict";
/* Where a reply's numbers come from. Shared by ask troid's service (web/api/troid.js, which lints a draft with it) and
   the character evaluation (web/eval_character.js, which checks a reply with it). Not an endpoint: Vercel serves no
   file in api/ whose name starts with an underscore.

   Every number in a reply comes from a tool's inputs or results, the user's own message, or troid's published figures
   (TROID.md's reference account and its strategy's results); anything else was computed in prose (evaluation run 16:
   b-stop's "roughly 3.5 times as many units", 3.1 with its own fee; o-montecarlo's intermediate sums). One exception,
   arithmetic shown step by step: a written "a op b = c = d" chain whose arithmetic holds and which starts from, or ends
   at, supported numbers, as in "1 ÷ (1 + 1.5) = 1 ÷ 2.5 = 40%". Dates, times, clause and section numbers, product names
   and list numbering are not figures. */

// Arithmetic written out. A word, a symbol this doesn't read, or a ± ends an expression; a result is allowed the
// rounding its own decimals show, or half a percent (evaluation run 4, q-stats: "0.0453 × 3.28 ≈ 0.1181").
const decimalsIn = (s) => { const [c, e] = s.split("e"); return (c.split(".")[1] || "").length - (+e || 0); };      // 3.4e-7 has 8
function arithTokens(s) {
  const out = [];
  for (let i = 0; i < s.length;) {
    const rest = s.slice(i), c = s[i], prev = out[out.length - 1];
    if (/\s/.test(c)) { i++; continue; }
    let m = /^\$?(\d+(?:\.\d+)?(?:e[+-]\d+)?)(\s?%)?(R\b|×(?!\s*[\d($√−-]))?/.exec(rest);
    if (m) { out.push({ t: "n", v: +m[1] * (m[2] ? 0.01 : 1), pct: !!m[2], dec: decimalsIn(m[1]), s: m[0] }); i += m[0].length; continue; }
    const unary = !prev || prev.t === "op" || prev.t === "(";
    if ("×*÷/+−".includes(c) || (c === "-" && ((/^-\s/.test(rest) && /\s$/.test(s.slice(0, i))) || (unary && /^-\d/.test(rest))))
        || (c === "x" && /^x\s/.test(rest) && /\s$/.test(s.slice(0, i)))) {
      out.push({ t: "op", v: c === "*" || c === "x" ? "×" : c === "/" ? "÷" : c === "-" ? "−" : c, s: c }); i++; continue;
    }
    if (c === "(" || c === ")" || c === "√") { out.push({ t: c, s: c }); i++; continue; }
    out.push({ t: "?", s: c }); i++;
  }
  return out;
}
function arithParse(ts) {                        // the value of ts if it is exactly one expression, with its operator count
  let i = 0, ops = 0;
  const at = (t, v) => ts[i] && ts[i].t === t && (v == null || v.includes(ts[i].v));
  const factor = () => {
    if (at("op", "−")) { i++; const w = factor(); return w == null ? null : -w; }
    if (at("√")) { i++; ops++; const w = factor(); return w == null || w < 0 ? null : Math.sqrt(w); }
    if (at("n")) return ts[i++].v;
    if (at("(")) { i++; const w = expr(); if (w == null || !at(")")) return null; i++; return w; }
    return null;
  };
  const term = () => { let v = factor(); while (v != null && at("op", "×÷")) { const o = ts[i++].v, w = factor(); ops++; v = w == null ? null : o === "×" ? v * w : v / w; } return v; };
  const expr = () => { let v = term(); while (v != null && at("op", "+−")) { const o = ts[i++].v, w = term(); ops++; v = w == null ? null : o === "+" ? v + w : v - w; } return v; };
  const v = expr();
  return v == null || !isFinite(v) || i !== ts.length ? null : { v, ops, single: ts.length === 1 ? ts[0] : null, s: ts.map((t) => t.s).join(" ") };
}
const MATHY = /[±^²³·|≤≥<>√]/;                    // a symbol just outside an expression means it was only part of one
function arithSides(left, right) {
  const a = arithTokens(left), b = arithTokens(right);
  let k = a.length; while (k > 0 && a[k - 1].t !== "?") k--;
  let e = 0; while (e < b.length && b[e].t !== "?") e++;
  if ((k > 0 && MATHY.test(a[k - 1].s)) || (e < b.length && MATHY.test(b[e].s))) return null;
  // the whole run of numbers beside the "=", never a piece of a longer one ("quota×4%" is not "4%")
  const L = k < a.length ? arithParse(a.slice(k)) : null, R = e > 0 ? arithParse(b.slice(0, e)) : null;
  return L && R && L.ops ? [L, R] : null;         // "1R = 1,292 × 0.3862" defines a unit; the worked side comes first
}
function arithHolds(L, R, approx) {
  if (L.single && !R.single) [L, R] = [R, L];     // the single number carries the rounding
  const n = R.single, rel = approx ? 0.01 : 0.005;
  const cands = n && n.pct ? [[R.v, n.dec + 2], [R.v * 100, n.dec]] : [[R.v, n ? n.dec : 6]];   // 25% may be 0.25 or 25 on the other side
  return cands.some(([r, d]) => Math.abs(L.v - r) <= Math.max(0.5 * 10 ** -d, Math.abs(r) * rel) + 1e-12);
}

// troid's reference account ($100,000) and its strategy's published results (TROID.md, "Does the strategy work?"),
// with 0, 1, 2 and 100, which every answer uses without computing anything
const PUBLISHED_NUMBERS = [0, 1, 2, 100, 100000, 0.008, 504, 498, 0.016, 95, 1.96, 0.033, 78, 30, 0.046, 0.093];
const MONTHS = "(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*";
// A clause of a firm's Terms is a citation, not a figure (Bitfunded has numbered its own 9.1(g), 12.2 since 8 December 2026).
// Two ways to be one. Written out, anywhere: with its letter, after "Terms", "clause" or "section", "4.4 of the Terms".
const UNIT = "[\\s-]?(?:%|R\\b|[×x]|(?:units?|lots?|contracts?|coins?|losses|points?|times|percent|hours?|days?|weeks?|(?!VPN|KYC)[A-Z]{3,5})\\b)";
const CLAUSE = `\\d{1,2}\\.\\d{1,2}(?:\\([a-z]+\\))*(?![\\d(]|\\.\\d|${UNIT})`;
const CLAUSES = [new RegExp(`\\b\\d{1,2}\\.\\d{1,2}(?:(?:,| and| or|, and| to) \\d{1,2}\\.\\d{1,2})* (?:of|in) (?:the|its|their|Bitfunded['’]s)(?: \\w+)? (?:Terms|ToU)\\b`, "g"),
  /\b[Cc]lause (?:\w+ ){0,3}is \d{1,2}\.\d{1,2}(?![\d%]|\.\d)/g,
  new RegExp(`(?:\\bTerms(?: of (?:Use|Service)| (?:and|&) Conditions)?|\\bT&Cs?|\\bToU|\\b[Cc]lauses?|\\b[Cc]ls?\\.|\\b[Cc]l[aá]usulas?|\\b[Ss]ections?|\\b[Aa]rticles?|§)[,:]?\\s*(?:at |in )?\\(?§?\\s*${CLAUSE}` +
    `(?:(?:,| and| or|, and|, or| &| to|;)\\s*${CLAUSE})*`, "g"),
  /\b\d{1,2}\.\d{1,2}(?:\((?:[a-z]|[ivx]+)\))+/g];
// Or bare, in an answer that names the Terms ("a VPN breaches 4.4"): only a clause troid's own material cites, written as a
// citation is, with what the clause is about near it or in the question, and not where a figure stands ("your ratio (4.2)",
// "the stop is 4.4 away"). A right answer sent back costs a second try; a figure let through reaches the reader, so in doubt it is
// one. test_assistant.js holds the list to TROID.md and the tools.
const CLAUSE_SUBJECT = {
  "4.1": /\b(?:laws?|legal|eligib\w*|permitted|years old|age|adults?)\b/i,
  "4.2": /\b(?:where you(?:['’]re)? (?:live|are|living)|restricted|residents?|residence|located|location|countr\w+|jurisdictions?|places?|nationality|passport)\b/i,
  "4.4": /\b(?:VPNs?|prox(?:y|ies)|conceal\w*|mask\w*|disguis\w*|hid(?:e|es|ing|den)|location|restricted)\b/i,
  "5.1": /\b(?:profiles?|one (?:account|person)|per person|shar(?:e|es|ed|ing) (?:an?|the|your|their) (?:account|profile))\b/i,
  "5.4": /\b(?:KYC|identity|proof of (?:address|age|funds)|source of funds)\b/i,
  "6.2": /\b(?:(?:time|date) of purchase|(?:those|day|date|time) (?:of the|you|as you) (?:purchase|bought)|as you bought|already (?:bought|purchased)|(?:bought|purchased) (?:before|earlier|under))\b/i,
  "6.3": /\bTrader Stage accounts?\b|\bfunded accounts?\b|\b(?:per|each|every|same) (?:account )?size\b|\balready (?:bought|purchased)\b|\b(?:legal|security) (?:and|or) (?:legal|security) reasons\b/i,
  "7.3": /\b(?:disqualif\w*|reinstat\w*|forfeit\w*|(?:end|close)[sd]? (?:an?|the|your) account)\b/i,
  "9.1": /\b(?:prohibit\w*|restricted practices?|signals?|bots?|automat\w+|cop(?:y|ied|ies|ying)|mirror\w*|coordinat\w+|opposite|hedg\w+|scalp\w*|arbitrage|high-frequency|exploit\w*|front-running|manipulat\w*|account management|abusive)\b/i,
  "10.1": /\breview(?:s|ed)?\b/i,
  "10.2": /\b(?:payout penalt\w*|left out of the calculation|finds? a breach|warnings?|cancel\w*|withh[eo]ld\w*|in proportion|any other breach|refus\w*|permanent(?:ly)?|ban(?:s|ned)?)\b/i,
  "10.3": /\b(?:repa(?:y|ys|id|yment)|written demand|reclaim(?:s|ed)?|offset(?:s|ting)?|tak(?:e|es|en|ing) (?:[\w'’]+ ){1,3}back)\b/i,
  "10.4": /\b(?:expla(?:in|nation)\w*|rationale|documents?|respond\w*|asks? (?:about|for|why))\b/i,
  "10.5": /\bappeal(?:s|ed)?\b/i,
  "11.3": /\b(?:already (?:bought|purchased)|(?:bought|purchased) (?:before|earlier|under)|price (?:and|or) parameters?|your price)\b/i,
  "12.2": /\b(?:refund\w*|reimburs\w*|fees? (?:back|comes?)|third (?:successful )?payout)\b/i,
  "12.3": /\b(?:refund\w*|reimburs\w*|prevails?)\b/i,
  "14.1": /\b(?:KYC|identity (?:checks?|verification)|verif\w*)\b/i,
  "14.2": /\b(?:splits?|profit(?: is)? share[sd]?|shares? of (?:the )?profits?|performance rewards?)\b|\b(?:80|60)\s?%/i,
  "14.4": /\bwallets?\b/i,
  "14.5": /\badjust(?:s|ed|ments?)?\b/i,
  "14.6": /\b(?:payouts?|rewards?)\b[^.\n]{0,80}\b(?:caps?|capped|maximum)\b|\b(?:caps?|capped|maximum)\b[^.\n]{0,80}\b(?:payouts?|rewards?)\b/i,
  "23.2": /\b(?:terminat\w*|suspend\w*|on notice|without (?:an?y? )?breach|(?:end|close)[sd]? (?:an?|the|your|any) account|validly earned)\b/i,
  "25.1": /\bamend\w*/i,
  "25.2": /\b(?:amend\w*|continued use|accept(?:s|ed|ing|ance)|takes? effect)\b/i,
  "28.1": /\b(?:Rules|prevails?|conflict\w*|disagree\w*|contradict\w*|documents?)\b/i };
const TERMS_CLAUSES = Object.keys(CLAUSE_SUBJECT), ONE = `(?:${TERMS_CLAUSES.map((k) => k.replace(".", "\\.")).join("|")})(?![\\d(]|[.,:]\\d|\\s?[–-]\\s?\\d)`;
const LISTED = new RegExp(`(?<![\\d.,$])\\b${ONE}(?:(?:,| and| or|, and|, or| &|;| to| on top of) ${ONE})*`, "g");
// what stands right before a figure ("same size" and "copied trades" name a rule, not one)
const FIGURE_BEFORE = new RegExp(`(?:[=≈~×÷+−]|\\b(?:ratios?|odds|payoffs?|multiples?|factors?|expectancy|averages?|wins?|loss(?:es)?|(?<!\\b(?:per|each|every|same|account) )sizes?|leverage|units?|lots?|contracts?|quantity|distance|width|stops?|risks?|` +
  `rewards?|reward-to-risk|margin|buffer|room|move|gains?|cushion|target|error|deviation|score|returns?|(?<!\\b(?:opposite|cop(?:y|ied|ying)|mirror(?:ed|ing)|coordinated|automated|hedged) )(?:positions?|trades?)|entry|exit|price|notional|budget|balance|equity|` +
  `results?|figures?|numbers?|values?|answers?|total|count|streak|ATR|volatility|correlation|(?<!\\d )(?:days?|hours?)|R)(?: (?:is|of|at|to|under|over|below|above|around|near))?)[:\\s]*\\(?$`, "i");
// how a bare citation is written: what comes before it with what may follow, or what it says
const CITE_BEFORE = /(?:(?<![A-Za-z√])\((?:[^()\n]{0,60}[,;] ?)?|\[|\b(?:break(?:s|ing)?|broken?|(?:wording|text|words) of|(?:set out|found|listed|written) at|read|check|breach(?:es|ed|ing)?(?: of)?|violat(?:es?|ed|ing|ions? of)|lifts?|overrides?|against|under|per|see|by|from|(?:way|gets?|getting|work) (?:a?round)|in|look at|as) )$/i;
const CITE_NEXT = /^(?:\s*(?:$|[,.;:)\]!?—–\n]|\((?!\d))|\s+(?:and|or|an?|any|no|you|if you want|the|for the|too|as well|because|since|which|read|bars?|prohibits?)\b)/i;
const CLAUSE_SAYS = new RegExp(`^,? (?:which |that )?(?:also |both |separately |then )?(?:prohibits?|bars?|bans?|forbids?|rules? (?:it |that |this )?out|sets? (?:out|the (?:age|split|order|refund))|says?|states?|covers?|requires?|permits?|names?|asks?|limits?|appl(?:y|ies)|decides?|settles?|lists?|refunds?|puts? it|allows? (?:one|only|no)\\b|gives?\\b(?! you)|looks? at|counts?\\b(?! as)|leaves?\\b(?! you| room| about| no)|treats?|deals? with|turns? on|talks? about|speaks? (?:of|to)|excludes?|exempts?|mentions?|refers? to|describes?|defines?|cares? about|goes by|answers?|` +
  `(?:is|are) (?:the (?:clause|one|rule|part|section|place)\\b|what (?:bars?|prohibits?|covers?|says?)\\b|about (?!right|half|twice|double|average|normal|enough|what you|the same|the (?:size|most)|[\\d$]))|(?:is |are )?on (?:where|who|hiding|residen\\w*|location|VPNs?|signals?|refunds?)\\b|for (?:the |your )?(?:profit split|split|refund|entry fee|fee|age)\\b|(?:an?|any|no) VPN\\b)|^,? \\(?read (?:on )?\\d{4}-\\d{2}`, "i");
// a table's own column of clauses: the cell above it, in the header, says so
function clauseColumn(all, start, line) {
  if (!/^\s*\|/.test(line)) return false;
  const rows = all.slice(0, start).split("\n"); rows.pop();
  let k = rows.length; while (k > 0 && /^\s*\|/.test(rows[k - 1])) k--;
  return /^[\s:|-]+$/.test(rows[k + 1] || "") && /\b(?:clauses?|sections?|Terms|ToU)\b/i.test(rows[k].split("|")[line.split("|").length - 1] || "");
}
// A sentence about the trade itself (a coin, its stop, risk, loss, margin) states figures: there only "Terms 6.3", written out,
// is a clause. "The largest position in ETH (6.3)" is a size, "under the Terms, 5.5 is the most ETH you can hold" too
const TRADE = /\b(?:entry|stops?|stopped|quantity|margin(?! (?:limits?|penalt))|leverage|notional|(?<!\b(?:maximum|max|daily) )los(?:es?|ing|s|ses)(?! limits?)|risk(?:s|ed|ing)?(?! management)|reward|R-multiple|budget|room|units?|coins?|exposure|(?:your|(?:is|be) the) size)\b/i,
  COIN = /\b(?!VPN|KYC|FAQ|RTP|UTC|USA|UAE)[A-Z]{3,5}\b|\dR\b/;
function sentenceAt(all, i, n) {
  const line = all.slice(all.lastIndexOf("\n", i - 1) + 1, i), from = Math.max(0, ...[...line.matchAll(/[.!?] /g)].map((m) => m.index + 1));
  return line.slice(from) + "#" + all.slice(i + n).match(/^(?:(?![.!?](?:\s|$))[^\n])*/)[0];
}
const inTrade = (all, i, n) => { const s = sentenceAt(all, i, n); return TRADE.test(s) || COIN.test(s); };
const IN_BRACKETS = /\((\d{1,2}\.\d{1,2}(?:(?:, | and |, and |; )\d{1,2}\.\d{1,2})*)(?=\)|,? read (?:on )?20\d\d)/g;
function dropCitedClauses(text, asked, given) {
  let t = text.replace(/\[([^\]\n]{1,200})\]\([^)\s]{0,400}\)/g, "$1");   // a link is its words
  // Alone in its brackets, or with its read date there, one that this turn's tools cite is a citation in a sentence about what it is about, whatever trade
  // that names and though the answer names no Terms: "Yes, once, in writing (10.5).", "in USDT, to a wallet in your own name (14.4)" (2026-12-29)
  if (given && given.length) t = t.replace(IN_BRACKETS, (m, list, i, all) => (list.match(/\d+\.\d+/g).every((k) => given.includes(k) && CLAUSE_SUBJECT[k] && CLAUSE_SUBJECT[k].test(sentenceAt(all, i, m.length))) ? "(" : m));
  const named = /\b(?:Terms|ToU)\b|(?:['’]s|\bits)(?: own)? terms\b/.test(t);
  const loose = (m) => /^\D*(?:[,:]|\b(?:at|in) )\D*\d/.test(m) || (/^\D/.test(m) && !m.match(/\d+\.\d+/g).every((k) => TERMS_CLAUSES.includes(k)));   // "Terms, 5.5", or no clause of the list
  for (const rx of CLAUSES) t = t.replace(rx, (m, i, all) => (loose(m) && inTrade(all, i, m.length) ? m : " "));
  if (!named) return t;
  return t.replace(LISTED, (m, i, all) => {
    const start = all.lastIndexOf("\n", i - 1) + 1, line = all.slice(start, i), before = all.slice(Math.max(0, i - 80), i), after = all.slice(i + m.length, i + m.length + 120);
    if (inTrade(all, i, m.length)) return m;
    if (clauseColumn(all, start, line)) return " ";
    const is = (where) => m.match(/\d+\.\d+/g).some((k) => CLAUSE_SUBJECT[k].test(where)), label = (line.match(/^\s*(?:[-*•]\s*|\d+[.)]\s*)?([^:|]{3,80})[:—–]\s*$/) || [])[1];
    const cited = (/^\s*(?:[-*•]\s*|\d+[.)]\s*|#+\s*)?$/.test(line) && /^\s*[:—–]/.test(after)) || /\bnothing in $/i.test(before) || CLAUSE_SAYS.test(after) || ((CITE_BEFORE.test(before) || /\bthat one(?:['’]s| is) $/i.test(before)) && CITE_NEXT.test(after)) ||
      (label && /^[.,;]?\s*(?:\n|$)/.test(after) && is(label)) || is((after.match(/^ \(([^)]*)\)/) || [])[1] || "") || (i === 0 && /^\./.test(after) && /\b(?:clause|section|rule|part)\b/i.test(asked));
    return cited && !FIGURE_BEFORE.test(before) && is(all.slice(Math.max(0, i - 240), i + 160) + " " + asked) ? " " : m;
  });
}
const NOT_FIGURES = [/https?:\/\/\S+/g, /\b\d{4}-\d{2}-\d{2}\b/g, new RegExp(`\\b\\d{1,2} ${MONTHS},? \\d{4}\\b`, "g"),
  new RegExp(`\\b${MONTHS} \\d{1,2},? \\d{4}\\b`, "g"), /\b\d{1,2}:\d{2}\b/g, /\bUTC\s?[+−-]\s?\d+\b/g, /\b\d+(?:\([a-z]+\))+/g,
  /\b[sS]\.\s?\d+\b/g, /\b\d+\.[ivx]+\b/g, /\b\d\s?-?\s?(?:step|phase)\b/gi, /\b(?:stage|step|phase|level|section|tier|part|rule)\s\d+\b/gi,
  /^\s*(?:#+\s*)?\d+[.)]\s/gm, /(?<![$\d,.])\b(?:19|20)\d\d\b(?![,.]?\d)/g];
// JSON writes a price under a millionth with an exponent: 3.4e-7 is one number, not a 3.4 and a 7
const NUM_RX = /(?<![\p{L}\p{N}_.])(\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?(?:e[+-]\d+)?)(?=(\s?%|\sper ?cent|\s(?:trade|day|bar|loss|win|hour|minute|account|configuration)(?:s|es)?|R|x|×|k)?(?![\p{L}\p{N}_]))/gu;
const numbersIn = (t) => [...String(t || "").matchAll(NUM_RX)].map((m) => { const s = m[1].replace(/,/g, ""); return { s: m[1], v: +s, dec: decimalsIn(s), unit: m[2] || "" }; });
// a price as people write it: .08, 8 cents, 8¢, 14ish, 3.4 × 10⁻⁷
const plainly = (t) => String(t || "").replace(/(?<![\w.])\.(?=\d)/g, "0.").replace(/(\d)ish\b/gi, "$1")
  .replace(/(?<![\w.,])(\d+(?:\.\d+)?)\s?(?:¢|cents?\b)/gi, (m, x) => (x / 100).toFixed(decimalsIn(x) + 2))
  .replace(/(\d(?:\.\d+)?)\s?×\s?10(⁻?)([⁰¹²³⁴⁵⁶⁷⁸⁹]+)/g, (m, x, sign, e) => x + "e" + (sign ? "-" : "+") + [...e].map((c) => "⁰¹²³⁴⁵⁶⁷⁸⁹".indexOf(c)).join(""));
// every number in the tools' inputs and results: [{ input, result }]. A clause of Bitfunded's that a tool quotes ("ToU 9.1(b)")
// is no figure there either: its digits would let "the position is 9.1 units" through. Another firm's clauses, and one that
// CLAUSE_SUBJECT doesn't hold, still count, or an answer that cites them would be sent back. So do all of them for an answer
// in another language, whose own way of citing isn't read here
const TOOL_CLAUSES = [...CLAUSES, new RegExp(`\\(${ONE}(?=[),])`, "g")];
const unquoted = (s) => (/bitfunded/i.test(s) ? TOOL_CLAUSES.reduce((x, rx) => x.replace(rx, (m) => m.replace(/\d+\.\d+/g, (n) => (TERMS_CLAUSES.includes(n) ? " " : n))), s) : s);
const clausesCited = (log) => [...new Set((log || []).map((t) => JSON.stringify([t.input, t.result])).flatMap((s) => TOOL_CLAUSES.flatMap((rx) => s.match(rx) || [])).flatMap((m) => m.match(/\d+\.\d+/g)))];
const toolNumbers = (log, answer) => { const english = answer == null || /\b(?:the|your?)\b/i.test(answer);
  return [...new Set((log || []).map((t) => JSON.stringify([t.input, t.result])).flatMap((s) => (english ? unquoted(s) : s).match(/\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?(?:e[+-]\d+)?/g) || [])
    .map((s) => s.replace(/,/g, "")))]; };
// The prices of each trade size_trade worked out, with how far a rounding may move one: a tenth of the stop distance. From 0.0821 with a stop at 0.0815, a target
// of 0.0833 isn't "0.08": that is under the entry (2026-12-29)
const tradePrices = (log) => (log || []).flatMap(({ result }) => {
  const row = ((result || {}).working || []).find((w) => Array.isArray(w.value) && /^(?:long|short)$/.test(w.value[0]));
  return row ? [row.value[1], row.value[2], result.target].filter((p) => p != null).map((p) => [p, Math.abs(row.value[1] - row.value[2]) / 10]) : [];
});
// the figures the tools give as a percent and never as anything else: a fee of 0.04% is no reason for a target of "$0.04"
const percentsOnly = (log) => { const is = { true: new Set(), false: new Set() };
  for (const m of (log || []).map((t) => JSON.stringify([t.input, t.result])).join(" ").matchAll(/(_pct\w*":\s?)?(?<![\d.])(\d+(?:\.\d+)?(?:e[+-]\d+)?)(\s?%)?/g)) is[!!(m[1] || m[3])].add(+m[2]);
  return [...is.true].filter((v) => !is.false.has(v)); };
const within = (n) => 0.5 * 10 ** -n.dec + Math.min(1e-9, 10 ** (-n.dec - 3));      // the tool's value, rounded as the reply shows it
// the prices a number rounds, where that moves one of them further than its trade allows; none where it is one of them itself. Two trades in a turn can have prices
// so near each other that a number is fair for one and not for the other: it is sent back too, with both, since nothing here says which was meant
const tooCoarse = (n, prices) => { const near = n.unit ? [] : (prices || []).filter(([p]) => Math.abs(n.v - p) <= within(n));
  return near.every(([p, far]) => Math.abs(n.v - p) <= far) || near.some(([p]) => Math.abs(n.v - p) <= p * 1e-9) ? [] : near.map(([p]) => p); };

// given: the clauses this turn's tools cite (clausesCited); prices: its trades' own (tradePrices); percents: percentsOnly
function unsupportedNumbers(text, allowedTexts, allowedNums, given, prices, percents) {
  // "min(480,700)" is two numbers, not 480,700
  let t = plainly(String(text || "").replace(/\*\*|__|`/g, "")).replace(/\b(min|max)\((\d[\d.]*),(\d[\d.]*)\)/g, "$1($2, $3)");
  t = dropCitedClauses(t, (allowedTexts || []).join(" "), given);
  for (const rx of NOT_FIGURES) t = t.replace(rx, " ");
  const tools = (allowedNums || []).map((x) => +String(x).replace(/,/g, "")).filter((v) => Number.isFinite(v)), theirs = (allowedTexts || []).flatMap((x) => [...numbersIn(x), ...numbersIn(plainly(x))]),
    allowed = [...PUBLISHED_NUMBERS, ...tools, ...theirs.map((n) => n.v)], others = tools.filter((a) => !(percents || []).includes(a) && !(prices || []).some(([p]) => p === a)), far = Math.min(...(prices || []).map((p) => p[1]));
  // 25% for 0.25. A trade's price rounded too far (0.08 for 0.0833) passes only as a number the user wrote, or one as near it as a price has to be, or as another
  // figure of the tools', which is no percent and not nothing: 0.00 is no 0.00000034. A bare 0 is a count
  const ok = (n) => { const tol = within(n);
    return tooCoarse(n, prices).length ? (!n.v && !n.dec) || theirs.some((x) => !x.unit && Math.abs(x.v - n.v) <= far) || (n.v > 0 && others.some((a) => Math.abs(n.v - a) <= tol))
      : allowed.some((a) => Math.abs(n.v - a) <= tol || Math.abs(n.v - a * 100) <= tol || Math.abs(n.v - a / 100) <= tol); };
  // the numbers of a written chain that holds and rests on supported numbers. One that is short for a price too, but on its own line and as a term, never as what
  // the sum comes to: "$100,000 × 0.06 = $6,000" is right beside a coin of 6 cents, "0.0821 + 2 × 0.0006 = 0.08" isn't
  const exempt = new Set(), lines = t.split("\n"), terms = lines.map(() => new Set());
  for (const [at, l] of lines.entries()) {
    const line = l.replace(/(\d),(?=\d{3}(?!\d))/g, "$1"), parts = line.split(/\s(=|≈)\s/), pairs = [];
    for (let i = 0; i + 2 < parts.length; i += 2) { const lr = arithSides(parts[i], parts[i + 2]); if (lr) pairs.push([lr, parts[i + 1] === "≈"]); }
    if (!pairs.length || !pairs.every(([[L, R], ap]) => arithHolds(L, R, ap))) continue;
    const exprs = pairs.flatMap(([[L, R]]) => [L, R]);
    if (!exprs.some((x) => numbersIn(x.s).every(ok) && (x.ops || x.single))) continue;
    for (const x of exprs) for (const n of numbersIn(x.s)) { if (!tooCoarse(n, prices).length) exempt.add(n.v); else if (x.ops) terms[at].add(n.v); }
  }
  const out = [];
  for (const [at, l] of lines.entries()) for (const n of numbersIn(l)) if (!ok(n) && !exempt.has(n.v) && !terms[at].has(n.v) && !out.includes(n.s)) out.push(n.s);
  return out;
}

module.exports = { sentenceAt, clausesCited, tradePrices, percentsOnly, tooCoarse, CLAUSES, arithTokens, arithParse, arithSides, arithHolds, MATHY, PUBLISHED_NUMBERS, TERMS_CLAUSES, numbersIn, toolNumbers, unsupportedNumbers };
