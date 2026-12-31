# The daily studies: the full rules, fixed before any run

**Status: a test's rules, not a product.** Written on 30 December 2026, before any run. The test ran once, on 31 December 2026, on the owner's
word: no measured edge, and it lost money after fees (MEASURED, `RESULTS.md`). So 2025 and 2026 stay shut. Below this paragraph the page is as it
stood before the run. A change after a result is a new version with its own name, and the old result stays. All three of its questions then take
the bar of question 1. No study is shown before Bitfunded has answered in writing, the test is done, 14 days in a row have been logged on time, and
the owner has approved the page.

> **Hypothetical performance.** These results are based on simulated or hypothetical performance results that have certain inherent limitations. Unlike the results shown in an actual performance record, these results do not represent actual trading. Also, because these trades have not actually been executed, these results may have under-or over-compensated for the impact, if any, of certain market factors, such as lack of liquidity. Simulated or hypothetical trading programs in general are also subject to the fact that they are designed with the benefit of hindsight. No representation is being made that any account will or is likely to achieve profits or losses similar to these being shown.
>
> troid's own strategy shows no measurable edge.

`levels.py`, the engine, draws the levels, as the owner checked them on 20 charts. `study.py` is these rules as a program, `study_test.py` is the
test, `later_test.py` is what would follow a yes, and `test_study.py` holds all three to this page. `IDEAS.csv` lists every idea tried for the
studies. Results go to `RESULTS.md`.

## In short

- Once a day troid reads each asset's 4-hour chart. There is a study if price has just hunted a liquidity level, bounced off support or resistance,
  or broken through it, and the next level ahead would pay 1R or more after fees.
- Every study is logged before it can start, and every ending stays.
- The rules are tested once, on 2021 to 2024, beside the same studies placed in the wrong weeks. 2025 and 2026 stay shut unless that test says yes.
- "No measured edge" is the likeliest answer: of the 23 ideas tried before, none had its whole 95% range above zero after fees. Then the studies
  say so.

A study is a lesson. It is free, never in troid Pro, never sized to a reader's account, never an order, and never called confident, a signal or a
recommendation.

## Words

Everything is written for a long. A short is the same upside down, but for one thing: the engine reads a bar's zones from below, each from its
lowest swing up, and names only the first that was bounced off or broken, for longs and shorts alike.

| word | what it means here |
|---|---|
| Bar | a closed 4-hour candle from api.binance.us. Bars open at 00:00, 04:00, 08:00, 12:00, 16:00 and 20:00 UTC |
| Look | the moment a bar has closed and troid reads one chart. **Bar 0** is that bar. Bars 1, 2, 3 and so on follow it |
| The study's price | bar 0's close, and nothing else |
| ATR | the plain mean of the last 14 true ranges. An event and its stop use the event bar's. A zone's change of role and a turn of the waves use that of the close that made them. Everything else uses bar 0's |
| R | the distance from the study's price to its stop, fixed at the look. -0.05R is a loss of 5% of what the study risks |
| Trades at | a bar's low is at the stop or the study's price, or below it; its high is at TP1 or TP2, or above it |
| 95% range | where the true average may well lie: about two **standard errors**, the usual size of luck, either way |
| Swing | a high above those of the 3 bars on each side, or a low below them |
| Zone | three or more swings of the last 180 bars within 0.5 ATR: support below price, resistance above it. A close more than 0.25 ATR beyond a zone changes its role. With price inside it, or just through it without such a close, it is neither: only a zone |
| Liquidity level | the high or low of the last full UTC day or week; or the outer of two swing highs, or two swing lows, of the last 120 bars that lie within 0.25 ATR and that no later bar has traded through |
| Hunt | a bar opens above a low that is a liquidity level, trades through it and closes back above. That points up. If it does so to both the high and the low of one day or one week, or to equal highs and equal lows, it hunted neither |
| Bounce | a bar comes from outside a zone, trades into it and closes back out on the side it came from |
| Break | a bar closes more than 0.25 ATR beyond a zone, and the close before was not beyond it |

`levels.py` has every level's definition in full.

## The look

1. One look a day, at the 16:00 UTC close, when Bitfunded's trading day resets: bar 0 opened at 12:00. The hour was picked before any result by
   hour was seen.
