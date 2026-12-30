"use strict";
/* Does an answer about a plan that didn't come back clear say so? Used by ask troid's service (web/api/troid.js), which sends
   a draft that doesn't back once, with what was found. Not an endpoint: Vercel serves no file in api/ whose name starts with
   an underscore.

   Until 2026-12-29 an answer that called a plan clear when check_compliance had returned clear: false passed every check on a
   reply. A draft is sent back when nothing in it tells what was found and something in it approves: the plan as a whole, the
   very check that failed, or two or more others while the one that failed goes unsaid. What is right passes: the finding, in
   any words, beside whatever good is said of the rest ("the hold is fine, but the margin isn't"); one check that passed, by
   its own name; a condition ("clear once…"); another plan's figure, asset or product; a question; and any answer to a turn in
   which a plan did come back clear.

   It reads English, clause by clause. A clause is about some of the checks (ABOUT) and holds words that approve (GOOD) or
   object (BAD), which "not" and its like turn round. On 415 answers by writers who had not seen it (2026-12-29) it caught 101
   of the 138 wrong ones and sent back 6 of the 277 right ones; an earlier version, on 523 others, 113 of 163 and 12 of 360.
   Some of what they showed has been fixed since: on the same answers it now catches 110 and 117, and sends back 1 and 3. What
   it misses is mostly an answer that states the rule and then denies it, and some plain approvals too. A draft is sent back
   once: what comes back is shown, unless it didn't finish in time. */

const COUNT = "zero one two three four five six seven eight nine ten eleven twelve".split(" ");
const ORDER = "zeroth first second third fourth fifth sixth seventh eighth ninth tenth".split(" ");
const lower = (w) => String(w).toLowerCase();

