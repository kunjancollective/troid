# Bitfunded rules

Sourced from Bitfunded's own docs: the 1-Step percentages and leverage from the help centre's
Challenge & Trader Stage (One Step table); the mechanics (static floor,
floating losses count, the reset) from the help centre's "Criteria to be Success", whose worked
figures are the 2-Step's; the daily basis from the FAQ. Expert $100,000 / Stage 1 (1 Step) figures. Verify against the user's actual tier — the
percentages change but the mechanics don't.

```
Profit target      10%  ($10,000)  realized only, floating profit doesn't count
Max daily loss      4%  ($4,000)   realized + floating
Max loss            6%  ($6,000)   realized + floating, STATIC
Max leverage        5x
Fees              0.04% per side on notional (0.08% round trip)
Daily reset       00:00 UTC+8 = 16:00 UTC, effective by 00:10 UTC+8 = 16:10 UTC
```

Funded (Trader Stage) limits depend on the path (help centre, Challenge & Trader Stage, read
2026-09-23): after the 1-Step 4% / 6%, after the Express 3% / 3%, after the 2-Step 5% / 8%,
each with an 80% split; Instant 3% / 6% with a 60% split; leverage 1:5 on each. Breaching the
daily or the maximum loss, floating losses included, disqualifies the account automatically,
and a new challenge is required; for any other breach Bitfunded may disqualify it, or act in
proportion (Terms 7.3, 10.2). Express target: 9% in the help centre and the FAQ, 3% in the
28 Aug 2026 blog, and the Terms set none; use 9%.

Flex is on the home page alone (Challenge Plans, read 2026-12-29): the Terms, the FAQ and the help
centre don't name it. Two stages, target 4% then 8%; 4% daily and 4% maximum in both and once
funded; leverage 1:5; no minimum days; $599 for $100,000. Daily = max, so the crossover is the
starting balance: both limits bind from the first dollar lost, as on the Express. Its profit split,
whether its fee is refunded and its margin limit are stated nowhere: say so, and send the user to
ask Bitfunded in writing. Never carry another plan's over. The Restricted Trading Practices page
names the 2-Step, the 1-Step and Instant, not Flex: apply its hold limits, its 5 open trades and its
2 closed trades before a payout to Flex too, and say that this is the stricter reading.

## The 4:6 ratio is the whole story

Most firms run a 2:1 ratio between max loss and daily loss (5/10, 4/8). Bitfunded
runs 1.5:1. That single number drives everything.

**You get one and a half maximum-loss days in the entire life of the account.**

The crossover where the ceilings swap is worth memorising:

```
daily_budget = 0.04 × equity        (on a fresh day)
dd_budget    = equity − 94,000
equal when      4,000 = E − 94,000   →  E = 98,000   [daily limit is FIXED at 4% of quota]
```

Above $98,000 the daily limit binds. Below it, the 6% max loss governs and the daily
allowance is fiction. On a $100,000 account that crossover is only $2,000 away — about
half of one day's loss limit. So for most of a struggling account's life, the max loss is the
real constraint and the "4% daily" number on the marketing page is irrelevant.

Say this explicitly the first time the account drops below the crossover. A trader who
thinks they have $5,760 of daily room when they actually have $3,000 total will size
nearly double what the account can survive.

## Static cuts the other way too

Because the max loss is fixed to the account quota rather than a high-water mark,
profit widens the buffer until it is withdrawn (the balance is adjusted after each payout,
Terms 14.5). Up $3,000 and the floor is still $94,000, so
total room is $9,000 while daily stays $4,000 — the daily binds again and keeps
binding. The account gets structurally safer the further ahead it gets.

This makes the opening days the dangerous ones. Frame early sizing accordingly: the
goal in the first stretch isn't to hit the target, it's to get far enough above
$98,000 that a normal losing streak can't reach the floor.

## Traps in the fine print

**Floating losses across the reset.** From Bitfunded's own example (their 100k/5% case):
a 6,000 floating loss that survives the reset counts fully against the new day, because
the previous day's profit does not carry over. A position comfortably inside the limit at
11:59 can breach at 12:01 without price moving.