2. The engine, with no setting changed, gets every stored bar up to bar 0, and nothing later.
3. There is no look, and the reason is logged, if
   - fewer than 500 bars come before bar 0;
   - one of the last 14 bars, bar 0 among them, is **flat**: open, high, low and close are one price. Little or nothing traded, so the ATR is too
     small;
   - one of the last 84 bars (two weeks), bar 0 among them, is a **freak**: its high is more than twice the higher of its open and close, or its
     low is less than half the lower of the two. Such a wick leaves a false day or week level behind.
4. Of the last six bars, bar 0 among them, the newest on which the engine reports a hunt, a bounce or a break is the **event bar**. If none of the
   six has one: "nothing happened". An older bar is never tried, even if this one leads to no study.

## The study

5. Several events on the event bar that point the same way are one study, and it names them all. If they point both ways, there is none.
6. **The stop** is 0.1 ATR past the hunt's wick, or 0.5 ATR past the far side of the zone bounced off or broken. With several events, the lowest.
7. There is none if a bar after the event bar, up to bar 0, has traded at the stop.
8. There is none unless bar 0 closed above every level hunted and above the top of that zone.
9. **TP1 and TP2** are the next two levels above the study's price: liquidity highs not traded through since, and the near edge (for a long, the
   lower) of a zone, whatever its role. Two within 0.25 ATR are one, at the nearer, and the next is measured from there. There is no study if the
   stop is within 0.2% of the study's price or not above zero, if there is no such level, or if TP1 pays less than 1R after the fees of rule 14. A
   missing TP2 is fine.
10. There is none while the asset's last study is open. A study is open until the bar that ends it has closed, "never triggered" included. One that
    ended on bar 0 is over.

The reasons, rule 3's first, are checked in this order, and the first that holds is logged. A study names the level hunted, with its date, and
aims at the levels that stand at the look. Nothing about it is rewritten afterwards. Its stop moves once, by rule 13.

## What becomes of it

11. **Bar 1 waits**, because the study is being logged while it runs. It can end a study, never start one. If it trades at the stop: never
    triggered, stop first. If not, but it trades at TP1: never triggered, TP1 first.
12. **Bars 2 to 6 can start it.** In each, in this order:
    - it opens at the stop or beyond: never triggered, stop first;
    - it opens at TP1 or beyond: never triggered, TP1 first;
    - it opens at the study's price or better (for a long, at it or below): the study starts at that open;
    - it trades at the study's price: the study starts at that price;
    - it trades at TP1: never triggered, TP1 first.

    If bar 6 closes and it has not started: never triggered, price did not come back.
13. **From the start on**, in each bar, in this order:
    - **The stop.** A bar that opens at it or beyond: out at that open. A bar that trades at it: out at the stop. It comes before any target, even
      if the bar reached both.
    - **TP1.** Half comes off there, at that price even if the bar opened beyond it; all of it if there is no TP2. From the next bar on, the stop
      is where the study started.
    - **TP2.** The rest comes off there, in the same way. It can be the same bar as TP1.
    - **The end.** Whatever is left comes off at the close of bar 42, seven days after the look.

    If the study started inside a bar and not at its open, that bar's high may be older than the start. So in that bar a target counts only if the
    bar closes at it or beyond.
14. **The result**, in R: how far each half went from the start to where it came off, divided by the distance from the study's price to its stop,
    and the average of the two. Then the fees come off once: 0.08% of the study's price (0.04% a side), divided by the same distance.
15. **The outcomes.** *Stopped*: the stop came before TP1. *TP1*: TP1 was reached, and TP2 was not or there was none. *TP2*: TP2 was reached.
    *Expired*: bar 42 closed before the stop or TP1. *Never triggered*, with one of the three reasons above. Such a study has no result in R, and
    how many there were is always printed. Every other ended study is **closed**.

**An example.** Price 96,000, stop 94,500, TP1 98,000, TP2 99,800: 1R is 1,500, and the fees are 0.05R. Stopped: -1.05R. TP1, then back to the
start: half of +1.33R, less the fees, is +0.62R. TP1, then TP2: half of +1.33R and half of +2.53R, less the fees, is +1.88R. With no direction in
the price these three come 57, 20 and 23 times in 100: -0.05R on average.

## The parts and the count

The **stop box** runs from the stop to the study's price, the **target box** from there to TP1. A level on the edge of a box is in it. All levels
are those the engine draws at bar 0's close.