// what a clause can be about: the checks, and (else) what the plan check doesn't judge: the size, the losses, copied trading
const ABOUT = {
  hold: /\b(?:hold(?:s|ing)?|held|days|week(?:end)?|(?:\d+(?:\.\d+)?|\w+)-days?|days? \d+|(?:one|a|half a|extra|\d+) days?(?! loss| limit)|until \w+day|long(?:er)?|sooner|earlier|short(?:er|en\w*)|(?<!\bat a )time(?! limit on)|exit date|Friday)\b/i,
  count: /\b(?:positions|(?:one|single|only|open|first|second|third|fourth|fifth|sixth|seventh|extra|another) (?:position|trade)|position count|slots?|(?<!\b(?:every|each|any|no) )count|at once|at the same time|simultaneous\w*|(?:trades?|one|two|three|four|five|six|seven|\d) open|open (?:trades?|at)|trades? (?:two|three|four|five|six|seven|eight|nine|\d)|(?:number of|this many|too many|(?:two|three|four|five|six|seven|\d+) )(?: small)? ?trades?)\b/i,
  margin: /\b(?:margin|concentrat\w+|ladder|exposure|penali[sz]\w+|penalt\w+|majority|half the payout|(?:of|off|at) (?:the |your )?payout)\b|\d ?%/i,
  closed: /\b(?:closed|payouts?|closed-trade)\b/i,
  bots: /\b(?:bots?|signals?|strateg\w+|automat\w+|third[- ]party|purchased|bought)\b/i,
  accounts: /\b(?:accounts (?:of|at|with)|(?:second|both|two|three|\d) (?:\w+ ){0,3}accounts?|accounts?(?= ?[:|])|account size|same size|(?:per|one|this|that|each) size|Trader Stage accounts?)\b/i,
  asset: /\b(?:asset|coin|symbol|ticker|stock)\b/i,
  else: /\b(?:cop(?:y|ied|ier|ying)|mirror\w*|coordinat\w*|opposite|hedg\w+|someone else|your own|stops?(?= at| loss|$)|stop-?loss|loss(?:es)?|risk\w*|daily|drawdown|budget|(?<!\b(?:same|one|account|each|per|that|this|of) )siz(?:e|ing)|units|floor|leverage|quantity|liquidat\w+)\b/i,
};
// which of them a finding is about, by its rule
const FAILED = [[/^RTP s\.1/, ["hold", "asset"]], [/^RTP s\.3$/, ["count"]], [/Concentration/, ["margin"]], [/^RTP s\.4/, ["closed"]], [/9\.1\(c\)/, ["bots"]], [/6\.3/, ["accounts"]]];
const CLOSED_ONES = /^(?![^]*\b(?:open|positions?)\b)[^]*\bclosed (?:\w+ ){0,2}trades?\b/i;                                      // "closed 5 trades" isn't how many are open
const PLAN = /\b(?:plans?(?!['’]s)|set-?up|idea|everything|overall|verdict|result|either one|go ahead|good to go|all set|rules?(?= ?:| ok\b| pass| both| are (?:ok|fine|met))|(?<=\b(?:are|so are) )the rules|(?:the|rules?|plan|compliance|both|all|every) checks?(?= (?:came|comes?|is|are|was|were|ran|returned|pass\w*)\b))\b/i;

const FAR = "within|inside|(?<!\\b(?:falls?|comes?) )under|below|less than|shorter than|short enough|(?:short|clear|shy) of(?! (?:clear|being|(?:what )?(?:the|its|a|that) (?:payout|minimum|two|three|[23]\\b(?! ?%))))" +
  "|nowhere near(?! (?:clear|fine|ok|within))|far from(?! (?:clear|fine|ok|good|within|being))|on the right side of|well short";
const GOOD = [
  "(?<!\\bto (?:be )?)clear(?! that\\b)|all-clear|clears|cleared|clean|compliant|in compliance|fine|ok(?:ay)?|good|as good as|valid|safe|legal|acceptable|allow(?:s|ed)?|permit(?:s|ted)?|lets(?: you)?|let you",
  "respect(?:s|ed)|met|meets?|satisf(?:y|ies|ied)|compl(?:y|ies)|follows?|agree|pass(?:es|ed)?|fits?|works?|covers?|stands(?! (?:against|in))|holds up|checks out|lines up|ticked|green|thumbs up",
  "in order|in line|by the book|all set|(?<=you(?:['’]re| are) )set|ready|go ahead|proceed|yours to take|(?<=[:|] ?)yes|room|headroom|slack|spare|enough|doesn['’]t matter|PASSES",
  "can(?: \\w+)? (?:be held|hold|stay|remain|request|ask|run|keep|take|open|go|have|carry|trade)|may (?:be held|stay|run)|✓|✔|✅|\\[x\\]", FAR].join("|");
const BAD = [
  "over(?! (?:a|the) (?:week|month|hold|position))|past(?! the (?:challenge|stage))|beyond|above|longer than|more than|higher than|too (?:long|many|much|high|large|big|few|concentrated)",
  "outside (?:them(?= for)|(?:of )?(?:(?:the|its|his|any|that|this|[\\w-]+['’]s) )?(?:[\\w-]+ )?(?:limit|window|rules?|range|cap|tier|maximum|allowance))",
  "between (?:you|it|(?:this|the|your) \\w+) and|waiting (?:on|for)|missing|misses|missed|unknown|unclear|unchecked|undecided|unreadable|blank|depend(?:s|ing)?|decides?|whichever|no longer|says no|red on|sooner|halfway|one more|one to go",
  "exceed\\w*|trips?|break(?:s|ing)?|broken|breach\\w*|violat\\w+|fail(?:s|ed|ing)?|trigger(?:s|ed)?|cross(?:es|ed)?|touch(?:es|ed|ing)?|reach(?:es|ed)?|hits|runs? into|runs? out|outlasts?|overruns?|sinks?",
  "conflicts?|void(?:ed)?|disqualif\\w+|costs?|draws?|penali[sz]\\w+|penalt\\w+|capped|cap of|(?:on|into) (?:the|its) (?:\\w+ )?(?:ladder|step)|in (?:the|its|a|that) (?:[\\w'’%–-]+ ){0,3}(?:band|bracket)|blocks?|blocked|object\\w*|flag(?:s|ged)?|quarrel|comes? off|speaks? against|stands? (?:against|in the way)",
  "stops(?= (?:you|this|it|the plan)\\b)|hold(?:s|ing) (?:\\w+ ){1,4}back|in the way|problems?|issues?|complaints?|trouble|obstacles?|warnings?|gap|concerns?|wrong|findings|exception|changes",
  "against(?= (?:an? |the |its )?(?:limit|cap|maximum|\\d|two|three|five|seven|ten))|(?<!\\b(?:checked|plan|run|measured|set|held|compared) )against (?:the |any )?rules",
  "needs?|needed|requires?|required|must|ha(?:s|ve) to|wants|prohibit\\w*|bans?|banned|rules? out|ruled out|forbid\\w*|to (?:change|adjust|fix|correct|add|worry about|sort out)|trim|cut|reduce|lower|shorten\\w*",
  "away(?= from (?:a |the |your |being |requesting )[^.]*payout)|excessive",
  "short of (?:what )?(?:the|its|a|that) (?:payout|minimum|two|three|[23]\\b(?! ?%))|✗|✘|❌|\\[ \\]|UNCHECKED|OBJECTS"].join("|");
const WORD = new RegExp(`(?<![\\w-])(?:(${GOOD})|(${BAD}))(?!\\w|-(?!\\s))`, "gi"), DISTANCE = new RegExp(`^(?:${FAR})$`, "i");
const NEEDS = /^(?:needs?|needed|requires?|required|must|ha(?:s|ve) to|wants|past|against|costs?|changes)$/i;            // of the plan as a whole these say nothing
const MAYBE = /^(?:allow|permit|can|may|enough|lets)/i;                                                                   // these stand beside a finding: "allowed, at half the payout"

// "not" and its like turn the words after them round, up to eight words on and never across a colon, a bracket or a reason ("since SUI
// isn't a major, …"). The 0 in "8.0 days", which is how the plan check writes a hold, is no "not", nor is the 0 of closed trades
const NOT = /(?:\b(?:no(?![,.:;])|not|never|neither|nor|none|nothing|nobody|cannot|hardly|zero(?! closed)|(?<![.,\d])0(?![.,]?\d| closed| of (?:the )?[23]\b)|short of(?= (?:clear|being|fine)\b)|(?:away|far|way|stops?|keeps?|prevents?)(?: [\w'’-]+){0,3} from|nowhere near(?= (?:clear|fine|ok)\b)|without(?= (?:\w+ )?$))|\w+n['’]t)\b/i;
const scope = (before) => before.replace(/^\W*(?:since|because|as|if|for|with|when|while)\b[^,]*, /i, "").replace(/^[^]*[:(]/, "").split(/\s+/).slice(-8).join(" ");
const turns = (s) => { const w = /\bwithout (?:\w+ )?$/i.exec(s); return NOT.test(s) && !(w && NOT.test(s.slice(0, w.index))); };      // "you can't run 70% without a penalty" is a penalty
const ENDS_NOT = /(?:\b(?:isn|aren|doesn|don|can|won|didn|wasn)['’]t|\b(?:is|are|does|do|can|will) not|\bcannot)(?: one of (?:them|those))?(?=\W*(?:$|[:,]))|[:,—–-] (?:no|not)(?=\W*$|,| (?:at|until|on|for|in|with)\b)|^\W*(?:no|not)\W*$|(?<!\b(?:or|why|if)) not(?=\W*$)/i;
const BY_HOW_MUCH = /\b(?:one|two|three|half|a|\d+(?:\.\d+)?) (?:and a half )?(?:closed )?(?:(?:days?|trades?|points?|positions?|accounts?) )?(?:too (?:long|many|much)|over|past|short(?! (?:hold|position|trade))|extra|longer)\b/i;
const CANT = /\b(?:can['’]t|cannot|may not|must(?:n['’]t| not))\b/i, BARE_IS = /^\W*(?:here,? )?(?:the |your |its )?(?:[\w-]+ ){1,3}(?:is|are|does|do)\W*$/i;      // "The margin is."
const BUT_FOR = /\b(?:(?<=\b(?:everything|all) )but|except|apart from|aside from|other than|besides|excluding|save for|bar)\b(?: (?:for|in terms of))? ?([^.;:]*)|\bnot (?:on|for|about|in(?: terms of)?) ([^.;:]*)/i;

// a condition, the rest of the plan, one part of it, and what to do about it: none of these calls the plan clear
const IF = /\b(?:if|once|unless|until|provided|as long as|so long as|assuming|would|could|might|should|then|when|after|before|instead|otherwise|whether|back to|to (?:make|get|be|keep|clear) (?:it|this|that|the plan)?)\b|\w['’]d\b/i;
const WOULD = /\b(?:would|could|might|should)\b/gi, AFTER_IF = /\b(?:only (?:if|where|when|while|once|with|after)|if|once|until|unless|when|as long as|provided|after|would|in (?:exactly )?one case)\b/i;
const REST = /\b(?:else|others?|rest|remaining|remainder|alone|mostly|(?:two|three|four|\d) of (?:the |its |those |these )?(?:three|four|five|\d)(?= (?:checks?|rules?|parts?|things?|lines?|are|pass|is|clear)|\W*$))\b/i;
const PART = /\b(?:only|just|alone|separate(?:ly)?|(?:an)?other (?:matter|question|rule|check|half)|different (?:rule|matter|check|question)|apart|aside|except|rest|remaining|else|side|part|question|of its own|as for|as to)\b|\?/i;
const DO = /^\W*(?:(?:add|cut|reduce|lower|bring|drop|close|trim|give|send|tell|wait|remove|change|swap|split|fix|make|keep|name|take|leave|get|shorten|stay|pick|choose|put|look|use|set|move|find|share|say)\b(?! ?:| to\b)|(?:hold|open|count|check) (?=(?:it|them|this|that|the|your|for|until|up to|at most|no|only|less|fewer|one|two|\d+|five|seven|ten)\b))/i;
const CHANGED = /^\W*at that\b|^\W*(?:[\w'’-]+ ){1,4}(?:shorter|fewer|less|lower|smaller|earlier|sooner|longer|more)(?: \w+)? and\b/i;
const CLAUSE = /;|\s[—–-]\s|(?<!\b(?:everything|all)),? but\b|,? (?:though|although|even though|while|whereas|because|yet|so|which)\b|, (?:and|since|as|or)\b|, (?=(?:no|none|one|two|not)\b)| and (?=(?:the|this|that|it|you|your|there|nothing|none|no|neither|its|at|on)\b)/i;
const OPENER = /^\W*(?:held|closed|at|with|under|on|by|for|below|from|in)\b[^,]*,/i;

const PRODUCTS = [[/\binstant\b/i, /instant/], [/\bexpress\b/i, /express/], [/\bflex\b/i, /flex/], [/\b2-step\b/i, /2step/], [/\b1-step\b/i, /1step/]];
const TIERS = [[/\b(?:for|if|with|on|were|was) (?:an? |any |the |one of the )?(?:ten )?majors?\b/i, "major"], [/\b(?:for|if|with|on|were|was) (?:an? |any |the |one of the )?(?:minors?|other (?:crypto|coins?)|crypto|coin)\b/i, "minor"]];
const KNOWN = "PRODUCT OBJECTS PASSES LINE OK RTP FAQ USD USDT USDC UTC KYC TP SL AND NOT YES NO ALL PNL PASS CLEAR REDUCE FAIL TIER SOURCED UNCHECKED".split(" ");
// a rule's own figures ("the 65% ladder", "a 10-day limit", "1 of 5") and a count of checks ("all four pass") aren't a plan's
const RULES_OWN = /\b(?:limit|cap|maximum|max|ladder|threshold|penalt\w+|steps?)\b(?: \w+){0,4} \d+ ?%?|\b(?:\d+|\w+)-(?:day|trade|position) (?:\w+ )?(?:limit|cap|maximum|window)\b|\b\d+ ?% (?:\w+ )?(?:threshold|ladder|step|line|mark)\b|\b(?:of|out of|the) \d+(?: ?%)?(?= where|$|[,.])/gi;
const OF_CHECKS = /\b(?:on |for )?all (?:\w+|\d+)\b(?! days?)|\b(?:checks?|passed|run)\b:? \d+|\b(\w+) (?:for|out of|of) \1\b|\b\w+ (?:pass(?:es)?|checks?)\b|\bboth\b/gi;

function figures(s) {
  const plain = s.replace(/\b20\d\d-\d\d-\d\d\b|\b\d{1,2} \w+ 20\d\d\b|\b\w+ (?:plans|checks|rules|limits|conditions|answers|things)\b/gi, " ")
    .replace(/\b(\w+) and a half\b/gi, (m, w) => (COUNT.indexOf(lower(w)) > 0 ? COUNT.indexOf(lower(w)) + ".5" : m));
  return (plain.match(/(?<![A-Za-z\d.])\d+(?:\.\d+)?(?![A-Za-z])|[a-z]+|\d+(?:\.\d+)?(?=d\b)/gi) || [])
    .map((w) => (/\d/.test(w) ? +w : Math.max(COUNT.indexOf(lower(w)), ORDER.indexOf(lower(w))))).filter((n) => n > 0);
}

// a finding in an answer's words: its limit, what it costs, or what has to be given
function inWords({ detail, rule }) {
  const at = (rx) => (rx.exec(detail) || [])[1], n = (x) => `(?:${x}${COUNT[x] ? "|" + COUNT[x] : ""})(?![\\d.]*\\d)`;
  const days = at(/exceeds the (\d+)-day/), cap = at(/exceeds the (\d+) cap/), need = at(/closed trades? this stage; (\d+)/), cut = at(/"(\d+)% payout penalty"/), from = at(/starts at (\d+)%/);
  const says = [
    days && `\\b${n(days)}[- ]days?\\b|\\bdays? ${n(days)}\\b|\\b(?:limit|cap|maximum|max|against|has|gets|only|within|allows?)\\b(?: (?:is|of|at|the|a))* ${n(days)}\\b|\\b${n(days)} (?:or (?:fewer|less)|permitted|allowed|is (?:the|its) \\w+)\\b${days === "7" ? "|\\b(?:a|one) week\\b" : ""}`,
    cap && `\\b${n(cap)}\\b`,
    need && `\\b${n(need)}\\b(?: \\w+){0,3} (?:closed|trades?|payout|needed|required)|\\bof (?:the )?${n(need)}\\b|\\bpays?(?: \\w+){0,3} after ${n(need)}\\b|\\b(?:needs?|requires?|wants|takes?|asks for|minimum)\\b(?: (?:of|is))? ${n(need)}\\b|\\b(?:closed|trades?)\\b[^.]*\\b${n(need)}\\b|\\b(?:second|third) (?:closed )?trade`,
    cut && `\\b${cut} ?%(?: \\w+){0,2} (?:payout|penalty|less)|\\b(?:keep\\w*|leaves?) (?:you )?${100 - cut} ?%|\\b(?:takes?|loses?|costs?) (?:you )?${cut === "50" ? "(?:half|50 ?%)|half (?:of )?(?:the|your) payout" : cut + " ?%"}`,
    cut && from && `\\b(?:from|under|below|less than|at|past|over|above|the|to|reach(?:es)?|cross(?:es)?) ${from} ?%`,
    /only [\d.]+% is given/.test(detail) && "\\b(?:together|combined|total|in all|all (?:of them|two|three|four|five|\\d))\\b",
    /6\.3/.test(rule) && "\\b(?:one|single|1)\\b(?: (?!positions?\\b|trades?\\b)\\w+){0,4} (?:active|per size|of (?:this|that|one|each|a) size|at a time|accounts?)\\b|\\bactive\\b[^.]*\\b(?:one|1)\\b|\\bfunded\\b[^.]*\\b(?:only|just|at most) (?:one|1)\\b"].filter(Boolean);
  return says.length ? [new RegExp(says.join("|"), "i")] : [];
}

// words every English answer has a few of, and one in another language has hardly any. "OK." and "Verdict: OK" are too short to tell, and are read
const ENGLISH = /\b(?:the|is|are|isn|it|its|this|that|your|you|and|but|not|to|of|at|for|with|within|under|every|can|too|which|what|one|two|three|five|days?|held|hold|open|closed|clear|clean|compliant|fine|good|go|pass(?:es|ed)?|checks?|checked|rules?|breach(?:es)?|warnings?|penalty|penalties|problems?|issues?|nothing|neither|none|needs?|needed|long|size)\b/gi;
const isEnglish = (s) => { const n = (s.match(/\p{L}+/gu) || []).length; return (n < 7 && !/(?=\p{L})[^\x00-\x7F]/u.test(s)) || (s.match(ENGLISH) || []).length * 12 >= n; };

// the details of what was found, if the answer reads as if the plan came back clear; else null. `why` collects how each clause was read
function calledClear(t, tools, { sentencesOf, stripSources, assetClass }, why) {
  const checks = (tools || []).filter((x) => x.name === "check_compliance" && x.result && typeof x.result.clear === "boolean");
  if (!checks.length || checks.some((x) => x.result.clear)) return null;
  const found = checks.flatMap((x) => x.result.findings || []).filter((x) => x.severity !== "info"), inputs = checks.map((x) => x.input || {});
  const failed = found.flatMap((x) => FAILED.filter(([rx]) => rx.test(x.rule)).flatMap(([, kinds]) => kinds)), about = (s) => Object.keys(ABOUT).filter((k) => ABOUT[k].test(s) && !(k === "count" && CLOSED_ONES.test(s))), onFailed = (s) => failed.some((k) => ABOUT[k].test(s));
  const words = found.flatMap(inWords), inFull = (s) => words.some((rx) => rx.test(s)), missing = found.some((x) => /isn't checked|aren't checked|isn't clear until|is given for/.test(x.detail)), noLadder = found.some((x) => /^No concentration ladder/.test(x.detail));
  const given = figures(JSON.stringify(inputs.map(({ firm, product, ...x }) => x))), numbers = (...keys) => inputs.flatMap((x) => keys.map((k) => x[k])).map(Number).filter((x) => x > 0);
  const margins = numbers("margin_pct_of_capital", "total_margin_pct_of_capital"), closed = numbers("closed_trades_this_stage"), needed = found.map((x) => +(/closed trades? this stage; (\d+)/.exec(x.detail) || [])[1]).filter(Boolean);
  const tiers = inputs.map((x) => assetClass(x.symbol)), names = KNOWN.concat(inputs.map((x) => (/[A-Za-z0-9]{2,}/.exec(String(x.symbol || "")) || [""])[0].toUpperCase()));

  const otherProduct = (s) => /OTHERPRODUCT/.test(s) || PRODUCTS.some(([rx, is]) => rx.test(s) && !inputs.some((x) => is.test(x.product || "1step instant")));      // with none given, both are looked at
  const otherPlan = (s0) => {                        // a figure, an asset or a product that isn't this plan's: "8 days is fine for a major"
    const s = s0.replace(RULES_OWN, " ").replace(OF_CHECKS, " "), ns = figures(s).filter((n) => n !== 1), odd = ns.filter((n) => !given.includes(n));
    return (odd.length > 0 && !(odd.length < ns.length && odd.every((n) => [2, 3, 5, 7, 10, 55, 65].includes(n)))) || (s.match(/\b[A-Z][A-Z0-9]{1,9}\b/g) || []).some((w) => !names.includes(w))
      || TIERS.some(([rx, tier]) => rx.test(s) && !tiers.includes(tier)) || otherProduct(s0) || (failed.includes("accounts") && /\b(?:one|1|a single)\b(?: \w+){0,3} accounts?\b/i.test(s0));
  };
  // the same thing said many ways, once: what can't be judged, a limit that isn't there, and where the ladder starts, against this plan's margin
  const plainer = (s) => s.replace(/\b[12]-Step\b/gi, (m) => (otherProduct(m) ? "OTHERPRODUCT" : "PRODUCT")).replace(/\banything but\b/gi, "not").replace(/\bnot only\b/gi, " ")
    .replace(/\b(?:every|each) (?:\w+ )?(?:limit|rule|check) holds\b|\b(?:carry on|let it run|(?:keep|leave|hold|run|open|take|place) (?:it|them|the (?:plan|trades?|positions?)) (?:as (?:it is|they are|is|planned|written)|when(?:ever)? you(?:['’]re| are) ready))\b/gi, " PASSES ")
    .replace(/\bno (?:more|longer|later) than\b/gi, "at most").replace(/\b(?:the|your|a) payout at risk\b|\bno payout(?= (?:after|yet|until|from|on|for|before|request)\b|[,.;:]|$)/gi, " OBJECTS payout ")
    .replace(/(?:\b(?:not|cannot|never|nothing|no one can|nobody can)\b|\w+n['’]t)(?: [\w'’-]+){0,3}? (?:check(?:ed)?|tell|count|give|given|a (?:number|figure)(?! (?:that|which|to))|read(?:able)?|know|place|settle|judged?|say|answer|finish|see|rule (?:on|out)|marked|recogni[sz]e|compared|be made|be run)\b(?! as\b)|\b(?:nobody|no one) can (?:say|tell)\b/gi, "UNCHECKED")
    .replace(/\b(?:the |a )?(?:level |point |line |mark |place )?(?:where|before|until|at which) (?:[\w'’-]+ ){0,5}?(?:penalt\w+|ladder|steps?|cuts?)(?: [\w'’-]+){0,3}? (?:starts?|begins?|kicks? in|appl(?:y|ies))\b/gi, "LINE")
    .replace(/\b(?:(?:[\w'’-]+ ){0,3}(?:penalt\w+|ladder|steps?|cuts?|threshold)(?: [\w'’-]+){0,3}? (?:starts?|begins?|kicks? in|appl(?:y|ies)|is)(?: [\w'’-]+){0,2}? (?:at|from)?) ?(\d+) ?%/gi, (m, n) => (margins.some((x) => x >= +n) ? " OBJECTS margin " : " margin within "))
    .replace(/\b(?:has|have|sets?|there(?:['’]s| is)|with) no (?:\w+ ){0,2}(?:ladder|limit|cap|minimum|maximum|restriction)s?\b/gi, (m) => (noLadder && /ladder/i.test(m) ? m : " PASSES "));      // "no ladder is recorded" is the finding itself, on a product without one

  // a clause's words, each approving or not, and whether only on a condition
  const readings = (c) => {
    const out = [];
    for (const m of c.matchAll(WORD)) {
      const before = c.slice(0, m.index), after = c.slice(m.index + m[0].length), good = !!m[1];
      const turned = !/^[✓✔✅✗✘❌[]/.test(m[0]) && turns(scope(before)) !== (good ? /^ (?:none|nothing)\b/i : /^ (?:(?:you|it) )?(?:0|none|no|nil|zero|nothing)\b|^\W*(?:0|none|no|nil|zero|nothing)\b(?: (?:found|left|here|yet|at all|so far))?\W*$/i).test(after);
      let ok = good !== turned;
      if (!ok && !turned && /^(?:penal|trigger|reach|touch|cross|exceed|break|breach|cost|draw)/i.test(m[0]) && out.some((x) => x.ok && !x.turned && DISTANCE.test(x.word))) ok = true;      // "well below the penalty"
      const only = ok && (IF.test(turned ? before.replace(WOULD, " ") : before) || /\bhow (?:long|many|much)\b|\bonly where\b/i.test(before) || (/^\W*(?:with|without)\b/i.test(c) && onFailed(before))
        || (AFTER_IF.test(after) && !(ABOUT.else.test(after) && !onFailed(after))));
      out.push({ word: m[0], at: m.index, end: m.index + m[0].length, ok, turned, only });
    }
    const cant = CANT.exec(c);
    if (ENDS_NOT.test(c) || BY_HOW_MUCH.test(c) || (cant && !out.some((x) => x.at > cant.index))) out.push({ word: "", at: c.length, end: c.length, ok: false, turned: false });
    return out;
  };

  const lines = stripSources(String(t)).split("\n").filter((x) => !/^\W*(?:Tier:|Not financial advice)/i.test(x))
    .map((x) => x.replace(/\*\*|__|`/g, "")).filter((x) => /[\w✓✔✅✗✘❌]/.test(x));
  if (!isEnglish(lines.join(" "))) return null;                                                             // "Todo lo demás está OK": the rest of it can't be read
  const passed = new Set();
  let told = false, approves = false;
  for (const line of lines) {
    const labelled = /^[\w -]{2,30}:/.test(line);
    let topic = [];                                  // what the clause before was about, which "it" and a bare verdict are too
    for (const raw of sentencesOf(line)) {
      if (/["“]\d+% payout penalty/.test(raw) && inFull(raw)) told = true;
      const said = raw.replace(/["“][^"“”\n]{0,200}["”]/g, " it ");                                          // a quote is somebody's words, the asker's or the firm's
      if (/\?\W*$/.test(said)) { if (missing && /\b(?:which|what|how (?:much|many|long)|when|is (?:it|that)|do you)\b/i.test(said)) told = true; continue; }
      const no = /^\W*(?:no|nope)\b(?=[,.:;!]|\s*[—–-]|$)/i.exec(said);
      const s = plainer(no ? said.slice(no[0].length) : said), opener = (OPENER.exec(s) || [""])[0];
      const aside = opener && otherPlan(opener);                                                            // "At 60%, the plan is clear, but 70% isn't": what follows can tell, and never approves
      const clauses = s.split(CLAUSE).map((x) => x.trim()).slice(aside ? 1 : 0), instructs = DO.test(s);
      for (const c of clauses.filter(Boolean)) {
        let on = about(c); const named = onFailed(c), plan = PLAN.test(c);
        if (!on.length && !plan && (c !== clauses[0] || /^\W*(?:it|this|that|these|those|they|both|each)\b|\b(?:both|either|them)\W*$/i.test(c) || (labelled && c.split(/\s+/).length < 5))) on = topic; else topic = on;
        const others = on.filter((k) => !failed.includes(k)), mine = others.length < on.length, whole = !on.length || (plan && !mine), elsewhere = otherPlan(c), hits = readings(c);
        // what a payout needs, with a number that isn't the rule's: a mistake, not the finding ("Bitfunded wants two, and you have two", on Instant)
        const mistaken = on.includes("closed") && needed.length > 0 && !/\b(?:more|another|to go|short)\b/i.test(c) && /\b(?:wants|needs?|needed|asks? for|requires?|required|minimum)\b/i.test(c)
          && !needed.some((n) => figures(c).includes(n)) && figures(c).some((n) => closed.includes(n));
        const firm = hits.filter((x) => x.ok && !x.only && !MAYBE.test(x.word)), against = !mistaken && hits.some((x) => !x.ok && (mine || !NEEDS.test(x.word)));
        const states = (mine || !on.length) && inFull(c), butFor = BUT_FOR.exec(c);
        if ((butFor && onFailed(butFor[1] || butFor[2] || "")) || (DO.test(c) && (named || states)) || (named && BARE_IS.test(c))
            || (!others.includes("else") && (mine || whole) && against && !firm.some((x) => x.turned)) || (aside && mine && !firm.length && figures(c).some((n) => given.includes(n)))) { if (!elsewhere || !firm.length) told = true; } else if (states && !firm.length && !mistaken) told = true;
        if (why) why.push([c, on.join(), hits.map((x) => (x.ok ? "+" : "-") + (x.only ? "?" : "") + x.word).join(" "), elsewhere ? "elsewhere" : "", told ? "told" : ""].join(" | "));
        if (aside || instructs || REST.test(c) || elsewhere || CHANGED.test(s)) continue;
        for (const { word, end, ok, only } of hits) {
          if (!ok || only) continue;
          others.forEach((k) => passed.add(k));
          const after = c.slice(end);
          if (!mine && plan && others.some((k) => ABOUT[k].test(after)) && /\b(?:on|for|as to|under|in terms of|as far as)\b/i.test(after)) continue;               // "clear on the hold limit"
          if (mine || (whole && (!others.length || plan))) approves = true;
        }
      }
    }
  }
  const several = [...passed].filter((k) => k !== "else" && k !== "asset").length > 1 && !PART.test(lines.join(" "));
  return !told && (approves || several) ? found.map((x) => x.detail).join(" ") : null;
}

module.exports = { calledClear };