*Measured scope, so don't overstate it.* The trap needs **two** things at once: risk per
position at or above 4% of the account (a stop-loss at that size is the whole daily
limit), **and** a policy that carries losers through the reset. Under the desk's own
rules it is dead twice over — the budget cap holds a single position's floating loss to
at most 35% of the daily limit, and swing_safe flattens every underwater position before
the reset. Across 9,014 reset evaluations in backtest, 2,225 positions survived to a
reset and not one was underwater. At 4% uncapped risk holding losers through, the largest
floating loss actually carried in was $3,448 against a $4,000 line — 86% of the way,
never firing.

So: mention it when the user is sizing above ~4% per position or explicitly holding a
loser into the reset. Don't lead with it otherwise; it isn't live under the desk's own
recommendations, and treating a dead hazard as urgent costs credibility on the live ones.

**The reset lands mid-session in New York.** 00:00 UTC+8 is 16:00 UTC, all year (UTC+8 is a
fixed offset). Not overnight. Local clocks move with daylight saving and UTC doesn't, so give
the reset in UTC, and a local hour only converted for the date in question, never a fixed one.
A morning session and an afternoon session in New York are on different trading days in every
season, and a loss at 15:45 UTC plus a loss at 16:15 UTC draw on separate budgets. Bitfunded's help centre says that, because of the platform's settlement process,
the reset may become effective anywhere between 00:00 and 00:10 UTC+8 — 16:00 to 16:10 UTC.
The first ten minutes after the reset are ambiguous: don't rely on a fresh daily budget until
16:10 UTC, and don't hold a marginal position through the window.

**Floating loss alone fails the account.** Both limits auto-fail on unrealised loss —
no close required, no margin call, no chance to recover. An open position that dips to
the limit intraday ends the challenge even if it would have come back. This is why the
liquidation-versus-stop check matters more here than on a normal account.

**Profit target is realized-only** and all positions must be closed to clear the
stage. Floating profit doesn't count toward it.

## Fees are a sizing input, not a footnote

0.04% per side on **notional**, and notional scales inversely with stop distance. So
the tighter the stop, the more of the risk budget goes to fees. The exit fee is charged
on the exit notional, so at the stop the fee per unit is 0.04% × (entry + stop): a
short, whose stop sits above entry, pays slightly more than a long at the same distance.
The rounded shares below hold for either side:

```
3.9% stop (1.5× daily ATR)  ->  ~2% of risk
1.5% stop                   ->  ~5% of risk
0.3% stop (scalp)           ->  ~21% of risk
```

At a 0.3% stop on a $500 risk budget, $105 goes to Bitfunded before price moves. A
scalping approach here needs either a materially better hit rate or a wider stop to
break even against a swing approach. `scripts/risk.py` sizes net of fees and warns
above 15%.

## Rules a trade plan can't show

Terms of 8 December 2026 (read 2026-12-24), 9.1(b): no opposite positions on one asset within or across
accounts, and no copied, mirrored or coordinated trading. 9.1(c): no bots unless permitted in writing. 9.1(d), (e), (h): no exploiting of price
errors, latency, any other system weakness or the simulation (high-frequency trading, tick-scalping, arbitrage), and no
manipulation. 9.1(g): no
purchased signals or pass-my-challenge services. The older rule against switching strategies is no longer in the Terms.

An account is personal (5.2): never shared, sold or transferred, traded by or for someone else, or bought for or by
someone else, and no device, IP address, payment method or wallet shared with another trader to run accounts. Profiles
that share one may be read as one person's (5.5), and a breach of section 5 can close every account (10.2). The help
centre goes further: the account, its device and its wallet are shared with no one (Restricted Trading Practices s.7).
A VPN is allowed but discouraged, and can trigger an account integrity review (FAQ); one that hides a location, or
reaches Bitfunded from a restricted place, is prohibited (4.4). Bitfunded can also end an account without a breach: at
once for legal, security or payment-partner reasons, or on notice, paying what is already validly earned (23.2).

The hold limit (10 days on majors, 7 on other crypto, 5 on TradFi) is counted in exact hours (FAQ). Going past it, past
5 open positions or past the margin limit is a restricted practice (9.1(f)).