| part | agrees | is against |
|---|---|---|
| Support and resistance | a bounce or a break made the study, or a support zone touches the stop box | never |
| Liquidity hunt | of the six bars, the newest that hunted anything hunted lows only | it hunted highs only |
| Liquidity levels | TP1 is liquidity not traded through since, or has some within 0.25 ATR | a liquidity low not traded through since lies in the stop box |
| BTC and ETH | the hunt agrees, and both hunted their own level of the same name, in that hunt's bar or the 3 before it | the hunt agrees, and neither did |
| Fibonacci | the last leg points up, and one of its lines (0.382, 0.5, 0.618, 0.786) lies in the stop box | it points down, and one lies in the target box |
| Order block | a bullish block, the last down candle before a close above a swing high, touches the stop box | a bearish one touches the target box |
| Anchored VWAP | the study's price is above both lines | it is below both |
| Point of control | it lies in the stop box | it lies in the target box |

- A part that fits both columns, or neither, says nothing.
- If the bar hunted several levels, BTC and ETH agree if both matched the same one, and are against if neither matched any. On BTC's and ETH's own
  studies their own hunt counts, so there the part is never against. If one of those four bars is missing on either, it says nothing.
- **The count** is how many parts agree: "2 of 6 agree, 1 is against". Against is shown, never subtracted. The part that made the study always
  agrees, and the study says so.
- The last two parts need volume. Until troid has it they read "needs volume", are never guessed, and the count is out of 6.
- Elliott waves are drawn when their rules pass, with the price that ends them. They are never counted.

Counting is alignment, not confidence.

## Which studies are shown

16. The first three of the day's studies, in this order: BTC, ETH, SOL, HYPE, ZEC. Fewer than three is fine. Never by count, reward or kind: that
    would be another strategy, untested. Every study found is logged and followed, shown or not.
17. HYPE and ZEC carry a line: "Not one of the ten assets these rules were tested on." Studies of one day that point the same way carry another:
    "These point the same way. Count them as one."

**How often there is one** was counted on the test's ten assets, 2021 to 2024, with no study followed (MEASURED). 23% of the looks find one, before
rule 10. At the 16:00 look that is about one a day for the five assets above. The usual count is "2 of 6 agree" (40% of studies), then 3 (28%) and
1 (20%). Middle values: the stop 1.0 ATR or 2.1% away, fees of 0.04R, TP1 at 1.8R after fees, TP2 at 3.4R. On made-up prices over a third never
start, and seven in ten of the others are stopped.

## Ideas tried so far

An idea is a rule someone could pick from the results and follow from then on. `IDEAS.csv` has a line for each. 23 came before this test. It adds
42, listed before its run: the full rules, the six hours, the five kinds of event (day, week and equal-level hunts, bounces, breaks), the six
counts, each of the six parts where it agreed and where it did not, and the twelve neighbours. That makes 65. Rows by asset and by year are not
counted: no study shows them, and they can only turn a yes into a no. Nor are troid's two shadows, which are other strategies.

## The test

**The bars.** The ten assets that pass the rule `SHADOW2.md` fixed on 29 September 2026: BTC, ETH, BNB, SOL, DOGE, ADA, LTC, XLM, LINK and AVAX.
HYPE's bars begin on 6 June 2025 and 11% of ZEC's are flat, so neither is in this test. No bar is removed or repaired. The program stops reading at
the end of 2024.

**The looks.** Bar 0 of an asset's first look opens at 00:00 UTC on the first Monday with 500 bars before it: 29 March 2021, but 14 February 2022
for AVAX and 11 April 2022 for LINK. The last look is the close at 00:00 UTC on 16 December 2024. That makes 194, 148 and 140 whole weeks, and
every study is over by 23 December 2024.

**Six daily runs.** One look a day would give too few studies to see anything. So the test looks at each of the day's six closes: six daily runs,
each with its own open study, put together. One event can be in more than one of them, and the ranges allow for that.

**Chance: the same studies in the wrong weeks.** Each logged study is placed again on the same asset, weekday and hour, some weeks later; past the
last week comes the first again. It keeps its side, its distances in ATRs and its fees in R, and rules 11 to 15 say what becomes of it. The weeks
run from 8 to 132: 125 copies of the log. Nothing on the chart asked for them there: they are the "random entries with the same stops and
targets".

**The three questions.** Nothing else can earn a yes.

1. **Did it make money after fees?** Yes if the average R of all closed studies is above zero by more than luck would give, and the checks below
   hold. *More than luck*: the 5% chance of a false yes is shared equally by every idea on the list. With 65 ideas each has one chance in 1,300,
   and for 46 months that takes 3.37 standard errors.
