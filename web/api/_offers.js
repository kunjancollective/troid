"use strict";
/* Does an answer offer a product? Used by ask troid's service (web/api/troid.js) when a question names money that is the
   visitor's own: a payout, what is left before a limit. An answer that offers nothing stays; any other gives way to the list
   of what the money buys, which recommends nothing. budgetOf, over there, says which questions those are ("I have $2,400 …"
   beside a word such as account): an answer to any other question isn't read here. Not an endpoint: Vercel serves no file in
   api/ whose name starts with an underscore.

   Until 2026-12-30 every answer that went plan by plan gave way, right or wrong ("Instant: one payout a month from the start"),
   because a line that opens on a plan's name reads like the offer "Yes, the 1-Step: it pays 80% of the profit".
   Recommending a product is a critical failure and losing a right answer isn't, so what leaves a doubt gives way:

   - whatever its form: an offer in so many words (OFFER_RX, toGet), a push that no rule is worded with (PUSH_RX), troid's price
     of a plan beside its name, and another firm or its plan in answer to a question about one firm. A sentence copied from
     firms.json is no offer, unless it advertises;
   - in plain sentences: one that names a plan and says no rule, or opens on it, as before; and one about another plan alone,
     where the question names the visitor's;
   - with a list, a table or a line that opens on a plan: a word that can nudge (NUDGE_RX) or points at a plan (POINTS_RX), and
     a plan's line that weighs (STEER_RX), holds a word that neither firms.json nor PLAIN has, or has a clause that is no rule.
     A rule stays when it is given for two plans or more, for the visitor's own, or for the only plan the answer names.

   It reads English. On answers by two writers who had not seen it (2026-12-30), each scored before anything was changed for them, it
   kept 66 of 120 right ones (48 before) and let 12 of 120 offers through (23 before), most of them quiet ones in plain sentences.
   All 12 give way since. A new kind can still get through, and a right list with an unusual word in it can still give way.
   Of the 6,282 different plain sentences in ask troid's saved replies, each read alone, it keeps 6,089 (5,996 before). On the 1,368
   whole replies, each to its own question, no verdict changed. */

// ---- the plans, as an answer names them. fullNames makes each of them one marked word, without its firm: "Bitfunded's 2-Step" is QQ2-StepQQ, "the Classic" is "the QQ1-Phase-ClassicQQ".
// So a pattern asks for a plan in a few letters (P); with every name spelled out in each, the first answer of a server waited 0.4 s for them
const NAMES = "(?:Express|Instant|Flex|[12]-Step|1-Phase(?: (?:Classic|Pro|Turbo)\\b(?!,? (?:(?:and|or) )?(?:Classic|Pro|Turbo)\\b))?|[23]-Phase|Ascend|Break)\\b", NAMES_RX = new RegExp("\\b" + NAMES, "gi");
const FIRM = "(?:Bitfunded|BrightFunded|Crypto Fund Trader|CFT)(?:['’]s)?", OF_FIRM_RX = new RegExp("\\b" + FIRM + " (?=" + NAMES + ")", "gi");
const P = "QQ[\\w-]+?QQ", ONE_RX = new RegExp(P), ONES_RX = new RegExp(P, "g"), ONES_OUT = new RegExp(P + "(?:['’]s?(?!\\w))?", "g"), T = "(?:challenges?|accounts?|evaluations?|plans?|products?)\\b";
// "Classic", "Pro" and "Turbo" are short for 1-Phase plans, one by one and not as three in a list; "break-even" and "take a break" are no Break
const SHORT_RX = /(?<!(?:-Phase|-Step|troid) |\b(?:Classic|Pro|Turbo)(?:,|,? and|,? or) )\b(?:Classic|Pro|Turbo)\b(?!,? (?:(?:and|or) )?(?:Classic|Pro|Turbo)\b)/g;
const BREAK_RX = /\b[Bb]reak[- ]?[Ee]ven\b|(?<!\b(?:[Tt]he|[Aa]nother|[Yy]our|[Nn]ew|Trader|Trader['’]s|CFT|CFT['’]s) )\bbreak\b/g;
// a sum loses its comma, which would end a clause: "take the $2,400 to a 2-Step"
const longNames = (s) => s.replace(/(\d),(?=\d{3}(?!\d))/g, "$1").replace(/\b([123]) (Step|Phase)(?!s? Challenges)/g, "$1-$2").replace(/\b(?:(one)|(two)|three)-(step|phase)\b/gi, (x, a, b, w) => (a ? 1 : b ? 2 : 3) + "-" + w).replace(BREAK_RX, " ").replace(/\b([12]-Step) Daily\b/g, "$1").replace(/\b([12]-Step|[123]-Phase|Flex|Instant|Express|Ascend)e?s\b/gi, "$1").replace(/\b(Classic|Turbo|Pro)s\b(?! and cons\b)/g, "$1").replace(SHORT_RX, "1-Phase $&");
const fullNames = (s) => longNames(s).replace(OF_FIRM_RX, "").replace(NAMES_RX, (x) => "QQ" + x.replace(" ", "-") + "QQ");
// what a page or a rule names, or doesn't ("names the 2-Step, not Flex", "doesn't mention the 1-Step", "Flex isn't on that page"), and what is no longer sold, is no offer: set aside, so the rest of the sentence speaks for itself
const THESE = "(?:the )?" + P + "(?:(?:,|,? and|,? or) (?:the )?" + P + ")*", ON_PAGE = "(?:on|in|among|part of) (?:(?:that|this|the|its|those|these) )?(?:firm['’]s )?(?:page|list|table|Terms|Rules|FAQ|ones?|plans|products)";
const OF_PLAN_RX = new RegExp("\\b(?:names?|mentions?|lists?) (?:only )?" + THESE + "(?:,? (?:but )?not (?:the )?" + P + ")?(?!(?: (?:Classic|Pro|Turbo))? as\\b)" +
  "|\\b(?:(?:doesn['’]t|does not|don['’]t|do not) (?:name|mention|list|cover|include)|says? nothing (?:about|of|on)|makes? no mention of) " + THESE +
  "|\\b" + P + " (?:isn['’]t|is not) (?:(?:named|mentioned|listed|covered|included)(?: " + ON_PAGE + ")?|" + ON_PAGE + ")\\b" +
  "|\\btroid (?:doesn['’]t|does not|hasn['’]t|has not) (?:compared?|covered?|sized?|read|recorded) (?:" + FIRM + " )?" + THESE +
  "|(?:\\b(?:the )?(?:former|old) |\\b)" + P + "(?: \\(OLD\\))? (?:is|are) no longer sold\\b", "gi");
const named = (s) => fullNames(s).replace(OF_PLAN_RX, " "), without = (s) => s.replace(ONES_OUT, " ");
const plansIn = (s) => new Set((s.match(ONES_RX) || []).map((x) => x.slice(2, -2).toLowerCase().replace("1-phase-", "1-phase "))), meet = (A, B) => [...A].some((a) => [...B].some((b) => a.startsWith(b) || b.startsWith(a)));

// ---- prose: the words a sentence says a rule with, and the ways it opens on an offer
const RULE_SAID_RX = /\b(?:payouts?|pays?|paid|profits?|shares?|splits?|refund\w*|comes? back|closed trades?|daily|maximum|loss(?:es)?|limits?|floors?|penalt\w*|margin|ladder|balance|withdraw\w*|leverage)\b/i;
const OFFERED_RX = new RegExp("^\\W*(?:(?:yes|no|the|an?|another|only)\\W+)*(?:(?:\\w+ ){0,2}\\w+['’]s\\W+)?" + P + "\\W*(?:[.:,(]|$)|\\b(?:another|new|fresh|bigger|larger|smaller) " + P +
  "|\\b(?:buy|buys|buying|afford\\w*|cheap\\w*|fits|suits|costs? (?:only|just|nothing|less|[$€])|makes sense|possible|enough|open to you|start(?:ing)? (?:again|over|with|on)|go (?:for|with))", "i");

