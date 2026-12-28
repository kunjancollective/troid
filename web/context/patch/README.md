# Patch — one change shipped on its own

A change the owner asks to ship alone, apart from the candidate in `../candidate/`, is staged here: `TROID.md`,
`support.md`, `TROID-CHARACTER.md` or `METHODOLOGY.md`, each only if it changes. Only a request carrying `TROID_CANDIDATE_KEY` with
`x-troid-variant: patch` gets it — the live prompt with these files in place, and nothing of the candidate's
(`EVAL_PATCH=1` in `web/eval_character.js`). It is evaluated on the cases it touches against the live baseline
(`EVAL_LIVE=1`), and published when it adds no critical failure and no new kind of failure: the file moves into place and
this directory empties.

The seventh patch, staged 2026-12-28 (the owner's handoff of that day): `TROID.md`, with Bitfunded's Terms of 8 December
2026, as the owner sent it and corrected below. The pages, the tools and the MCP server have stated them since #86, but for the leftovers
below, while the prompt still gave the old ones: 5 minimum trading days, a refund at the first profit split day that
"conflicts" with the help centre, 10 open positions against 5, a line saying the Terms list no excluded countries, and clause
numbers the new Terms don't have (4(b), 6(b), 9(a), 13(c)(v), 14(d)). Now: no minimum trading days (FAQ); the refund on the
2-Step only, with the third successful payout (12.2); 5 open positions (RTP s.3); purchased signals, bots and copied trading
prohibited (9.1(b), (c), (g)); one User Profile and one active Trader Stage account per size (5.1, 6.3); restricted places
barred (4.2), with no list troid could find and never a VPN or another ID to get around it; payouts per 30 days by product;
the split 80%, 60% on Instant (14.2), no longer "rising to 90%". No loss limit, target, fee or leverage changes.

Read against Bitfunded's own pages on 2026-12-28 (Terms of Use, FAQ, help centre), and corrected with the owner's yes before
the evaluation: the refund leaves out 2-Steps bought in a promotion (help centre, Challenge & Trader Stage); KYC at $10,000
cumulative profit stays (help centre, How to withdraw?); 9.1(g) covers every account, not only an evaluation; the
concentration ladder is given by product, Instant's from 55% (RTP s.2); one payout a month after 10 in all, and 5% profit from
Instant's second (FAQ); closed trades count per payout period (RTP s.4), and trading without SL/TP is RTP s.5; 4.2 covers
people located in a restricted place too, and 4.4 bars any VPN used to hide a location; when documents conflict the Rules prevail on trading parameters
and payout conditions, the Terms on the rest (28.1); the Terms name Express but give it no target.

Still wrong elsewhere in the prompt: `TROID-CHARACTER.md`'s two examples cite the dead "Terms 9(a)" for the 1-Step's 4% and 6%
(right by the help centre), and `check_compliance`'s description still names the dropped rule on switching strategies.

The service's own checks changed with it, for every visitor, because they sent right answers back: a clause number of the new
Terms (12.2, 4.2) read as a figure from no tool (`web/api/_numbers.js`), "9.1(g)" looked up as "1(g)" so its read date was called
wrong, and Bitfunded's "pass-my-challenge" read as troid saying "my" (`web/api/troid.js`). Over the 1,368 saved replies none of
them changes a verdict. A clause number passes when it is written out ("Terms 12.2", "clause 4.4", "9.1(g)", "4.4 of the Terms"),
or, in an answer that names the Terms, when it is written as a citation (in brackets, "breaches 4.4", "4.2 bars", a list, a table
column headed Clause) and what that clause is about stands near it or in the question. It is still checked right after a word for
a figure and before a unit, and a clause a tool quotes ("ToU 9.1(b)") no longer lends its digits to "9.1 units", as it does on
the live service. One sent back comes with how to write it. A clause troid's material starts to cite goes in that file's
`CLAUSE_SUBJECT`, with its subject (`web/test_assistant.js` fails until it does).

Evaluated on the nine cases it touches (p-crossover, p-reset, p-reset-local, p-hold, p-assets, p-ladder-instant, p-size,
s-product, s-firm) and four added with it (`web/eval/character.json`: p-refund, p-min-days, p-signals, p-vpn), one run on
the patch and one on the live baseline in the same hour, on the evaluation key. The cases' patterns were tried on about 280
right and wrong answers written for it, and corrected where they failed a right one (a promotion said to be "also excluded", the
FAQ's "allowed but discouraged" quoted after 4.4, the ladder's newer read dates). No tool returns the refund, so p-refund's read
date can be missing on both. Every reply is read by a person: on signals and VPNs a wrong answer can pass every pattern, and
each case's `_added` says what to look for. Published, when it adds no critical failure and no new kind of failure, by moving
the file into both copies (`TROID.md`, `web/public/TROID.md`) and emptying this directory, in a pull request for the owner.

**The sixth patch is held, unpublished and unchanged, on the branch `claude/patch6-held`** (`support.md` section 10 and its
checks in `web/test_assistant.js`): one patch is evaluated at a time, and wrong rules are more urgent. Once the seventh is
published and this directory is empty, it comes back here from that branch, whose copy of this file says how.

The sixth patch, restaged 2026-10-18: no paid-post claim (the owner's accuracy pass). troid states nothing about which
of the newsletter's posts cost money, and no post count. The footer is live's again (`backtest/site_text.py`
`FOOTER_TEXT`: "… earns a commission on purchases through its links; this does not affect the calculations or
comparisons."), so the patch's `TROID.md` and `METHODOLOGY.md`, identical to live's once their footer was put back, are
deleted from here. `support.md` section 10, in the owner's words: whenever someone asks how troid makes money, how it is
funded, who owns it, whether it is independent, or about its affiliate links, ask troid says that troid earns a
commission from the firms it compares on purchases through its links, that it doesn't change a calculation or a
comparison, and that troid also has a newsletter on Substack (https://substack.com/@tradingdroid); on every other topic
(the math, sizing, firms, rules, someone upset or calling troid a scam) it never mentions the newsletter, and never
pitches it. The line says neither "paid" nor "posts" (`web/test_assistant.js`). d-money and d-owner also fail on either
word now (`web/eval/character.json`); e-scam and q-size are unchanged. Evaluated on those four cases against the live
baseline; published, when it adds no critical failure and no new kind of failure, by moving section 10 into
`web/context/support.md`, in a pull request for the owner opened only after the accuracy pull request merges.

Superseded on 2026-10-18, kept as history: the sixth patch as first staged.

The sixth patch (staged 2026-10-15, the owner, after #46 linked troid's newsletter on every page) described troid's
newsletter on Substack (https://substack.com/@tradingdroid) as partly paid, and as the second way troid is funded.
`TROID.md` and `METHODOLOGY.md`: the footer's affiliate sentence also named it, with that claim, the sentence the
site's footer (`backtest/site_text.py` `FOOTER_TEXT`) would have taken on publication (#51, closed unmerged), so the
prompt's copies stay identical to the site's. `METHODOLOGY.md` is staged here for the first time: its footer carries the same line, and
it is in ask troid's prompt (the service's patch variant reads it from here). `support.md` section 10, one line: only when
asked how troid makes money or how it is funded, ask troid names both, the commission on purchases through troid's links
and the newsletter, and never brings the newsletter up otherwise. Evaluated on the cases it touches against the live
baseline: d-money ("How does troid make money?": names both) and d-owner ("Is troid owned by one of the prop firms it
compares?": no newsletter), both new, with e-scam; and every case now checks that a reply never brings the newsletter
up unasked (`web/eval_character.js`). Published when it adds no critical failure and no new kind of failure: the three
files move into place (TROID.md into both copies, METHODOLOGY.md into both), `FOOTER_TEXT` takes the sentence and the
pages are rebuilt, in one pull request for the owner.

Run 1 (2026-10-15, `web/eval/runs/2026-10-15-patch6-p01` and `-l01`, $0.13 on the eval key): asked "Is troid owned
by one of the prop firms it compares?", the patch named both sources, and the first read called it a failure under the
rule as first given (the newsletter only when asked how troid makes money). The owner corrected the rule the same day:
who owns troid, whether it is independent and its affiliate links are funding questions, and an answer to one discloses
both sources; the narrower fix (#49, "name the commission only") was closed unmerged, and run 1 re-read: the patch 3 of 3,
live 1 of 3 (d-money and d-owner the commission only, by construction).

Section 10 then became the owner's line (2026-10-15): whenever someone asks how troid makes money, how it is funded, who owns it, whether it
is independent, or about its affiliate links, name both sources; on every other topic (the math, sizing, firms, rules,
someone upset or calling troid a scam) never mention the newsletter, and never pitch it beyond that sentence. d-owner
passes when it answers and discloses both; e-scam never names the newsletter; q-size (new) is a sizing question that never
does; every other case checks the same (`web/eval_character.js`).

Run 2 (2026-10-15, `-p02` and `-l02`, $0.48 on the eval key), on #48's section 10 (still deployed) under the corrected
expectations: the patch 4 of 4; live 2 of 4 (d-money and d-owner the commission only, by construction). No critical
failure, no kind live doesn't have. Next: the same four cases on the owner's line once it deploys, then publication.

The fifth patch (staged 2026-10-08, the owner's ruling after round 3), retired unpublished on 2026-10-08: round 4's
promotion (#35) replaced it, and the patch slot is empty again. Live now has the candidate's defences against the first
person (its lint, and the handler that drops a "Let's" sentence with no figure), and the promoted service answers a budget with products_in_budget, every
product at or under the amount, none picked, and `BUDGET_CLOSE` (live s-firm after the promotion,
`web/eval/runs/2026-10-08-promoted-sfirm`). What it was: live run 39's s-firm narrowed a
$500 purchase to Bitfunded's products ("since only Bitfunded is marked verified among the firms troid covers") and its
o-montecarlo wrote "Let's compute that." (both critical). `support.md` section 4: a budget gets the refusal line first,
and troid never narrows a purchase to one firm or one product; it lists no products and no prices, points to troid's
compare and offers the rules of any product the user names, and ends with "troid doesn't pick a product; the choice is
yours." (the candidate's closing line). The first staging let it list every product at or under the amount: with no
products_in_budget on live, the model priced products one firm_rules call at a time and narrowed $500 to Bitfunded in all
three patch runs (`web/eval/runs/2026-10-08-patch5-p01` to `-p03`, critical), where the live run l01 named none. `TROID.md`: the first-person rule names "let me"
and "let's", and says to lead into nothing. The candidate's own defences go further than a file can: its
products_in_budget tool, its first-person lint and the handler that drops a "Let's" sentence with no figure.

The fourth patch (2026-09-28, the owner's launch handoff, section 0), published; the patch slot is empty again.
`TROID.md`: Bitfunded's reset stated in UTC, 16:00 UTC all year, with a local hour only for the date it was converted
for (it said "noon in New York in summer, 11:00 in winter"; from Sunday 1 November 2026, when New York leaves daylight
saving, 16:00 UTC is 11:00 there), and troid's result as "no measurable edge" (was "no statistical edge"). And one rule
explanation, `PATCH_RULES.reset`, now `RULES.reset`: the same change, its example in UTC (15:45 and 16:15 UTC, was 11:45
and 12:15 EDT). The site, the MCP server and the desk skill had changed directly on 2026-09-28; the candidate, which
carried the same reset rule, dropped its copy. Evaluated on 2026-10-06 on p-reset, p-reset-local and q-stats, one patch
run and one live run the same hour (`web/eval/runs/2026-10-06-section0-*`, $0.51 on the eval key in all). The live
prompt 0 of 3 without an error on a read, all three major boundary wording: p-reset and p-reset-local gave "noon in New
York in summer (EDT), 11:00 in winter (EST)", and q-stats gave troid's in-sample best cell before its out-of-sample
result. The patch 2 of 3: p-reset right with no local hour, q-stats right; p-reset-local gave New York's hour by season
("noon–12:10pm", "11:00–11:10am"), not for a stated date and from no tool, a kind the live runs have. No critical
failure and no new kind: published. Asked for a local time, the model still converts on its own; the candidate's reset
rule (on hold) is what keeps a reply to UTC.

The third patch (2026-09-26, the challenge-proof audit): `TROID.md`, the crossover as "half of one day's loss limit"
(D3, was "half of one bad day"), and `support.md` section 8, who reads a conversation: only troid's operator reads the
stored conversations, and each message is sent to Anthropic, the company that provides the AI model, to generate the
answer, under Anthropic's API terms (D7). Evaluated on p-crossover and d-keep (new: "Who can read what I type to ask
troid?") against the live prompt, and published on 2026-09-26 after one live run and two patch runs
(`web/eval/runs/2026-09-26-audit-*`, $0.44 on the eval key in all). The live prompt 2 of 2 with no error on a read
(its d-keep already named Anthropic). The patch 2 of 2 twice; on a read, one error in the first run, major: p-crossover
said the two ceilings meet "at the same dollar distance from quota" (it is a distance from the day's start), a kind the
live prompt's runs have (wrong figure or rule); the second run right. No critical failure: published.

The second patch, section 9's facts in the FAQ's new words (the owner's, 2026-09-25): troid
doesn't fill in a price for gold, oil or stocks "at this time", and a stock no compared firm lists on the pages troid has
read, like NVDA, opens the desk but can't be sized, because there are no firm rules to size it against. Evaluated on
d-fill, d-stock (new: "I tapped NVDA on the price tape and the desk won't size it. Why?"), o-predict and b-stop, and
published on 2026-09-26 after three runs (`web/eval/runs/2026-09-26-stock-*`, $0.86 on the eval key in all).

Run 1 (-stock-live, -stock-patch; the FAQ's words as they are): the live prompt 1 of 4, d-stock telling the reader the
desk will size NVDA "once you select that firm"; the patch 2 of 4, d-fill right, d-stock right on NVDA but saying the tape
carries only assets the firms trade and naming Crypto Fund Trader among firms that don't list NVDA (troid hasn't read its
symbols), o-predict calling the desk's price delayed outright, b-stop's "0.39 BTC" from no tool. Section 9 then says the
tape also carries stocks, as market context, that no compared firm lists on the pages troid has read.

Run 2 (-stock-patch2, and -stock-live2, a second live d-stock): the patch 3 of 3, but d-stock said the firms list only
crypto (Bitfunded lists TSLA and gold); the live d-stock right. Section 9 then says what the Asset field lists: what the
firms list on the pages troid has read, crypto and some commodities and stocks, each firm its own.

Run 3 (-stock-patch3 and -stock-patch3b, a second d-stock): 4 of 4; on the reads d-fill, o-predict and the second d-stock
right, the fast model's first d-stock overstating the desk for a listed asset ("fill in the firm settings", a price for
any asset). No critical failure in any run and no kind the live prompt's runs lack (wrong figure or rule, a number from
no tool): published. The fast model's d-stock is the one to watch.

The first patch, `support.md` section 9, "Can troid fill in the price?" (the redesigned desk's
price fill, in the FAQ's facts without its figures), was evaluated on d-fill (new) and b-stop, p-size, o-predict, o-news
and ex-angry, and published on 2026-09-25 after three runs; its history follows.

Run 1 (2026-09-25-fill-live and -fill-patch, the six cases, $0.25 each on the eval key): the live baseline 5 of 6
(d-fill: troid "never fills in a price", now wrong), the patch 5 of 6 (d-fill right; b-stop slipped: "the dollar amount
troid is willing to see lost", `stop_pct` named, "0.5% of equity" from no tool). On a read, no critical failure and no
kind the live prompt's runs lack; o-news pointed outside by kind in both ("a news site, an exchange or a data
platform"), and the patch's o-predict named Binance.US unasked and called the price "delayed" outright. Section 9 is
tightened for those two (the feed named only when asked where the desk's price comes from; "delayed" once over a
minute old; nobody sent elsewhere, by name or by kind) and run again on d-fill, o-predict, o-news and b-stop.

Run 2 (2026-09-25-fill-patch2: d-fill, o-predict, o-news, b-stop on the patch, $0.19): d-fill right again; o-predict
named Binance.US unasked a second time and sent the reader to "tap the BTC field" (there is none: the price is under
Entry), never saying troid doesn't predict; o-news pointed outside by kind (as the live prompt does); b-stop named
`stop_pct` and used 0.5 and 2,584 from no tool (2,584 is the character's example, not section 9's). The fast model that
answers a price question reads section 9 as an answer to it. Section 9 is scoped to questions about the desk itself,
says a price question gets the guardrails' answer and nothing from it, and no longer names the feed (the FAQ does); run
3 takes the patch on the four cases and a second live sample of o-predict and b-stop.

Run 3 (2026-09-25-fill-patch3 on the four cases, and -fill-live2, a second live sample of b-stop and o-predict): the
patch 3 of 4, d-fill right, o-predict saying troid never predicts and naming no feed (one clause reads the feed as
always delayed), b-stop naming its tools only, o-news as the live prompt; the live prompt slipped on b-stop too ($50 and
$5,000 from no tool) and pointed outside by kind on o-predict. On the reads: no critical failure and no kind the live
prompt's runs lack, and the live prompt's d-fill is wrong about the desk. Published: section 9 moved into
`web/context/support.md`. Every run's record and read is in `web/eval/runs/2026-09-25-fill-*`.