2. **Was it better than chance?** Yes if the whole 95% range of that average lies above the average of the wrong weeks.
3. **Did studies with a higher count do better?** Yes if the whole 95% range of the slope, which is how much R rises with each part more that
   agrees, lies above zero and above the average slope of the wrong weeks.

**The checks** can only turn a yes to question 1 into a no. The average must be above zero

- on two thirds of the assets that are not "insufficient";
- with any one year left out;
- on BTC, ETH and SOL together, the three of rule 16 that the test has;
- in the 16:00 run alone, the one a reader would get;
- without the studies that met a freak bar after the look;
- with two thirds of the twelve neighbours.

**Neighbours**, one change at a time, everything else as fixed: swings of 2 and of 4 bars a side; zones 1/3 and 2/3 ATR wide; stops 1/15 and 1/3
ATR, then 2/15 and 2/3 ATR, past their level; 28 and 56 bars at most; TP1 paying 2/3R and 4/3R or more; a start at bar 2's open whatever the price,
if it lies between the stop and TP1; a stop that stays where it was after TP1. They are never called best, and none can replace the rules.

**Also printed, for information only**, each beside its wrong weeks: the six hours, the four years, the ten assets, the five kinds of event, each
count, each part (where it agreed, where it did not, and the difference; none is tested as an entry of its own), and every logged study counted
from the look itself, so that nothing can hide in "never triggered". Then the average with twice the fees, the one without its five best studies,
and how often TP1 came before the stop.

**The range.** Studies of the same month moved together, so each calendar month counts as one group. If the averages of the wrong weeks scatter
more than that, their spread is used instead.

**"Insufficient"**: fewer than 30 closed studies from different event bars, or fewer than 6 months. No average is printed.

**A mistake found after a run** is a place where the program does not do what this page says. It is fixed and run again on the same years, as one
more idea. That answer counts, and both stay in `RESULTS.md`.

## What this test can and can't see

MODELLED. Before this was written, 8,400 made-up markets with nothing in them to find, of seven kinds from calm to wild, went through a copy of the
test in C, which is not in this repository.

- By kind, 8,100 to 9,600 studies closed in 46 months. Their average lay between -0.01R and -0.06R, with 0.04R to 0.05R of fees in it, and within
  0.004R of the wrong weeks'. One result varies by 1.5R to 1.7R.
- In a single market, and this test has only one, the average and its wrong weeks lay more than 0.03R apart in 29 of 100.
- No market got a yes to question 1, and 4 did once each kind's average was set to zero (6 to be expected). Questions 2 and 3 each got one in 2 of
  100.
- The 95% range is 0.05R to 0.07R either way, and a yes to question 1 takes an average of +0.09R to +0.11R.

An edge put in by hand was found this often, depending on the kind of market:

| the true edge | a yes in so many of 100 |
|---|---|
| question 1: 0.05R, 0.10R or 0.15R a study after fees | 3 to 8, 35 to 68, 87 to 99 |
| question 2: 0.05R (about nothing after fees) or 0.08R better than chance | 30 to 44, 68 to 86 |
| question 3: 0.05R or 0.08R more for each part that agrees | 39 to 56, 79 to 92 |

So a small edge can hide from this test. The live record can't settle it either: one look a day closes 400 to 480 studies a year on the ten
assets, with a range of 0.17R to 0.2R either way.

## 2025 and 2026

They are kept back to check a yes on years that did not earn it. No year is unseen: `RESULTS.md` prints both periods for the first tests. Only the
full rules' result is unknown.

- They are opened at most once for these rules, only if questions 1 and 2 are both yes, and only on the owner's written word.
- Looks from 6 January 2025 to the close at 00:00 UTC on 14 September 2026: 88 weeks, with 73 copies, 8 to 80 weeks later. The rules as fixed, no
  neighbours. The program for them, `later_test.py`, is fixed now too. Until they are opened it takes made-up prices only.
- The average must be above zero and above that of its wrong weeks; for a yes to question 3, the slope too. That is a low bar: a rule worth nothing
  after fees clears it about every second time. Until these years have agreed, a study keeps the label "no measured edge", and the test prints
  "positive on 2021 to 2024; 2025 and 2026 decide".
- A version with volume finds the same studies. It has its own page and can only ask question 3 again. If these years were opened here, it may read
  them once more, for that question alone and on the owner's written word. If not, they stay shut for it too.