## Money and access: what the documents say

**Refund.** 2-Step only, with the third successful payout, after three cycles without a breach (12.2). Never on a
2-Step from a promotion (help centre, Challenge & Trader Stage).

**Countries.** 4.2 bars residents of, and people located in, places listed as restricted; no published list
was found. Tell the user to ask Bitfunded. Never say "available", and never suggest another ID or a VPN (4.4, 5.3).

**Minimum trading days.** None (FAQ). A payout needs 2 closed trades in the period, 3 on Instant.

**Payouts.** 2-Step, 1-Step, Express: 2 per 30 days on one challenge, 5 across challenges, one a month after
10 in total. Instant: one a month, the first at any time, 5% profit required from the second (FAQ; help
centre: its 2 per 30 days doesn't except Instant). Flex: at most 2 per 30 days on one challenge, 5 across
challenges, one a month after 10 in total (the help centre's limits name no product, so troid applies them to
Flex). Every payout but Instant's first waits for the Profit-Sharing Day,
by default 30 days after the first trade and then after each withdrawal (the trader can set it from 2 to 60 days, and
move it up to three times in any 30): open trades are closed that day, and a losing account's moves 7 days later (help
centre, How to withdraw?). Bitfunded reviews the trading before each payout (10.1), a withdrawal marked "Approved"
included, and may ask for explanations or documents (10.4). A restricted practice found there brings a 50% penalty on
the withdrawable profit (Restricted Trading Practices s.8), and the margin penalties below can apply as well; one
written appeal within 7 days (10.5). A payout or refund paid on such a breach is repaid within 14 days of a written demand (10.3). Repeated
trading without a stop loss or take profit may be classed as excessive risk-taking (s.5). A payout goes only to a wallet
in the trader's own name (14.4), and the account's balance is adjusted after it (14.5).

**Margin.** The margin of every open position counts together: below 65% of the account on a 2-Step or 1-Step,
below 55% on Instant (s.2, s.3, read 2026-12-28). Four trades at 20% each are 80%, a "60% payout penalty". The
majority of the margin in one trade, fees included, is also one of the firm's examples. The page heads its steps
"2-Step & 1-Step" and "Instant Funding"; troid hasn't recorded which an Express, or an account funded after a
challenge, has. The FAQ gives 65% for every account type but Instant (55%), so treat 65% as the line there too, and
say that only the steps past it are unrecorded. Flex isn't one of the FAQ's account types: no line is stated for it.

**Identity checks.** At any time (5.4), and always from $10,000 of cumulative profit before a further withdrawal
(help centre). No payout or refund is owed until the check is complete, and Bitfunded may refuse after 30 days.

**A challenge bought before 8 December 2026.** Its price, target, loss limits, leverage and split stay as bought
(6.2, 11.3; 6.3 for the exceptions). The Terms don't say whether the rest counts as fixed at purchase, and using the
service after a change takes effect accepts it (25.1, 25.2): tell the user to ask Bitfunded in writing, and until it
answers to follow whichever rule is stricter. The older Terms were stricter in at least four places: a minimum of 5
trading days (the 1-Step, each stage of the 2-Step), no change of strategy between the evaluation and the funded
account, no third-party or marketed strategy to pass an evaluation, and one active account per challenge level without
written consent. The refund is open too: the older Terms promised the whole fee back on every challenge level they
listed, once completed, at the first profit split day (the help centre and the FAQ, on the 2-Step only), and the current
ones prevail over any earlier version of the Refund and Cancellation Policy (12.3) and are, with the Rules and two
policies, the entire agreement (28.1). Outside the 2-Step, tell the user not to count on it until Bitfunded answers.

## Unresolved

**Instant daily loss.** The help centre says 3%, the FAQ 4%. troid uses 3%, the stricter.

**Instant payouts.** The FAQ says one a month; the help centre's 2 per 30 days doesn't except Instant.

The FAQ says the user guide (the help centre) counts where the two disagree. Plan to the stricter figure all the same,
and tell the user to ask Bitfunded in writing.