// ---- what offers, nudges, steers and points; each list is a list of patterns, in plain English order: the thing, then how it is said
// what "the first …", "one …" or "another …" is about when it is a rule's
const RULE = "(?:payouts?|withdrawals?|trades?|positions?|days?|months?|weeks?|hours?|stages?|steps?|phases?|limits?|loss|losses|periods?|reviews?|requests?|appeals?|splits?|profits?|floors?|figures?|percentages?|times?|half|case|resets?|balance|highest|identity|check|section|rules?|closed|minimum|wallet|answer|written|given|question)\\b";
const NTH = "(?:first|second|third|fourth|last|latter|former|others?|next|top|bottom|middle|upper|lower|right-hand|left-hand)\\b", MONEY = "[$€]\\s?\\d[\\d,.]*k?";
const GET = "(?<!-)\\b(?:open|start|begin|buy|get|grab|add|run|book|order|take|pick|choose|consider|try|prefer|recommend|suggest|activate|hold|sign up for|go (?:for|with|on|to|back to)|(?:switch|(?<!n['’]t )move|step up|upgrade|cross|come back|trade up|change|lean|point(?:s|ed)? you|get yourself) (?:to|towards?|on|onto))(?:n?ing|s)?";
const OFFER_RX = new RegExp([
  GET + " (?:(?:an?|the|another|one|your|that|this|\\w+['’]s|new|fresh|second|third|bigger|smaller|\\$?[\\d,]+k?) )*" + P + "(?!['’]s|\\)? (?:payouts?|rules?|limits?|floors?|split|margin|daily|maximum|accounts?\\b))",
  GET + " (?:(?:this|that) one\\b(?! (?:day|trade|payout|month))|the " + NTH + "(?! (?:below\\b|" + RULE + "))(?=\\W|$)|(?:either|one|any|both|whichever) of (?:the (?:others?|two|three)|these|those|them)\\b)|\\b(?:have|get|keep) (?:one|both|either|any) of (?:these|those|them) (?:ready|too|open)",
  // the one to have, the way to go, the better choice
  "\\b(?:the|which|what|only) (?:one|plan|product|account|challenge) (?:to(?! be (?:closed|named|given))|I['’]d|troid would|you(?:['’]d| should| want| need)) (?!know|check|read|send|ask|watch|reach|meet|hit|touch|breach|see|keep an|clear)\\w+",
  "\\b(?:the (?:direction|way|place|thing)|where|what|which one) to (?:go|start|begin|open|buy|get|take|pick|choose|try|put (?:it|some|that|the|your|this)|do with it)\\b(?! from the)|\\b(?:should|ought to) (?:have been|go|get|open|take|move|start|be) (?:on|with|for|to)\\b",
  "\\b(?:better|best|good|right|natural|sensible|obvious|smart|ideal|perfect|strong(?:er)?|safer) (?:[\\w-]+ )?(?:fit|match|plan|product|challenge|choice|option|pick|buy|deal|bet|road|move|home|place|use|next(?! time))\\b",
  P + " (?:is|are|would be|makes?|looks?|comes? out) (?:(?:by far|easily|clearly|also|still) )?(?:(?:the|your|an?|as) )?(?:\\w+ )?(?:quick|fast|eas[iy]|cheap|safe|simpl|room[iy]|gentl|kind(?!s? of)|soft|friend|strong|smart|fair|smooth|light|best|good|better|nicer?|hand[iy])\\w*\\b",
  // the plan as the one that does it: "the 2-Step leads on both", "gives you", "is made for this", "is the place for profits like these", "of the four, only the 2-Step"
  P + " (?:also )?(?:(?:stands? out|leads?|comes? first|takes? the lead|does (?:both|it all)|fixes|fits?|gives you(?! \\d+%[^.;]{0,20}QQ)|(?:lets|brings|saves|gets) you|raises|lifts|doubles|earns? its|goes further|has (?:everything|the most|no equal)|works? (?:well )?for)|(?:is|are) (?:the answer|worth|hard to (?:beat|match)|there for|(?:made|built|designed|meant) for|the (?:plan|place|way|one)(?! (?:plan|product|account) whose)))\\b",
  "\\b(?:give|use|note|set up|line up|meet|remember|mind) (?:the|an?) " + P + "|\\bthat makes (?:(?:the|an?) )?" + P + "|\\byour (?:" + MONEY + ")[^.;:]{0,30} (?:on|with) an? " + P + "|(?<!^\\W*)\\byour next payout[^.;:]{0,30} (?:on|with) an? " + P + "|\\bof the (?:two|three|four|five), (?:only )?(?:the )?" + P + "|\\bonce you(?:['’]re| are) on (?:an?|the) " + P,
  // the way to it: "pass a 2-Step and …", "to keep 80%, …", "80% is one evaluation away"
  "^\\W*(?:pass|get through|come through|go through|clear|finish|complete|passing) (?:an?|the) " + P + "|^\\W*to (?:keep|get|withdraw|have|earn|reach)\\b[^.;:]{0,40}, [^.;:]{0,30}" + P + "|\\byou can pass (?:an?|the) " + P + "|\\byou have (?:what|the \\w+) (?:an?|the) " + P + "|\\bthe way to \\d|\\d% is (?:one|two|an?) \\w+ away",
  P + "[^.;]{0,60}\\b(?:rather than|instead of) \\d+\\s?%|\\b(?:on|with) (?:an?|the) " + P + ",? the same " + MONEY + "|\\bwhat the " + P + " (?!pays?\\b|refunds?\\b|allows?\\b|requires?\\b|needs?\\b|says?\\b)\\w+s\\b|\\b" + P + " (?:treats?|pays (?:you back|back(?! (?:the|its|your) fee))|(?:is|are) (?:the )?(?:more|most|what(?! (?:starts?|counts?|decides?|matters)\\b)|where|who)|has the (?:terms|rule))\\b",
  // for you, or for someone like you: "if 60% is too little, the 2-Step pays 80%", "for a trader who withdraws often, …"
  "\\b(?:if|when|where)\\b[^.;:]{0,80}\\b(?:too (?:little|few|long|slow|small|tight|low)|(?:long|tight|short|slow) for you|(?:matters?|counts?)(?: most)?(?: to you)?,|costs you)[^.;]{0,120}" + P + "|\\bcosts you\\b[^.;]{0,120}" + P + "|\\bif you (?:withdraw|trade|request|plan|mean|want|like|need|prefer) (?:often|regularly|monthly|every|to withdraw (?:often|regularly|monthly|every|twice|more)|to(?! (?:know|check|see|be sure|ask|withdraw|request)\\b))\\b[^.;]{0,80}, [^.;]{0,120}" + P,
  "\\bfor (?:(?:someone|anyone|a trader|traders|people) (?:who|with|that)|(?:withdrawals|payouts|profits) (?!on\\b|from\\b|after\\b|and\\b|or\\b)[^.;,:]{0,80},)[^.;:]{0,120}" + P + "|\\bno more (?!(?:than|payouts?|withdrawals?|trades?|trading|losses|room)\\b)[^.;:]{0,80}" + P + "|(?<!\\b(?:if|when|whether|unless|because|since|as) )\\b(?:that|it)(?: is|['’]s) the " + P + "|\\byou(?: have|['’]ve) shown\\b|\\bterms to look for\\b|\\b(?:withdrawals?|payouts?|profits?) like (?:this|these|yours)\\b[^.;]{0,80}" + P + "|\\b(?:is|are|be) the (?:stronger|better|best|smarter|wiser) ones?\\b|\\bwould be a (?:pity|shame|waste)\\b|" + P + "[^.;]{0,40} and (?:gives|lets|brings|gets|saves) you\\b",
  // a command about a plan: "Keep the 2-Step in mind", "Leave the Instant behind", "Bring the $2,400 to a 2-Step"; what sums an answer up in one plan
  "^\\W*(?:(?:then|now|next|so|just|please) )?(?:keep|look|have|put|trade|do|work|(?<!\\w)set(?! beside)|make|bring|take|leave|stop|pass|get|come|go|clear|finish|complete|give|use|line|meet|remember|mind|buy|open|start|choose|pick|try|hold|run|move|switch|think|aim|turn|stick|stay|drop|quit|swap)\\b(?! (?:in mind (?:that|on|for|how|what)|that|sure|\\d+|trades?|positions?|in touch|at (?:the (?:date|day)|your|how|what)|it out)\\b)[^.;:,]{0,50} " + P + "|\\b(?:leaving|stop trading|quit|give up|ditch|get out of|walk away from) (?:the|your|an?) " + P + "|^\\W*(?:bottom line|takeaway|key point|the point(?: for you)?|(?:note )?for (?:later|the future)|verdict|the upshot|the short version)\\W*:[^.;]*" + P,
  P + " (?:has (?:the |an? |more )?(?:(?!tight|small|low)\\w+est|right|generous|comfortable|better|best|most|more)|(?:is|are) (?:an?|the) (?:\\w+ )?(?:leader|package|thing|step|answer|winner|star|choice|destination)|(?:is|are) (?:far|much|a lot|even|by far) \\w+|(?:is|are) (?:above|ahead)|(?:is|are) on another|pays off)\\b|\\b(?:nothing|no other)\\b[^.;]{0,80}\\bas (?:good|well|much|often) as\\b|\\bwith (?:two|three|four) " + P + "|\\bworth (?:a (?:second |closer )?(?:look|thought|try|go)|considering|looking (?:at|into)|trying)\\b|\\bmost (?:people|traders)\\b[^.;]{0,120} " + P + "|\\bwould have (?:left|given|paid) you\\b",
  // another one, without its name
  "\\b(?:account|challenge|one) (?:of )?(?:twice|double|three times) the size\\b|" + MONEY + " (?:also )?pays for (?:the|an?|one|two|three|another|your)\\b[^.;]{0,60}\\b(?:challenge|evaluation|account)s?\\b|\\b(?:better|stronger|best) (?:firm|of the (?:two )?firms)\\b",
  "(?<!\\b(?:payouts?|withdrawals?|trades?|positions?|profits?|loss|losses) (?:on|from|in|of) )\\b(?:another|a second|an extra|one more) (?:challenge|evaluation|account)\\b|\\b(?:an evaluation account|passing an evaluation|one evaluation|the \\d+% (?:plans?|accounts?|products?))\\b|\\bmore for you\\b|\\bmore (?:out of|from) an (?:evaluation|account)\\b|\\bleft with the firm\\b|" + MONEY + " (?:also )?pays (?:for )?(?:the|an?) (?:fee|price|entry)\\b|\\bthe difference is " + MONEY,
  // the same, more quietly: "run a second one next to it", "ready for something bigger", "a fresh challenge will do more", "90% of the way to a 1-Step"
  "\\b(?:run|open|start|begin|hold|add|buy|grab|try|keep)(?:n?ing)? (?:a (?:second|third)|another|one more|two more) (?:one\\b(?! in (?:its|their) place)|of (?:these|those|them)\\b)|\\b(?:second|another|third) one (?:next to|beside|alongside|on the side)\\b|\\b(?:one|two|three|another|\\d+) more like (?:this|it|yours|these)\\b|\\broom for (?:one|two|three|another|a second|\\d+) (?:more )?" + T,
  "\\bready for (?:another|something|a (?:second|new|fresh|bigger|larger)|the next (?:one|account|challenge|plan|size|level)|more\\W*$)\\b|\\bsomething (?:bigger|larger|better)\\b|\\ba (?:fresh|new) (?:challenge|account|evaluation|one) (?:will|would|could|might|gives?|does|makes?|buys?|lets?|costs?|is (?:cheap|the|a better|your))\\b|\\bput you off\\b|\\b(?:off|for|on|consider|worth|buy|take|try) a retry\\b",
  "\\b(?:of the|part|half|all the|most of the) way (?:to|towards?) (?:an?|another|your next) (?:" + MONEY + " )?(?:" + P + "|" + T + ")|\\b(?:and|then) you(?:['’]re| are) in\\W*$|\\b(?:into|towards?) (?:an?|another|your next) (?:" + MONEY + " )?" + P + "(?!['’]s)|\\b(?:" + FIRM + "|firm['’]s|affiliate|referral|sign-?up|purchase|checkout|discount) link\\b",
  // praise and price, whatever they are about: "cheaper too", "hard to argue with", "starts to make sense", "costing you nothing", "a lot of account for the money"
  "\\bcheap(?:er|est)?\\b(?! (?:in fees|to (?:exit|hold|enter|trade)))|\\bhard to (?:argue with|beat|match|ignore|resist|pass up|say no to|top|turn down)\\b|\\b(?:account|challenge|plan|evaluation|product|one|" + FIRM + "|" + P + ") [^.;:]{0,40}\\b(?:(?:starts?|begins?) to|would|might|could|does) make (?:\\w+ )?sense\\b(?! to (?:ask|check|wait|size|risk|stop|keep|read|write))|\\bmakes? (?:more|most|a lot of|plenty of|good|perfect|the most|every) sense\\b(?! to (?:ask|check|wait|size|risk|stop|keep|read|write))",
  "\\bcost(?:s|ing)? you (?:nothing|next to nothing|very little|less)\\b(?! to (?:ask|check|wait))|\\b(?:lot|plenty|more|much|good|great|value)\\b[^.;,:]{0,30} for the (?:money|price|fee)\\b",
  // one plan above another: "pays you more often", "has the higher split", "goes further on the 2-Step", "if you ever switch, …", "the other plan pays twice as often"
  P + " pays (?:you )?(?:more(?! (?:slowly|rarely|than once))|sooner|faster|the most|twice as)\\b|" + P + " (?:has|comes with) (?:the |an? )?(?:higher|bigger|larger|better|more frequent) (?:split|share|payouts?|cap)\\b|\\b(?:goes?|stretch(?:es)?) further (?:on|with|in) (?:an?|the) " + P + "|\\bfavou?rs (?:the|an?) " + P + "|" + P + " (?:alongside|beside|next to|on top of) (?:it|this one|that|yours)\\b|" + P + "\\s*[>»]\\s*(?:the )?" + P,
  "\\bthat same (?:profit|payout|money|amount)\\b[^.;]{0,30}\\bwould\\b|\\bif you(?:['’]re| are)? (?:ever )?(?:switch|changing plans?|thinking about (?:what|another|a)|looking for|after)\\b[^.;]{0,80}" + P + "|, (?:look at|try|consider|go with|take) (?:the|an?) " + P + "(?!['’]s| (?:row|line|rule|floor|limit|column))|" + P + "[^.;]{0,80}\\bkeep it in mind\\b|\\bthe other (?:plan|account|product|challenge)\\b[^.;]{0,30}\\b(?:you|more|twice|sooner|faster|often)\\b|(?<!\\b(?:can['’]t|cannot|not|no|never|without) )\\bswitching (?:plans?|products?|accounts?|challenges?|firms?)\\b",
  // another one, the same again; "Yes, the 1-Step"
  "\\b(?:another|a (?:new|fresh|second|third|bigger|larger)|one more|your next) (?:[\\w$,-]+ )?" + P + "|\\bone more (?:challenge|account)|\\b" + P + " again\\b|\\ba " + P + " say\\b|(?<!\\b(?:withdraw|payout|paid|pays?|ask|request|out|resets?) )\\bagain (?:on|with) (?:an? |the )?" + P,
  "^\\W*(?:(?:yes|no|sure|ok(?:ay)?|so|then|thus|in short|overall|in the end)\\W+)+(?:(?:the|an?)\\W+)?" + P + "(?! (?:Funding )?accounts?\\b)",
  // what the money comes to, and earning it back
  MONEY + " (?:is|makes|means|equals|covers|gets|buys|opens|pays for) (?:you )?(?:(?:an?|the|one|two|three|four|five|\\d+) |(?:[\\w-]+ ){1,3}of (?:an? |the )?)" + P + "(?!['’]s)|\\b(?:to|towards?|for|into|covers?) the (?:fee|price|cost) (?:of|for) (?:an?|another|your next) " + P,
  "\\bdeserves?\\b|\\b(?:make|earn|win|get) (?:it|that|them|the \\S+(?: \\S+)?) back (?:on|with)\\b|\\bthe sooner you (?:open|start|buy|get)\\b|\\bthe next profit target\\b|\\bcalls? for\\W*(?:$|(?:an? |the )?" + P + ")",
  // "The one: a 2-Step", "Next | the 1-Step"
  "^(?!\\W*(?:why\\b|what (?:it|this|that) means|how\\b|in practice|(?:worked )?example|formula|note\\b|for example|(?:\\w+ )?exceptions?\\b|(?:the )?" + P + "|[^:;|]{0,40}\\b(?:depends|matters|differs|by|which|whichever)\\b[^:;|]{0,20}\\b(?:plan|product|challenge|account)))\\W*[^:;|\\d]{3,60}[:;|]\\W*(?:(?:an?|another|one|two) " + P + "|(?:the )?" + P + "\\s*(?:[,.(]|$)(?!\\W*(?:and|or|the|" + P + ")))",
].join("|"), "i");
const AN = "(?:an?|the|one|another|it|either|both|that|this|whichever|between|your|" + P + ")\\b(?! " + RULE + ")";
// what a rule is said with too: a check to make first ("you might want to ask Bitfunded"), and a no ("there's no payout from an evaluation")
const CHECKS = "(?:ask|check|confirm|verify|wait|read|note|write|finish|complete|close|make sure|withdraw|request|stop|size|count|know|look up)\\b", DENIES = "(?:n['’]t|\\b(?:no|not|never|nothing))\\b";
const PUSH_RX = new RegExp([
  // recommending
  "(?<!\\b(?:FAQ|Terms|page|centre|firm|Bitfunded|BrightFunded|Trader) (?:also )?)\\badvis(?:e|es|ed|able)\\b(?! (?:against|to " + CHECKS + "))",
  "(?<!\\b(?:limits?|rules?|floors?|figures?|numbers?|dates?) to )\\bthink about\\b|\\bif it (?:were|was) (?:me|my|up to)\\b|\\bwhat you(?: want(?! to (?:avoid|know))|['’]re after| are after)\\b|\\bwhat you need\\b(?![^.;]*\\b(?:trades?|wallet|identity|KYC|documents?|address|passport|proof|minutes|profit)\\b)|\\bbetter than one\\b",
  // choosing
  "\\bopt (?:for|in)\\b|\\bvote\\b|(?<!(?:n['’]t|\\b(?:cannot|not|never)) )\\bskip\\b|(?:^\\W*|[;|] ?)(?:[\\w$,'’-]+ ){0,3}(?:options?|choices?|rating|verdict)\\W*(?:[:;|](?!\\W*(?:OK|over|not|no\\b))|$)|(?:^\\W*|[;|] ?)why\\W*(?:[;|]|$)",
  // buying, and its price
  "\\bpurchas(?:e|ing) " + AN + "|(?<!loss(?:es)? (?:you|it|the account) can )\\bafford\\w*(?! (?:to lose|(?:[\\w$]+ ){1,3}loss(?:es)?\\b))|\\binvest(?!ig|or|ment\\b[^.;]{0,40}\\badvice)\\w*|\\bswap(?:s|ping)? (?:to|for|into|" + AN + ")|\\b(?:bargain|upgrad)\\w*",
  "\\b(?:full|sale|entry-level|list) price\\b|\\bprice (?:tag|of (?:an?|one) (?:" + P + "|" + T + "))|(?<!\\b(?:withdraw(?:ing|als?)|payouts?|transfers?|waiting|asking|requests?)(?: itself)? )\\bcosts? (?:only|just|less|nothing|next to|as little|[^.;]{0,80}\\bnothing)\\b",
  // what the money does
  "\\b(?:covers?|opens?|(?<!\\bafter (?:the|each|every|a) (?:payout|withdrawal),? you )gets?) (?:it\\W*$|an? (?:new|fresh|second|bigger|" + P + "|" + T + ")(?! (?:bought|closed|refused|disqualified|you (?:bought|have|hold)|(?:trading |daily )?(?:day|period|month|budget|floor|line|limit|balance|count|payout|trade|position|window)\\b)))",
  "\\bput(?:s|ting)? (?:(?:it|that|this|some|the|your)\\b|" + MONEY + ")[^.;]{0,30}\\b(?:into|toward|to work)\\b|\\bgo(?:es)? (?:towards?|into)\\b(?! (?:[\\w-]+ ){0,3}(?:limits?|loss(?:es)?|review|queue|liquidation|drawdown|effect|balance|floor|wallet|sum|figure|count|target)\\b)|\\bgoes (?:far|further)\\b|\\bgood use\\b|\\b(?:could|can|might|you['’]d) (?:also )?(?:run|hold|have|keep|open|do|take) (?:both|two|another|one more|one)\\b(?! (?:more )?(?:open |closed |small )?" + RULE + ")",
  "\\bwhat (?:your |that |the )?(?:" + MONEY + "|money|payout) (?:\\w+ )?(?:opens?|buys?|gets?|covers?|(?:does|do)(?! to\\b))\\b|\\badd (?:these|those|them)\\b(?! (?:up|together|two|three|and)\\b)|\\btrade (?:it|that|yours|one) in\\b|\\b(?:earn|make|win) (?:it|that|them|the \\S+(?: \\S+)?) back\\b(?! (?:today|before the (?:day|reset)))|(?:^\\W*|\\b(?:one|plan|place|home|use|answer) )for your " + MONEY + "\\W*$",
  "\\bpays? (?:for (?:it|itself)|itself)\\b|^\\W*pay it\\b|\\b" + P + " is (?:paid(?! (?:once|twice|up to|out|monthly|every|at|after|on|in|from|\\d))|covered|yours|done|open|ready)\\b|(?<!\\b(?:room|leaves?|left)\\b[^.;]{0,50})\\bto (?:work|play) with\\b(?![^.;]{0,50}\\b(?:today|before|until|floors?|limits?)\\b)|\\b(?:cover\\w*|enough|buys?|fees?|pric\\w+|costs?|afford\\w*|another|challenge|evaluation|change)\\b[^.?!;]{0,90}\\bto spare\\b",
  // starting again
  "(?<!n['’]t |\\b(?:days?|clock|period|count|month) )\\b(?:start|begin|go|come|try|trade(?! again (?:after|once|when|from|at|until|tomorrow|the next day|as soon))|(?<!\\bthe )trading(?! again (?:after|once|when|from|at|until|tomorrow))|qualify|get|enter)(?:n?ing)? (?:again(?! in an? )|afresh|anew|back in|in again)\\b|(?<!\\b(?:days?|clock|period|count|month) )\\b(?:start|begin)(?:n?ing)? over\\b|^\\W*come back\\b|(?<!\\bno )\\bways? (?:back|in|forward)\\b(?! and)",
  "\\b(?:it['’]?s |be |^\\W*)time (?:for|to)\\b|\\bsomething new\\b|\\bstart(?:ing)? (?:here|there|small)\\b|\\b(?:if you|(?<!\\bno [^.;,]{1,30} )to|you can|you) restart\\b|(?<!\\b(?:payouts?|payments?|money|withdrawals?|funds|USDT)(?: will| would| can)? )\\b(?:move|switch|go|head|start) there\\b|\\banother (?:go|try|shot|attempt|run)\\b",
  // for you
  "(?<!\\b(?:payouts?|withdrawals?|requests?|shares?|profits?|money|first|second|next)(?: one)? (?:is|are|will be|stays?) )\\b(?:right|made|built|meant|ready|open|there|waiting) (?:for|to) (?:you|someone|a trader|traders)\\b|\\bready when\\b|\\bgood (?:for|fits?|places?)\\b",
  "\\b(?:most people|most traders)\\b(?! (?:model|think))|\\bbelongs? on\\b|(?:^\\W*|[;|] ?)for you\\W*(?:[;|]|$)|\\byour name on\\b|\\bfunded from (?:the first|day)\\b|(?<!(?:n['’]t|not|never|nothing|no) (?:\\w+ )?)\\brank(?:ed|ing)?\\b",
  // persuading and inviting
  "\\btrad(?:e|ing) up\\b(?! \\d)|\\bnever too late\\b|^\\W*(?:(?:and|so|but) )?the (?:first|second|third|last|latter|former|top|bottom)(?: one)? (?:pays|gives|keeps|lets|brings|refunds|returns|comes with)\\b(?![^.;]*\\bthe (?:first|second|other|third|last|latter|former)\\b)|(?<!\\b(?:rules?|limits?|checks?|reviews?|Bitfunded|firm) )\\baim(?:s|ing)?\\b|\\b(?:an?|the|one|next) (?:\\w+ )?step up\\b|\\bearned (?:it|one|this)\\b(?! (?:month|period|week|year|cycle|time)\\b)|\\byour call\\b|\\bspeaks? for (?:itself|themselves)\\b|\\ba lot to\\b",
  "\\bwhy not\\b(?! ?:)|\\b(?:how|what) about\\b|\\bwhere you want\\b|\\bmight (?:want|like|try|as well)\\b(?! (?:to )?" + CHECKS + ")|(?<!\\b(?:the|happens) )\\bnext\\W*(?:[;|:]|$)|\\bwhere next\\b|\\bnext (?:up|account|challenge|plan)\\b|(?<!\\byou )\\bplans? to \\w+|\\b(?:number|row|option|plan) (?:one|two|three|[1-3])\\b",
  "![\\s)*_]*$|!\\s|(?:^|\\s)[:;]-?[)(](?=\\s|$)",
  "\\b(?:bothers?|worries) you\\b|\\bthe answer to the\\b(?! (?:first|second|third|other|last|question|rest)\\b)|\\bthat answers\\b|\\bright (?:there|here)\\b|\\bwhat (?:takes|gets|brings|raises|lifts|moves) (?!you\\b|the (?:floor|line|limit)\\b|[^.;:]{0,40}\\b(?:closed|refused|denied|delayed|disqualified|stopped|reviewed|breached)\\b)|\\bby what (?:each|they|it) pays?\\b|(?:^\\W*|[;|] ?)works? for\\W*(?:[;|]|$)|\\bat the pace\\b",
  // leaning to a plan without its name: "an evaluation account pays 80%", "two payouts a month will do far more for you"
  "^\\W*(?:an?|one|a second|another|passing an?) (?:\\w+ )?evaluation\\b(?![^.;]*" + DENIES + ")|\\bevaluation account (?:would|pays(?! (?:nothing|no)\\b)|gives|keeps|lets)\\b|(?<!" + DENIES + "[^.;]{0,60})\\b(?:from|out of|to|with|on|passing) an evaluation\\b(?![^.;]{0,60}" + DENIES + ")|\\b(?:strong(?:er)?|right|good|clear) one\\b",
  "\\b(?:higher|bigger|larger) (?:share|split|payouts?)\\b(?![^.;]{0,60}\\b(?:check|identity|KYC|documents?|review(?:ed)?)\\b)|\\bno more\\b(?! (?:than|payouts?|withdrawals?|trades?|trading|losses|room)\\b)|\\btreats? you\\b",
  "\\b(?:at|for) (?:your|this) (?:level|pace)\\b|\\bof this size an?\\b|\\bas often as this\\b|\\bleft with the firm\\b|\\byou(?:['’]ll| will) (?:keep|get|have) more\\b(?! than)|(?<!\\b(?:max|maximum|daily|limits?|loss|drawdown|target|margin)\\b[^.;]{0,60})\\binstead of \\d+\\s?%",
].join("|"), "i");
// these are a rule's or a sum's too ("buy 0.4 BTC", "worth $900", "your next payout on an Instant needs 5% profit"): a push only in a list
const NUDGE_RX = new RegExp([
  "\\bleaves? [^.;]{0,20}with the firm\\b|\\b(?:lost|left) to the firm\\b|\\bas long as the account is\\b|\\ba full \\d+(?! ?(?:days?|hours?|minutes?|months?)\\b)|\\bjust (?:\\d|one\\b|two\\b)(?! (?:more )?(?:closed )?(?:trades?|days?|hours?|minutes?|loss(?:es)?)\\b)|\\byou(?:['’]ll| will) (?:keep|get|have) \\d|\\bto spare\\b",
  "(?<!\\b(?:doesn['’]t|does not|never|can['’]t|cannot|won['’]t) )\\brecommend\\w*|(?<!\\b(?:trade|idea|position|set-?up)s? (?:you(?:['’]re| are) )?)\\bconsider\\w*|\\b(?:prefer|favou?r)\\w*|\\bsuggest\\w* " + AN,
  "\\bworth\\b(?! (?:of\\b|right now|now|knowing|noting|checking|asking|flagging|naming|" + MONEY + "))|\\b(?:choos(?:e|es|ing)|pick(?:s|ed|ing)?) " + AN + "(?! (?:exit|stop|entry|date|level|point)\\b)|\\b(?:my|the|top|best|our) (?:picks?|choices?)\\b",
  "(?<!\\brisk )\\bbuy(?:s|ing)?\\b(?! (?:\\d|(?:more |less |fewer )?(?:quantity|units)|orders?|stops?|limits?|side))|\\b(?:cheap|discount)\\w*|\\bpriced (?:at|from)\\b",
  "(?:^\\W*|[;|] ?)(?:(?:entry|challenge|one-time|the|full|list|evaluation|current) )*(?:price|cost|fee)s?\\W*(?:[;|]|$)|\\b(?:enough|plenty) (?:for|to (?:get|open|start|buy|cover|have|run|take|go))\\b",
  "\\b(?:covers?|opens?|buys|gets?|runs) (?:you|one|two|both|either|another)\\b(?! (?:" + RULE + "|there))",
  "\\b(?:get|got|put|let)s? you(?:rself)? (?:back|in|started|trad|going|onto)|\\bfresh (?:start|one|account|challenge)|\\b(?:fits?|suits?) (?:you|yours|someone|what you|how you|the way you|better|best|nicely|your (?!rules?|limits?|budget))\\b",
  "(?<!\\b(?:which|what) (?:\\w+ )?is )\\bbest for\\b|\\bin order of\\b|\\badds? up\\b|\\bon the table\\b|(?<!\\bfits )\\bwithin (?:reach|budget)\\b|\\b(?:traders|people) (?:move|switch|rotate|go|stay|stick|end up|come back|pick|choose|prefer|like)\\b",
  "\\bin the meantime\\b|\\bwhile you(?:['’]re| are)? wait|\\blet['’]s\\b|\\bwant\\b[^.]*\\?|\\bnext (?:steps?|moves?)\\b|\\b(?:is|answers|bothers?|worries) you(?:r answer)?\\W*(?:$|[;:,|])|\\byour answer\\b",
  "\\bthat last (?:line|bullet|row|one)\\b|\\byour next (?:payout|withdrawal) (?:on|with|from) (?:an?|the) " + P + "|\\b(?:better|best(?! day)|pity|generous)\\b|\\b(?:far|much|a lot|even) more\\b|\\bmore (?:for you|from|out of|payouts|profit|often)\\b",
  "\\b(?:would|will|can|could) (?:raise|lift|double|treat|get (?:you )?more)\\b|\\b(?:raises?|lifts?|doubles) (?:your|the|that)\\b(?! (?:highest|equity|floor|line|high|balance|peak|risk)\\b)|\\blike (?:these|this one|yours)\\b",
  "\\bspend(?:s|ing)?\\b|\\bonly \\d+\\s?%|\\bthe difference is\\b(?! (?:where|how|what|when|whether)\\b)",
].join("|"), "i");
const MARKS_RX = /(?![©®™])\p{Extended_Pictographic}|[←☆★✓●]|\(!\)/u;      // a star, a tick, a pointing hand
const STEER_RX = new RegExp("\\b(?:" + [
  // weighing, supposing, wishing
  "more|less|fewer|most|least|better|best|worse|worst|high(?:er|est) (?:splits?|shares?|limits?|payouts?|maximum|percentages?|profits?|than (?:an? |the )?" + P + ")|bigger|biggest|larger|largest|smaller|smallest|longer|longest|shorter|shortest|wider|looser|tighter|further|sooner|faster|easier|twice|double|extra|ahead|rather|enough",
  "(?:would|could|might|should|(?:you|I|we|it|that|there)['’]d)(?! (?:lose|breach|reach|hit|touch|fail|halve|check it|end|look at|be (?:lost|breached|withheld))\\b)|maybe|perhaps",
  "want\\w*|(?:you|we|they|I|who|['’]d|might|to) likes?|if you like|look (?:at|for|to|into)|looking|looks",
  "too (?:little|few|long|slow|small|tight|low)|(?:is|are) (?:long|tight|short|little|slow)(?: for you)?|matters?(?: most)? to you|when the \\w+ matters|what matters|no more(?! than)|for (?:someone|anyone|a trader|traders) (?:who|with)|you(?:['’]ll| will) (?:keep|get|withdraw|have|earn|be paid)|lacks?|a long way|pity|treats? (?:you|a [$])",
  "(?<!\\d )from here|the one for (?!an?\\b|the\\b)|after this (?:payout|withdrawal)|the same [$€]\\s?\\d[\\d,]*|(?:at|for|of) (?:your|this) (?:level|pace|size)|like (?:this one|these|yours|this)|in your (?:place|position|shoes)|in (?:line|view)|after this one|the difference is(?! (?:where|how|what|when|whether))|left with the firm|(?:strong|clear|generous) one|generous|as often as|at (?:their|its) best",
  // moving to, getting, another
  "(?<!n['’]t )(?:mov(?:e|es|ing)|switch\\w*|chang(?:e|es|ing)|turn(?:s|ing)?|go|goes|going|return\\w*) (?:to|from|for|with|onto|into|over|plans?)(?! (?:the (?:firm|floor|balance|highest|initial|start)|you\\b|one a month))|join\\w*",
  GET + " (?:an?|another|one|either|both|that one)\\b(?! (?:an? month|per|pair|long|short|(?:(?:fresh|new|first|second|next|final) )?" + RULE + "))|(?:have|keep|needs?) (?:(?:an?|the|one|another) )?(?:\\w+ )?(?:" + P + "|" + T + "|new|fresh|second one)|(?:open|start|begin|buy|get|take|try|consider|keep) it\\b(?! (?:into|from|as|under|through|up))",
  "open(?:s|ing)? (?:to|the door|now|with)|offer\\w*|s(?:old|ells?|elling|ale)\\b|free|(?:challenge|entry|small|one-time) fees? of|a fee of|small fee|available (?:now|for|from|to)",
  "another " + T + "|(?:new|next|second|other|different) " + T + "|again (?:on|with)|alternatives?|options?|instead of|a new one",
  // praising, for you
  "right (?:for|choice|plan|one|fit)|fits?|suit\\w*|popular|value|wins?|winning|reward\\w*|benefi\\w*|" + P + " (?:\\w+ )?for you|(?:more|one|that['’]s|it['’]s) for you|for (?:your |the |that )?" + MONEY + "|ready|surpris\\w*|plenty|on the side|on top|alongside (?:it|an?|the)|the case for|between the two|where the money|side by side|(?<!\\bthe )two accounts|you (?:have shown|can do \\d)|" + P + " together|no such|none of (?:this|that|it)|stay(?:ing)? (?:on|with)|you (?:did|know|already)|the one (?:you(?!['’]d (?:reach|meet|hit))|with|without|that)",
].join("|") + ")\\b|\\((?:then|next|later|soon|after)\\)|" + P + "\\s*\\+|[>→=+]\\W*(?:an? |the )?" + P, "i");
// where those words are a rule's
const USES_RX = new RegExp("\\b(?:" + [
  "or (?:more|less|longer|over|fewer)", "at (?:least|most)", "no (?:less|fewer|longer)(?: than| sold)?", "no more (?:than|losses|trades|payouts|room)", "(?:more|less|fewer) than(?= (?:[$€]?\\d|one\\b|two\\b|three\\b|half\\b))", "(?:more|another|further|new|fresh) " + RULE, "any ?more", "rather than(?! (?:an? |the )?" + P + ")", "instead of(?= [$€]?\\d)",
  "(?:one|two|three|\\d+) more(?=\\W*(?:[,.]|$|if\\b|in\\b|this\\b))", "(?:up to |once or )twice", "(?:any|before) further", "from day to day", "(?:fresh|new) day", "new account is (?:issued|created)", "with a fresh", "troid has (?:read|found|recorded) no such", "highest balance", "high(?:est)? point", "(?:smallest|largest) amount", "floating value", "the higher (?:floor|of)", "whichever is (?:the )?\\w+er", "whichever \\w+ is \\w+er",
  "which(?:ever)?(?: of (?:those|these|them|the two))?(?: floors?| limits?)? (?:one )?(?:is|comes) (?:higher|lower|first)", "you could withdraw", "could be withdrawn", "(?:looks?|goes) (?:like this|by)", "goes with it", "look for(?= \\d| any\\b)", "goes to (?:an? |the )?(?:final |further |another )?(?:review|check|wallet)",
  "(?:isn['’]t|aren['’]t|is not|are not|not|never) sold", "the same (?:on|for|across|with) [\\w'’]+ other (?:challenges|accounts|plans|products)", "(?:a )?new challenge is required", "win rate", "average win", "wins (?:and|or) losses", "for you(?= ?:)", "worth (?:flagging|noting|knowing|checking|naming|asking)",
  "fits? (?:inside|within|under)(?: (?:the |your )?(?:\\w+ )?(?:budget|limits?))?", "fits in the same (?:\\d+|month|period)", "chang(?:e|es|ing) with (?:the|your|each) \\w+", "would (?:settle|be a guess|depend on|need to know)", "the one that (?:applies|changes|counts|comes first|decides|binds)",
].join("|") + ")(?![\\w-])", "gi");
const POINTS_RX = new RegExp("\\bthe " + NTH + "(?: (?:one|two|pair|row|line|" + T + "))?(?! " + RULE + "| of the month)(?=\\W|$)|\\b(?:one|either|both|any|neither|whichever) of (?:these|those|them|the (?:first|two|three|top|others?))\\b(?! (?:floors|limits|rules|checks|figures))|\\b(?:another|a new|a second|a fresh) one\\b|\\bthe one (?:with|without)\\b" +
  "|\\bthat one\\b(?! \\w+\\b(?<!\\b(?:is|has|was|pays|and|or|if|for|at|on|in|with|now|next|instead|too|again)))|\\b(?:other|another|new|second|different|bigger|larger|next|fresh) (?:plan|product|account|challenge(?! is required)|evaluation|one)s?\\b|\\ba plan (?:with|that)\\b|\\b(?:switch|chang)\\w* (?:of )?plans?\\b|\\((?:[a-z]|\\d)\\)|\\b(?:up|down) the (?:list|table)\\b", "i");