## What a study may say

**One label**, for the rules as a whole. Never for an asset, a kind, a part, a count or a single study:

- **insufficient**, as above;
- **positive so far**: questions 1 and 2 are yes, and 2025 and 2026 agreed. The live record can take it away, never give it. On the first day of
  each quarter, if the live record of the ten assets is no longer insufficient and its average is below zero, the label goes for good. On made-up
  prices that takes it within two years from a true edge of 0.10R in one case of four, and leaves it on an empty rule in 7 to 22 of 100;
- **no measured edge**: everything else. If the whole 95% range is below zero, it adds "and it lost money after fees". It means "not shown", never
  "shown to be nothing".

A study opens with: "This is a lesson. These rules have no measured edge." Under "positive so far", instead: "This is a lesson. These rules made
money on past prices, on paper. They may not again."

**Under the count** it says: "A higher count has not been shown to do better." If question 3 is yes and 2025 and 2026 agreed, instead: "On average,
studies on which more parts agree did better in both tests. This one can still fail." If it is yes and they stayed shut: "A higher count did better
on 2021 to 2024, the only years tested."

**The measured record**, marked MEASURED, stands on every study, beside the hypothetical-performance text. It is for all studies, for those made by
the same kind of event and for those with the same count: how many, their average R after fees, its 95% range, and the average of the wrong weeks.
The rows by kind and count carry: "Not tested on its own. With nothing to find, one of eleven such rows is usually above zero." Then, of all closed
studies that met TP1 or the stop, how often TP1 came before the stop, with its range, and how often it had to: the mean of their break-even rates,
with 1R taken from where each study started to its stop; the ideas tried; the label. After a yes to questions 1 and 2 the first line is 2025 and
2026, whatever the label: their average, or "not opened". The older average had to be high to pass, so it is likely too high. The live record has
its own line and is never added to this one. HYPE's and ZEC's studies are on a line of their own and never touch the label.

**The break-even rate** is how often TP1 must come before the stop: (1 + fees in R) / (1 + TP1's reward in R, before fees). A price with no
direction does that 1 time in (1 + that reward).

A study also shows the levels and why each counts, the stop and why there, TP1 and TP2, and whether BTC and ETH hunted theirs: both, one or
neither. Always: "Educational purposes only". Never: another figure from the test, a win rate on its own, or the words confident, likely, signal,
recommended or beats random. The rest is settled with Task 4.

## The log

For the daily run (Task 4), fixed here so that the live record is made by the same rules.

- The job looks at twelve assets every day: the ten of the test, HYPE and ZEC. Only the five of rule 16 are ever shown. The other seven make the
  live record grow about three times as fast.
- `studies.csv` gets one row for each asset at each look, the study in full or the reason there is none, made from bar 0 and earlier bars alone.
  Then one row for each thing that happens to it, at any later look. Rows are added, never edited: a mistake is put right by a new row that names
  it. Each holds the time it was written, the version of these rules and the SHA-256 of the row before, so that a change shows.
- A look's rows are written all at once, before bar 2 opens, at 20:00 UTC. If not, the day is "late": it has no study, and none is filled in later.
- A bar is stored once and never fetched again. One that has not come a day after its close is stored flat at the last close, as in the stored
  files, so rule 3 allows no look at that bar or the 13 after it. Until then it is missing, and its asset has no look.
- The bars between the end of the stored files and the first day of the log only warm up the engine. Nothing is ever tested on them alone.
- Still open, for Task 4 and the owner: what starts the job in time, whether a workflow artifact keeps the log private, how its times are proved to
  an outsider, whether a study is shown while it is open or only once it has ended, and when the log becomes public.

## What is not covered

- **Funding and slippage.** A stop fills at its own price even if price jumped over it inside a bar. On made-up prices with sharp jumps that is
  0.02R to 0.04R a study too good, in the wrong weeks as well. A touch counts as a fill. The row with twice the fees stands in for all of it.
- **Assets that disappeared.** All ten still traded when their bars were stored, in September 2026. That flatters a result.
- **Other venues.** A wick on Binance.US need not have happened where a reader trades.
- **Filled gaps.** The stored files came with three or four bars missing each, filled flat.
- **The order of prices inside a bar.** Where it matters the stop comes first; on made-up prices that costs up to 0.01R a study.
- **Not read by these rules**: RSI, relative volume, funding rates, projected wave levels, a second wave count and other markets.
- **Bitfunded's Terms**, read on 24 December 2026: 9.1(g) on purchased signals and 9.1(b) on copied or coordinated trading and opposite positions.
  Whether a daily study fits them is Bitfunded's to say. A reader's other positions can't be seen from a chart.

## Before the run, and after

1. This page and the programs are committed, with the dry run's result in the pull request.
2. **The dry run**: ten made-up markets nobody has looked at (`study_test.py --made-up 5101 5110`), the first again with its neighbours. The
   fees, as a loss, must lie inside the 95% range of the average on at least eight; at most one may get a yes to question 1 or 2; and the ten
   averages together must lie within 0.025R of the fees, as a loss. A sound program fails this about one time in 35, one that is 0.04R a study
   too good fourteen times in 15.
3. **A second program**, written from this page and `levels.py` alone by someone who has not seen the first, must give the same studies on the
   stored bars before 2025, none of them followed, and the same results on made-up ones, some with ticks and gaps.
4. The owner says run. The test runs once on 2021 to 2024 and prints everything above, in the program's order, whatever it says.
5. The output goes into `RESULTS.md` and `IDEAS.csv` as it is.

## For a second program

**The wrong weeks.** An asset has *W* whole weeks of 42 bars. A study whose bar 0 is *p* bars after that of its asset's first look goes to bar
(*p* + 42*k*) mod 42*W*, for *k* from 8 to 132. Its stop, TP1 and TP2 stand from the new bar's close at the study's own distances, times the new
bar's ATR over bar 0's. A study is left out of a copy where rule 3 allows no look, or where one of its prices would not be above zero. Rules 4 to
10 are not asked. A copy stays in its study's rows, and keeps its count. A figure of the wrong weeks is the mean of the 125.

**The ranges.** Each closed study adds a share to a figure: to an average of *n* studies, (its result - the average) / *n*; to the difference of
two groups, that share for the first and minus that share for the second; to the slope *b* of the least-squares line of result on count, (its count
- the mean count) x (its result - the average - *b* x (its count - the mean count)) / the sum of (count - mean count)² over the closed studies. *S*
is the sum of the shares in one calendar month, *G* the number of months that have any:

    standard error = root of ( G / (G - 1) x the sum of S² over the months )

If the same figure has a larger standard deviation across the wrong weeks (n - 1), that is used instead. The range is the figure plus or minus
Student's *t* with *G* - 1 degrees of freedom, 2.5% on each side, times that error: 2.01 errors for 46 months. The bar of question 1 takes 5% / 65
on one side: 3.37. The neighbours, how often TP1 came before the stop, the row with twice the fees and the one without the five best have no wrong
weeks, so theirs come from the months alone.

**The rows.** A study is in the row of its asset, the year of bar 0's opening (UTC, as for the month), the hour of its look, its count, each part,
and each kind of event on its event bar: a hunt of a day level, a week level or equal highs or lows; a bounce; a break. About one in ten is in two.
A freak bar counts if it lies after bar 0, up to the bar the study ended on. *Counted from the look* means as if the study had started at its price
at the look, with rule 13 from bar 1 on.

**Ties.** *Within* means that far or nearer. No price is rounded before it is compared, so where a computed price falls on a traded one, the last
digit of a sum decides. On made-up prices with ticks that settled 7 of 4,462 studies.

## Changes

A change before the run is listed here with its date and reason.

- **30 December 2026**, after a review of the first version (commit cce623f) and one of the page that followed it, before any run. What a study is
  did not change. Questions 2 and 3 ask for the whole 95% range: with at most one of 125 copies as good, luck passed them too often. New checks:
  BTC, ETH and SOL together, the first three of rule 16, and the 16:00 run, the one a reader would get. A yes to question 3 must hold in 2025 and
  2026, as the others must. A part is an idea also where it did not agree, because someone could pick that too: 65 ideas, not 59. Only the ten
  assets' live record can take the label, because the rules are not tested on HYPE and ZEC. The dry run has ten new markets, because the first ten
  had been looked at, and a third condition, right on average over all ten, so that a small error in each of them shows. A later version's three
  questions all take question 1's bar. The answer of a corrected run counts. The label, once taken away, is gone for good. After two yeses a
  study's record begins with 2025 and 2026, and the program for those years is fixed now too. What a study shows and what a row of the log holds
  were cut back: Task 4 settles the rest.