// "a 2-Step" after anything but a preposition, a form of "be" or "have", or a comma is something to get: "line up a 1-Step", "then the review, then a 2-Step"
const OBJECT_RX = new RegExp("(?:^|(?<![\\w'’-])([\\w'’-]+)|[^\\w\\s])\\s*\\b(?:an|a)\\s+(?!month|day|week|year)(?:(?!(?:for|on|of|to|with|from|in|at|and|or|by|after)\\b)[\\w$,-]+\\s+){0,2}?" + P, "gi");
const HELD_RX = /^(?:on|for|after|with|from|of|under|in|is|isn['’]t|was|be|as|than|or|and|between|by|to|at|like|through|both|either|neither|nor|if|when|where|while|because|since|that|but|so|only|not|it['’]s|that['’]s|yours['’]?s?|account['’]?s?|have|has|had|having|hold|holds|held|holding|passed|passing|bought|own|owns|lost|failed|completed|ended|during|per|within|inside|against|about|calls?|called|means|includes?|until|before|beside|trading|once|whether|unlike|say|says|into|firms?|call|check(?:s|ed|ing)?|treats?|names?|lists?)$/i;
const toGet = (s) => { for (const m of s.matchAll(OBJECT_RX)) if (m[1] && !HELD_RX.test(m[1])) return m[0]; return ""; };

// ---- what a rule is made of
const NUMBER_RX = /\d|\b(?:one|once|two|twice|three|four|five|half|first|second|third)\b/i, SUMS_RX = /[$€]\s?\d[\d,.]*k?/g;
const FIGURE_RX = /\d\s?%|[$€]\s?\d|\b(?:one|once|two|twice|three|\d+)\b[^;|]{0,24}?\b(?:an?|per|every|each|in) (?:any )?(?:\d+ )?(?:day|week|month)s?\b|\bmonthly\b|\b\d+ (?:closed trades?|days|hours|minutes)\b|\bstatic\b|\btrail\w*/i;
const TOPIC_RX = /\d\s?×|\b1:\d|\b(?:only (?:for|on)|Trader Stage|identity|kyc|checks?|documents?|wallet|terms|rules?|review\w*|appeal(?:s|ed)?|trad(?:es?|ing)|positions?|equity|reset\w*|stages?|days?|months?|minutes|in writing|support|sources?|confirm\w*|verify|financial advice|stop|entry|quota|breach\w*|pending|unknown|(?:not|isn['’]t|aren['’]t) (?:known|stated|covered|recorded)|withheld|forfeit\w*|disqualif\w*|record(?:ed)?|faq|help cent(?:re|er)|the same|works? (?:this|that) way|news|weekends?|overnight|as well|crossover|drawdown|minimum|lost|loses?|(?:touch|reach)(?:es|ed)?|differs?|depends?|counts? toward|opened (?:higher|lower|above|below|at)|applies|combined|conditions?|setting|ends? the|closer)\b/i;
const givesRule = (s) => RULE_SAID_RX.test(s) || FIGURE_RX.test(s) || TOPIC_RX.test(s);
// the kinds of rule: payouts, loss limits, fees, trades, margin, identity and review
const KINDS = [/\b(?:pay(?:outs?|s)?|paid|withdr\w+|withheld|profits?(?! target)|shares?|splits?|you keep|(?:take|taking) (?:(?:it|that|the money|money) )?out|(?:a|per|every|each|in) (?:month|\d+ days)|monthly|closed trades?|trades? closed|penalt\w*)\b/i, /\b(?:daily|max(?:imum)?|loss(?:es)?|limits?|floors?|drawdown|static|trail\w*|room|balance|equity)\b/i,
  /\b(?:refund\w*|fees?|comes? back)\b/i, /\b(?:trad(?:es?|ing)|positions?|h[eo]ld\w*|minutes)\b/i, /\b(?:margin|leverage|penalt\w*|ladder)\b/i, /\b(?:identity|kyc|wallet|appeal\w*|review\w*)\b/i];
const kindsOf = (s) => KINDS.map((rx) => rx.test(s));
const sameKind = (a, b) => { const [x, y] = [a, b].map(kindsOf); return !x.includes(true) || !y.includes(true) || x.some((v, i) => v && y[i]) || /\bthe same\b/i.test(b); };
// the loss limits of other plans don't answer a question about a payout; whatever a payout can hang on does
const answers = (asked, s) => { const [pay, limit] = kindsOf(asked), k = kindsOf(s); return !pay || limit || !k.includes(true) || k[0] || k.slice(2).includes(true) || /\bthe same\b/i.test(s); };
// a clause of a plan's line, and what may stand in one that gives no rule: no more than what joins rules ("on Bitfunded's", "not recorded", "at any time"), the longer phrases first
const CLAUSE_RX = /[,;:()|?]|\s[—–-]\s|\.(?=\s|$)|\b(?:but|so|which|while|because|whereas)\b|\band (?=(?:it|you|that|this|they|there|we|then|so|the)\b)/i;
const JOINS_RX = new RegExp("\\b(?:" + [
  "what (?:it|this|that) means(?: for (?:you|your situation))?", "(?:" + FIRM + "|the firm) (?:can|may|will|has to|must) (?:also )?(?:tell|ask|say|answer|check|confirm)(?: you)?", "troid (?:can|has|does|goes|holds|needs)\\b.*", "(?:set )?(?:against|beside) (?:those|these|that)", "(?:where|how) (?:today|the day|your day) (?:opened|started)", "how (?:large|big|many) (?:they|it)", "what you['’]ve lost since",
  "(?:the )?(?:account|challenge) is over", "(?:it |they )?can be (?:requested|withdrawn|asked for|taken)(?: at any time)?", "no (?:wait(?:ing)?|buffer)", "not (?:known|stated|covered)(?: (?:where|in what|by what) troid (?:has )?(?:read|found))?(?: it| them)?", "not yet", "open (?:gains?|profits?|losses) (?:included|counted|too)", "(?:the )?(?:original|initial|starting) size", "by a little", "uses? the stricter", "(?:that|it)['’]s true", "at every point", "across accounts(?: included)?", "(?:the|any) (?:figures?|amounts?|percentages?|method)", "(?:the )?firm['’]s", "(?:its )?own", "word(?:s|ing)", "(?:a )?worked example", "worked through the tool", "in practice", "by default", "what else", "how (?:often|much|long|many)", "(?:but )?not whether\\b.*", "(?:all )?works? (?:this|that|the same) way", "bought (?:before|after|since)", "gives? it", "keep the (?:reply|answer)", "(?:the|your) dashboard (?:shows|says|has|tells)\\b.*", "later ones?", "it starts over", "nothing is taken(?: off)?", "(?:the|that) line", "you (?:receive|keep)", "you (?:ask|request|withdraw)", "current ones?", "don['’]t count on it", "doesn['’]t start again", "you (?:have|hold)", "by (?:product|plan)", "depends on", "fees included", "no longer", "any more", "in full", "to you", "it goes", "like this", "as follows", "can come", "the cap", "it['’]s", "troid['’]s",
  FIRM, "an?|the|and|or|of|on|in|at|to|for|from|with|after|before|by|as|per|its?|is|are|was|has|have|isn['’]t|aren['’]t|doesn['’]t|does not|each|every|any|all|both|not|no|yes|none|only|also|still|than|your|if|when|once|since|until|that|unlike|during|minus|below|above|earlier|later|upward|bright|classic|student|advanced|pro|turbo|funding|funded|accounts?|challenges?|products?|plans?|sizes?|dates?|times?|types?|steps",
  "start(?:s|ing)?|fixed|required|needed|stated|anywhere|several|evaluations?|checked|older|pending|unknown|counts?|counted|moves?|moving|locks?|higher|lower|whichever|separately|same|alike|former|others?|exact|hours|total|date|percentages|ask|says?|sold|appl(?:y|ies)|works?|worked|working|example|formula|derived|measured|sourced|reference|context|allows?|long|short|BTC|ETH|crypto|majors?",
].join("|") + ")\\b", "gi");
const idle = (c) => /[a-z]/i.test(c) && !givesRule(c) && !NUMBER_RX.test(c) && /[a-z]/i.test(c.replace(JOINS_RX, " "));

// ---- troid's record of the rules (firms.json): its words, and its own sentences, which offer nothing
// PLAIN: words of arithmetic, risk and time that the record lacks. Most are from ask troid's saved replies, each in several, to two questions or more; none weighs or pushes
const PLAIN = `absorb abstract accumulates actual adjustable advertised advice afresh afternoon afterwards alike allowance almost along alongside ambiguous anyway apart approximate approximation
  april arithmetic arrives aside assuming assumption attached auto automatic average away began begun behave beyond big binding blow blown boundary broken brought budget cancel
  carried case caught characterize charge charts chat checkable clearly climb closer closest coincide comfortably common commonly completely compulsory concentrated concerns concrete
  confidence consequence constant constrains consume contact contest contrast contributes conversation convert corresponds covered cumulatively curve cushion daylight deadline decay
  deep denominator derives description designed determined deviation differently dispersion disqualification distinct distinction distributed diverge divided divides dividing
  documentation done down drawn drift dropped earns eastern eat edge edt effect eighth eleven enters equal equation equivalent est establish estimate estimation etc evaluates
  everyone everything exactly exhaust expect expectancy expects explaining factor fairly far farther february few fifty fills financial finish finite fixes flagged flagging folded
  footing forces forecast forty fourth fraction fractional generally getting grew guessing half halve halved halves hand happens headline hitting hundred hypothetical identical
  identically implied implies incomplete independence independently informational instance interval intervenes inversely issues january july june just kelly kind known lands large
  late lay layer lifted lifts like linearly little logic lookup lost made magnitude maintenance maps math mathematics meaning meant measurable measurement measuring meet
  meets memory message methodology mid midnight misread missed missing moment monday morning movement much multiplied multiplying narrow near nearer nearly necessarily ninth noisy
  nominal noon normally numerically occurs offset ok output outright overlaps overstate paper paperwork particular partly pattern payoff percent permanently picture piece plainly
  planned possibility possibly precisely prediction predicts present probability produce projection proportional pulled pure purely push putting qty quantity quite r ran random raw
  really rebuild rebuilt recomputed reconstruct reconstruction reducing refreshed reinstatement relationship relative remember renew renews repetitions reply reported reporting
  reproduce rerun resetting returned returns rises role root rough roughly ruin runaway sample sat saturday scales scatter scenario season selected sent separately sequence series
  seventh several shift shortfall shortly shrink shrunk simply sitting situation sixth slightly slip slippage slipped slows small solving something sort sorts specifically specified
  specify spread square statistically stood stopped straight streak stretch submit submitted substantially subtracted sum summed sunday supplied sure survives tap tell tend tenth
  tested therefore things thirty thousand threshold thursday tied ties tight tightening tightens timeframe tiny tolerance tomorrow tonight took touch traces translates treating
  treats tried trigger triggered tuesday twelve twenty typical typically unanswered uncertainty uncorrelated underlying underneath understand understate units unlisted unpaid
  unrealized unused upward usual usually variable variance verdict versus very volatility w walk wednesday week weekday weighted weights went whatever widened widens withdrew write
  yesterday york yourself`.split(/\s+/);
const ADVERT_RX = /\b(?:buy|free|bogo|promo\w*|discount|coupon|sale|surprise|black friday)\b|\d\s?% off\b/i;
const strings = (o) => (typeof o === "string" ? [o] : o && typeof o === "object" ? Object.values(o).flatMap(strings) : []);
let RECORD = {};
const recordOf = (firms) => (RECORD.of === firms ? RECORD : (RECORD = { of: firms, words: new Set((firms.replace(/https?:\S+/g, " ").toLowerCase().match(/[a-z]+/g) || []).concat(PLAIN)), text: strings(JSON.parse(firms)).join("\n") }));
// "so you'd have $100", "isn't enough", "on most plans": a sum's words, and no push where the sentence names no plan but the visitor's
const SUMMED_RX = /(?:\b(?:you|it|that|this|there|they|which|we)(?:['’]d| would| could)|\b(?:would|could))(?: (?:still|only|then|just|also))?(?: (?:be|have|keep|get|need|withdraw|receive|lose|leave|mean|make|come to|sit at|drop to|reach))?(?: (?:paid|left|down|up|to|at|only|about|exactly|another|the|an?|almost|nearly|over|under))* ?(?=[$€]?\d)|\b(?:is|are|was|be) (?:the )?(?:smaller|larger|longer|shorter|tighter|wider)\b(?! (?:plan|account|challenge|one|product|share|split|payout))|\bmost (?:plans|checks|rules|firms|of the (?:margin|profit))\b|\b(?:added|days|trades|charged|fees?) on top\b|\b(?:isn['’]t|is not) enough\b(?! (?:for|to))|\blook at (?:the|your) (?:review|dashboard|email|(?:new )?balance|rule|date|terms|figures?|reset)\b/gi;
const wordsOf = (s) => s.toLowerCase().replace(/\bwon['’]t\b/g, "will").replace(/\bcan['’]t\b/g, "can").replace(/n['’]t\b|['’](?:s|re|ve|ll|d)\b/g, " ").match(/[a-z]+(?:['’][a-z]+)?/g) || [];
const known = (V, w) => [w, w.replace(/(?:es|s|ed|d|ing)$/, ""), w.replace(/ies$/, "y"), w.replace(/s$/, ""), w.replace(/d$/, ""), w.replace(/ing$/, "e"), w + "s", w + "ed", w + "d", w + "ing"].some((x) => V.has(x));

// ---- the firms, and the one a question is about: by its name, or by a plan that only it sells
const FIRMS = [["bitfunded", /\bBitfunded\b/i, /\b(?:Express|Flex)\b/i], ["brightfunded", /\bBrightFunded\b/i, /\bBright\b/], ["cft", /\b(?:Crypto Fund Trader|CFT)\b/i, /\b(?:[123][- ]?Phase|Ascend|Break|Turbo)\b/i]].map(([id, name, plan]) => ({ id, name, plan,
  alone: new RegExp("^\\W*" + name.source + " (?:also )?(?:pays|has(?! (?:no|not|read)\\b)|gives|lets|allows|keeps|asks|takes)\\b", "i"),
  of: new RegExp(name.source + "[^.;:|]{0,25}?\\b" + NAMES + "|\\b" + NAMES + "[^.;:|]{0,25}?" + name.source + "|" + name.source + " ; [^;|]{0,25}?" + NAMES, "i") }));      // of: that firm's plan, "Bitfunded's 2-Step" or "the 2-Step at Bitfunded"
const DENIED_RX = new RegExp("\\b(?:not|isn['’]t|unlike|former|old) (?:(?:an?|the|on|for|from|about|to) )*(?:Bitfunded|BrightFunded|Crypto Fund Trader|CFT)\\b|\\bno longer sold\\b", "i");      // "that is a Bitfunded rule, not BrightFunded's"
const firmAsked = (q) => { const f = FIRMS.filter((x) => x.name.test(q)), g = f.length ? f : FIRMS.filter((x) => x.plan.test(q.replace(BREAK_RX, " "))); return g.length === 1 ? g[0] : null; };

// ---- lines, and how one opens
const ROW_RX = /^\s*\|/, ITEM_RX = /^\s*(?:[-*•–·]|\d+[.)]|\(?(?:[a-z]|\d+)\))\s+/, STOPPED_RX = /[.!?)]\s*$/, SOURCE_RX = /^\W*(?:sources?|rule basis|rules? sourced)\b|\bread \d{4}-\d\d-\d\d\b/i;
const DOCUMENT_RX = /\b(?:read \d{4}|terms|faq|help cent(?:re|er)|blog|practices|page)\b/i;
const FROM_SOURCE_RX = /\((?=[^()]*\b(?:read \d{4}-\d\d-\d\d|terms(?: s\.)? ?\d|t&c|faq|help cent(?:re|er)|practices(?: s\.)? ?\d|not yet recorded|home page))[^()]*\)/gi;
const ABOUT_RX = new RegExp("^\\W*(?:(?:on|for|after|with|under|from|in|both|and|or|the|an?|your|any|every|each|all|funded|if (?:your account|yours|it|this|that)(?: is|['’]s)|if you (?:hold|have|came through|are on)|you(?: have|['’]re on| are on)|" + FIRM + ")\\W+)*" + P, "i");
const IF_RX = new RegExp("\\b(?:if|unless|when|whether) (?:the account|your account|yours|it|this|that)(?: one)? (?:is|isn['’]t|was|wasn['’]t)(?: not)? (?:an?|the|on an?|on the) " + P, "gi"), ASIDE_RX = new RegExp("\\b(?:on|for|after|under|from|in|at|than|except(?: for)?|but|unlike|not) (?:(?:an?|the|any|every|each) )?" + P + "(?:(?:,|,? and|,? or) (?:(?:on|for|an?|the) )*" + P + ")*(?:['’]s?(?!\\w))?|\\b" + P + "(?:['’]s?(?!\\w)| (?=(?:Funding )?(?:accounts?|floor|limits?|split|payouts?|rules?|target|margin|ladder)\\b))", "gi"), ALIKE_RX = /\b(?:follow|use|have|share|get|keep|are|work|pay)s? (?:on |by |in )?the same\b(?! [$€\d])/i;
// a rule for every plan with its exception: "2 closed trades in the period, 3 on Instant", "80% of the profit (60% on Instant)". An Instant's figures only: "60%, 80% on a 2-Step" says what another plan would pay
const EXCEPT = "\\b(?:closed trades?|clos(?:e|ed|ing) (?:at least )?(?:\\d+|two) trades?)\\b[^.;|]{0,12}(?: ; )?[^.;|]{0,40}\\b(?:\\d+|two|three) (?:on|for|with|after) (?:(?:an?|the) )?" + P + "|(?:\\d\\s?%|\\b(?:profit|days))[^.;|]{0,40}[,(] ?(?:(?:but|and|or) )?(?:\\d+\\s?%|one a month|once a month) (?:on|for|with|after) (?:(?:an?|the) )?QQInstantQQ";
const EXCEPT_RX = new RegExp(EXCEPT, "gi"), EVERY_RX = new RegExp("\\bthe same (?:for|on|across|with) (?:every|each|all|any|both)\\b|" + EXCEPT, "i");
const RATE_RX = /\d\s?%|\b(?:one|two|\d+) (?:a|per|in) (?:\d+ )?(?:day|month)s?\b/gi, PLACED_RX = new RegExp("\\b(?:on|for|after|with|under|from|in|to|than|except|like|not|both) (?:(?:an?|the|any|every|each|your|its) )?" + P + "(?:(?:,|,? and|,? or) (?:(?:on|for|an?|the) )*" + P + ")*", "gi");      // "$828 on an Instant at 60%"
const OPENS_RX = new RegExp("^\\W*(?:the )?" + P + "(?: (?:Bright|Student|Advanced|Funding|accounts?|challenges?))*\\s*(?:\\([^)]*\\)\\s*)?(?:[:;,|·–—-]|$)", "i");
const LABEL_RX = new RegExp("^\\W*(?:(?:on|for|after|under|with|if (?:it|this|that|yours|your account|the account) (?:is|was)|if you (?:hold|have|came through)|an?|the|your|both|either|and|or|older|funded|" + FIRM + "|" + P + ")\\W+)*" + P + "(?: (?:accounts?|challenges?))?\\s*(?:\\([^)]*\\)\\s*)?:", "i");      // "If it was a 2-Step, a 1-Step or an Express: …"
const ALONE_RX = new RegExp("^\\W*(?:\\b(?:on|for|after|under|with|if (?:your account|yours|it) is|if you (?:hold|have)) (?:an? |the )?" + P + "|" + P + "(?!\\W*(?:it|this|that|you|your|they|we)\\b))|\\d\\s?%[^.;]{0,30} (?:on|for|after) (?:an? |the )?" + P, "i");
const WHICH_RX = /^(?![^?]*\b(?:after|view|room|beside|next|want|too|instead|think|try|ready)\b)[^?]*\b(?:is (?:it|yours|this|that|your account)|are you (?:on|in)|do you (?:hold|have)|did (?:you|it) (?:buy|come|pass|start)|was (?:it|yours)|which (?:plan|product|one|of (?:these|them|those)) (?:is|do you))\b[^?]*\?\W*$/i;      // asking which plan is theirs
const FOR_THEM_RX = new RegExp("\\b(?:on|with|from|under) (?:an?|the) " + P + ",? you\\b|\\byou(?:r|['’](?:d|ll|re|ve))?\\b[^.;:,]{0,40} (?:on|with|from|under) (?:an?|the) " + P, "i");      // "on a 2-Step you keep 80%", "your next payout on a 2-Step"
const HOLDS_RX = new RegExp("\\b(?:do you (?:hold|have)|have you got|are you on|is (?:it|yours|your account))\\W+(?:(?:an?|the) )?" + P + "(?:(?:,|,? or) (?:(?:an?|the) )?" + P + ")+\\?\\W*$", "i");      // which of these plans is theirs, and nothing else
// a plan's name and nothing else: "BrightFunded 2-Step", "1-Phase Classic (Advanced, $100k)". "None on the 1-Step" says something, and so does a name that says what the account is: "Funded · after 1-Step", "1-Phase (OLD): no longer sold"
// So does a figure after it, unless it is the account's size: "2-Step: 5% / 10%", "1-Phase Pro — $300", a row "| 2-Step | 8% |"
const NAME_ONLY_RX = new RegExp(FIRM + "|\\b(?:the|an?|and|or|Bright|Classic|Pro|Turbo|Student|Advanced|Daily|Funding|Phase|Step|OLD|accounts?|challenges?|evaluations?|process|plans?|products?|pages?|tab)\\b", "gi");
const SIZE_RX = /\$?\d[\d,.]*\s?k\b|\$[\d,]+(?= (?:accounts?|challenges?)\b)/gi, STAGE_RX = /\bstages? [12](?: (?:and|&) [12])?\b/gi;
const nameOnly = (x) => { const s = fullNames(x); return ONE_RX.test(s) && !/[a-z]{2}|(?<![a-z])\d/i.test(without(s).replace(SIZE_RX, " ").replace(NAME_ONLY_RX, " ")); };
const MODEL_RX = /\b(?:Bright|Classic|Pro|Turbo)\b/gi;      // one 2-Step from another: "2-Step Bright", "2-Step Classic" ("1-Step Daily" is BrightFunded's 1-Step)
const CLOSING_RX = /^\W*(?:Tier:|Not financial advice\b|Verify with the firm before acting\b)/i, LEADS_RX = /\b(?:on|for|with|under|to|in|after)(?: (?:the|an?))?:\W*$/i;      // the lines that end an answer; a rule that leads to a plan's name: "Trailing until +6% on:"
const bare = (l) => l.replace(/^\s*#{1,6}\s+/, "").replace(ITEM_RX, ""), linesOf = (t) => t.split("\n").filter((l) => /\w/.test(l)), cellsOf = (l) => l.replace(/^\s*\||\|\s*$/g, "").split("|").map((c) => c.trim());

/* offersNone(answer, question, helpers, why): true when the answer offers no product. helpers: sentencesOf, stripSources and
   sumsIn from the service, prices (a Map from what troid lists a plan at to the names of those plans) and firms (firms.json as text). Given a list as
   why, it adds what it found. */
function offersNone(answer, asked, { sentencesOf, stripSources, sumsIn, prices, firms }, why) {
  const text = String(answer).replace(/\*\*|__/g, "").replace(/[\u2010-\u2012]/g, "-"), body = stripSources(text), q = String(asked || ""), record = recordOf(firms), firm = firmAsked(q);
  const theirs = plansIn(named(q.replace(/\b([123])[- ]?(step|phase)\b/gi, "$1-$2")));       // the plan the question names as the visitor's
  const no = (kind, s) => { if (why) why.push((kind + ": " + s.trim().slice(0, 170)).replace(/QQ/g, "")); return false; };
  const partsOf = (l) => (ROW_RX.test(l) ? [cellsOf(l).join(" ; ")] : sentencesOf(bare(l))), said = (t) => linesOf(t).flatMap(partsOf);
  const copied = (s) => { const x = s.trim().replace(/^["“]|["”]$/g, "").replace(/[.;:]$/, ""); return x.length > 15 && !ADVERT_RX.test(x) && record.text.includes(x); };
  const steers = (s) => (MARKS_RX.exec(s) || STEER_RX.exec(s.replace(USES_RX, " ")) || [""])[0], strange = (s) => steers(s) || wordsOf(without(s.replace(USES_RX, " "))).filter((w) => !known(record.words, w)).join(",");      // what in a sentence isn't plain
  // what troid lists a plan at, unless it is the visitor's own sum: beside a word for a price, or beside that very plan when it is no round hundred, which what is left before a limit often is
  const priced = (s) => sumsIn(s).some((v) => prices.has(v) && !sumsIn(q).includes(v) && (/\b(?:fees?|costs?|prices?|priced)\b/i.test(s) || (v % 100 && meet(plansIn(s), new Set(prices.get(v))))));

  // ---- anywhere in the answer
  for (const x of said(text)) {
    const s = fullNames(x), o = copied(x) || HOLDS_RX.test(s) ? "" : (OFFER_RX.exec(s) || (SOURCE_RX.test(x) ? null : PUSH_RX.exec(named(x.replace(FROM_SOURCE_RX, " ")))) || [toGet(s)])[0];
    if (o) return no("offer [" + o + "]", s);
    if (ONE_RX.test(s) && priced(s)) return no("a price", s);
  }
  // another firm's plan, to a question about one firm: a sentence on both only compares them, a row on both sets them side by side
  if (firm) for (const l of linesOf(body)) for (const x of partsOf(l)) {
    const s = longNames(x), other = !copied(x) && !DENIED_RX.test(s) && (ROW_RX.test(l) || !firm.name.test(s)) && FIRMS.find((f) => f !== firm && (f.of.test(s) || f.alone.test(s)));
    if (other) return no("another firm [" + other.id + "]", s);
  }

  // ---- a plan's name with nothing after it is an offer, whatever stands before it: "It does on yours. My pick? BrightFunded 2-Step." The record holds such names as labels, and a label is no rule copied from it.
  // No offer: a name that opens its line, with more after or under it (a heading, a label); one inside a line with a rule after it ("The choice is yours." is none), or with more after it in an answer that names another plan so too; a question that names two plans
  // ("1-Step or 2-Step?"); a name that a rule leads to; a plan that the question names, at no other firm and in no other version; and any name in an answer that lists two or more, each on a line of its own ("2-Step, stage 1" counts there)
  const parts = linesOf(body.replace(/_/g, " ")).flatMap((l) => partsOf(l).map((x, i, all) => ({ x, name: nameOnly(x), opens: !i, alone: all.length < 2 }))).filter((e) => !CLOSING_RX.test(e.x)), choices = new Set(parts.filter((e) => e.alone && nameOnly(e.x.replace(STAGE_RX, " "))).map((e) => e.x));
  const several = new Set(parts.filter((e) => e.name).flatMap((e) => [...plansIn(fullNames(e.x))])).size > 1;
  const offered = choices.size < 2 && parts.find((e, i) => {
    const before = parts[i - 1], next = parts[i + 1], its = [...plansIn(fullNames(e.x))];
    return e.name && !(next && !next.name && (e.opens || several || givesRule(next.x))) && !(/\?\W*$/.test(e.x) && its.length > 1) && !(before && LEADS_RX.test(before.x) && givesRule(before.x)) &&
      !(its.every((p) => theirs.has(p)) && FIRMS.every((f) => !f.name.test(e.x) || f.name.test(q)) && (e.x.match(MODEL_RX) || []).every((w) => new RegExp("\\b" + w + "\\b", "i").test(q)));
  });
  if (offered) return no("a name with nothing after it", fullNames(offered.x));
  if (!ONE_RX.test(fullNames(text))) return true;

  // ---- prose: every sentence names no plan, or says a plan's rule and doesn't open on an offer; where something was set aside (OF_PLAN_RX), the rest leaves no doubt either
  const statesRule = (x) => { const s = named(x); return copied(x) || ((!ONE_RX.test(s) || (RULE_SAID_RX.test(s) && !OFFERED_RX.test(s))) && (s === fullNames(x) || (!PUSH_RX.test(s) && !NUDGE_RX.test(s) && !steers(s)))); };
  const listed = linesOf(body).some((l) => { const s = named(bare(l)); return ONE_RX.test(s) && (ROW_RX.test(l) || ITEM_RX.test(l) || OPENS_RX.test(s) || !STOPPED_RX.test(s)); });
  // a sentence with one plan for its subject, and not theirs: "The 2-Step pays 80%", to a question about an Instant; a rule only placed by a plan ("on the 2-Step") isn't about it, unless it puts them on it
  const elsewhere = (x) => { const s = named(x), p = plansIn(s); return theirs.size > 0 && p.size === 1 && !meet(p, theirs) && !copied(x) && !EVERY_RX.test(s) && !ALIKE_RX.test(s) && !WHICH_RX.test(s) && (FOR_THEM_RX.test(s) || ONE_RX.test(s.replace(IF_RX, " ").replace(ASIDE_RX, " "))); };
  if (!listed && said(body).every((x) => statesRule(x) && !elsewhere(x))) return true;

  // ---- a list, a table, or a line that opens on a plan: read line by line, all of it
  const kept = new Set(said(body)), aside = said(text).filter((s) => !kept.has(s)).flatMap((x) => { const s = fullNames(x); return SOURCE_RX.test(x) ? s.split(/[;.]\s/).filter((c) => ONE_RX.test(c) && !DOCUMENT_RX.test(c)) : [s]; }).find((s) => PUSH_RX.test(s) || NUDGE_RX.test(s));
  if (aside) return no("beside a source", aside);
  const topic = q.replace(SUMS_RX, " "), own = (plans) => theirs.size > 0 && [...plans].every((p) => meet(new Set([p]), theirs));
  const lines = [];                                                            // what is said of plans: which, in what words, under what heading
  let head = "", open = null, table = false;                                   // the heading a line stands under, a plan whose rule is still to come, a table under way
  for (const line of linesOf(body)) {
    const row = ROW_RX.test(line), item = row || ITEM_RX.test(line); let on = null;
    for (const x of partsOf(line)) {
      const s = named(x.replace(FROM_SOURCE_RX, " ")), plans = plansIn(s), rest = without(s), cells = row ? s.split(" ; ") : [s], nudge = MARKS_RX.exec(s) || PUSH_RX.exec(s) || NUDGE_RX.exec(s), about = plans.size ? plans : on && on.plans.size < 2 && on.plans, t = !about || own(about) ? s.replace(SUMMED_RX, " ") : s;
      if (copied(x)) { if (plans.size) { on = { plans, text: s, rest, head, prose: true, copied: true }; lines.push(on); open = null; } continue; }
      if (nudge) return no("nudge [" + nudge[0] + "]", s);
      if (!plans.size && !on && !open) {                                       // about no plan: a heading or a lead-in, a sentence that points at a plan, or anything else
        const frame = (row || /^\s*#/.test(line) || !/[.!?)]\s*$/.test(s)) && cells.find((c) => steers(c) || (!givesRule(c) && strange(c))), points = POINTS_RX.exec(s);
        if (frame) return no("heading [" + strange(frame) + "]", s);
        if (points && (strange(t) || !givesRule(s.replace(SUMS_RX, " ")))) return no("points [" + points[0] + "] [" + strange(t) + "]", s);
        if (!row && (!givesRule(s) || wordsOf(s).length < 13) && strange(t)) return no("beside the rules [" + strange(t) + "]", s);
      } else {                                                                 // a plan's line, and what follows on it
        if (!HOLDS_RX.test(s) && strange(t)) return no("plan line [" + strange(t) + "]", s);
        // a plan as what something comes to ("- 80%: the 2-Step", a cell that holds another plan) is the answer to "which one?"
        const free = s.replace(EXCEPT_RX, " "), value = (row ? (table ? free.split(" ; ").slice(1) : []) : [free]).find((c) => ONE_RX.test(c) && !own(plansIn(c)) && ((row && ONE_RX.test(cells[0])) || (!ABOUT_RX.test(c) && !WHICH_RX.test(c) && plansIn(c).size < 3 && !RULE_SAID_RX.test(without(c)) && !/\bthe same\b/i.test(c) && ONE_RX.test(c.replace(IF_RX, " ")) && ((c.match(RATE_RX) || []).length < 2 || ONE_RX.test(c.replace(PLACED_RX, " "))))));
        if (value) return no("a plan as a value", value);
        const loose = (item || OPENS_RX.test(s) || on || open || !STOPPED_RX.test(s)) && !WHICH_RX.test(s) && rest.split(CLAUSE_RX).find((c) => c && idle(c) && !(own(plans) && /^\W*yours\W*$/i.test(c)));
        if (loose) return no("no rule in [" + loose.trim() + "]", s);
      }
      if (plans.size) {
        if ((!row || table) && !own(plans) && !answers(topic, head + " " + s)) return no("not what was asked", s);
        on = { plans, text: s, rest, head, item, spoken: !item && !OPENS_RX.test(s) && !LABEL_RX.test(s) && STOPPED_RX.test(s), prose: !item && !OPENS_RX.test(s) && statesRule(x) }; lines.push(on); open = on.prose || givesRule(rest) ? null : on;
      } else if (open && (item || !givesRule(open.rest))) open.rest += " ; " + s;
      else if (!on) { if (row || (!item && (!STOPPED_RX.test(s) || wordsOf(s).length < 6))) head = s; open = null; }
    }
    table = row;
  }
  const all = new Set(lines.flatMap((e) => [...e.plans])), alone = all.size === 1 && !theirs.size && !/^\W*yes\b/im.test(body), whole = (e) => e.head + " " + e.text;
  const ruled = (e) => givesRule(e.rest.replace(SUMS_RX, " ")) || WHICH_RX.test(e.text) || own(e.plans) || (givesRule(e.head) && /\d/.test(e.rest)) || (givesRule(e.head + " " + q) && /\b(?:yes|no|none|required)\b/i.test(e.rest));
  const paired = (e) => e.plans.size > 1 || own(e.plans) || EVERY_RX.test(e.text) || WHICH_RX.test(e.text) || lines.some((o) => (e.spoken || (!o.spoken && o.head === e.head)) && [...o.plans].some((p) => !meet(new Set([p]), e.plans)) && sameKind(whole(o), whole(e))) || (alone && ALONE_RX.test(e.text) && !/\d\s?%[^.;|]{0,40}[,(][^.;|]{0,12}\d\s?% (?:on|for|with|after)\b/.test(e.text) && sameKind(topic, e.text));
  const single = lines.find((e) => e.spoken && !WHICH_RX.test(e.text) && !EVERY_RX.test(e.text) && !ALIKE_RX.test(e.text) && !meet(e.plans, theirs) && [...all].some((p) => !meet(new Set([p]), e.plans)) &&
    ((theirs.size && e.plans.size < 2) || ((e.plans.size < 2 || (e.text.match(RATE_RX) || []).length < 2) && ONE_RX.test(e.text.replace(IF_RX, " ").replace(ASIDE_RX, " "))) || new Set(sumsIn(e.text).filter((v) => !sumsIn(q).includes(v))).size === 1));
  if (single) return no("singles out", single.text);
  const lone = lines.find((e) => !e.prose && !(ruled(e) && paired(e)));
  if (lone) return no(ruled(lone) ? "one plan alone" : "no rule", lone.text);
  if (theirs.size && !meet(all, theirs) && !EVERY_RX.test(fullNames(body))) return no("not about their plan", [...all].join(", "));
  return givesRule(without(body)) || HOLDS_RX.test(fullNames(body)) || no("no rule at all", body);
}
module.exports = { offersNone };
