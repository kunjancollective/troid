# The daily studies: the full rules, fixed before any run

**Status: a research log, not a product.** Written on 30 December 2026, before these rules were run on any year. No result of them had
been computed or looked at. A change after a result is a new version with its own name, and the old result stays. No page of the site shows a
study before the gates in the handoff clear.

> **Hypothetical performance.** These results are based on simulated or hypothetical performance results that have certain inherent limitations. Unlike the results shown in an actual performance record, these results do not represent actual trading. Also, because these trades have not actually been executed, these results may have under-or over-compensated for the impact, if any, of certain market factors, such as lack of liquidity. Simulated or hypothetical trading programs in general are also subject to the fact that they are designed with the benefit of hindsight. No representation is being made that any account will or is likely to achieve profits or losses similar to these being shown.
>
> troid's own strategy shows no measurable edge.

The levels, hunts, bounces, breaks, stops and targets are those of `levels.py`, as the owner checked them on 20 charts. `study.py` is the
rules below as a program, `study_test.py` the test, and `IDEAS.csv` every idea tried. Results go to `RESULTS.md`.

## In short

- Once a day troid reads each asset's 4-hour chart. There is a study if price has just hunted a liquidity level, bounced off support or
  resistance, or broken through it, and the next opposing level pays 1R or more after fees.
- Every study is logged before anyone can know how it ends, and every ending stays.
- The rules are tested once, on 2021 to 2024, against the same studies placed in the wrong weeks. 2025 and 2026 stay shut.
- "No measured edge" is the likeliest answer: of the 23 ideas tried before, none cleared zero after fees. If this one doesn't either,
  the studies are lessons and say so.

A study is a lesson on one chart. It is free, never sized to a reader's account, never an order, and never called confident, a signal or
a recommendation.

## Words

- **Bar**: a closed 4-hour candle from api.binance.us. Bars open at 00:00, 04:00, 08:00, 12:00, 16:00 and 20:00 UTC.
- **Look**: the moment a bar has closed and troid reads one asset's chart. **Bar 0** is that bar. Bars 1, 2, 3 and so on follow it.
- **The study's price**: bar 0's close, and nothing else.
- **ATR**: the plain mean of the last 14 true ranges at bar 0's close, as in `levels.py`.
- **R**: the distance from the study's price to its stop, fixed at the look. -0.05R is a loss of 5% of what the study risks.
- A bar **trades at** a level if its high or low touches it or goes beyond.

Everything is written for a long. A short is the same upside down.

## The look

1. One look a day, at the 16:00 UTC close: bar 0 opened at 12:00. It is the close troid's daily loop already waits for, picked before any
   result by hour was seen.
2. The engine gets every stored bar up to bar 0, and nothing later.
3. There is no study, and the reason is logged, if
   - fewer than 500 bars come before bar 0;
   - one of the last 14 bars, bar 0 among them, is **flat**: open, high, low and close are one price. Nothing traded, so the ATR is too
     small;
   - one of the last 84 bars (two weeks), bar 0 among them, is a **freak**: its high is more than twice the higher of its open and close, or
     its low is less than half the lower of the two. Such a wick leaves a false day or week level behind.
4. Of the last six bars, bar 0 among them, take the newest on which the engine reports a hunt, a bounce or a break. That is the **event
   bar**. If none of the six has one: "nothing happened". An older bar is never tried, even if this one leads to no study.

## The study

5. Several events on the event bar that point the same way are one study, and it names them all. If they point both ways, there is none.
6. The stop is the engine's: 0.1 ATR past the hunt's wick, or 0.5 ATR past the far side of the zone. With several events, the one farthest
   from the study's price.
7. There is none if a bar after the event bar, up to bar 0, has traded at the stop.
8. There is none if bar 0 closed back at its level or beyond it. For a long, the close must be above every level hunted and above the top of
   the zone.
9. TP1 and TP2 are the engine's `targets()`: the next two opposing levels from the study's price, liquidity not yet taken and zones, with
   fees of 0.04% a side. There is none if TP1 pays less than 1R after fees, if there is no opposing level, or if the stop is within 0.2% of
   the study's price or not above zero. A missing TP2 is fine.
10. There is none while the asset's last study is still open. A study is open until its outcome is known, "never triggered" included. One
    that ended on bar 0 is over.

The reasons are checked in this order, and the first that holds is logged. Nothing about a study changes after the look: not its price,
stop, targets, parts or count.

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
    - **The stop.** A bar that opens at it or beyond: out at that open. A bar that trades at it: out at the stop. It comes before any target,
      even if the bar reached both.
    - **TP1.** Half comes off there; all of it if there is no TP2. From the next bar on, the stop is where the study started.
    - **TP2.** The rest comes off there. It can be the same bar as TP1.
    - **The end.** Whatever is left comes off at the close of bar 42, seven days after the look.

    If the study started inside a bar and not at its open, that bar's high may be older than the start. So in that bar a target counts only
    if the bar closes at it or beyond, and the stop always fills at the stop.
14. **The result**, in R: for each half, how far it went from the start to where it came off, divided by the distance from the study's price
    to its stop. Then the fees come off once: 0.08% of the study's price (0.04% a side), divided by the same distance. R stays the distance
    shown at the look, also for a study that started at a better price.
15. **The outcomes.** *Stopped*: the stop came before TP1. *TP1*: TP1 was reached, and TP2 was not or there was none. *TP2*: TP2 was reached.
    *Expired*: bar 42 closed before the stop or TP1. *Never triggered*, with one of the three reasons above. A study that never triggered has
    no result in R, and how many there were is always printed.

## The parts and the count

The **red box** runs from the stop to the study's price, the **green box** from there to TP1. A level on the edge of a box is in it. All
levels are those the engine draws at bar 0's close.

| part | agrees | is against |
|---|---|---|
| Support and resistance | a bounce or a break made the study, or a support zone touches the red box | never |
| Liquidity hunt | of the six bars, the newest that hunted anything hunted lows only | it hunted highs only |
| Liquidity levels | TP1 is a liquidity level, or the engine counts one as part of it (within 0.25 ATR) | a low not yet taken lies in the red box |
| BTC and ETH | the hunt agrees, and both hunted their own matching level in its bar or the 3 before it | the hunt agrees, and neither did |
| Fibonacci | the leg points up, and one of its four lines lies in the red box | the leg points down, and one lies in the green box |
| Order block | a bullish block touches the red box | a bearish block touches the green box |
| Anchored VWAP | the study's price is above both lines | it is below both |
| Point of control | it lies in the red box | it lies in the green box |

- A part that fits both columns, or neither, says nothing. If the hunt's bar hunted two levels, BTC and ETH agree if both have matched
  either one, and are against if neither has matched any. If that can't be known, the part says nothing.
- **The count** is how many parts agree: "2 of 6 agree, 1 is against". Against is shown, never subtracted.
- The part that made the study always agrees, and the page says so beside the count: "one of them is the reason for this study".
- The last two parts need volume. Until troid has it they read "needs volume", are never guessed, and the count is out of 6.
- An Elliott count is drawn when its rules pass, with the price that ends it. It never counts.

Counting is alignment, not confidence. Whether a higher count has done better is question 3 of the test.

## Which studies are shown

16. The first three, in this order: BTC, ETH, SOL, HYPE, ZEC. Fewer than three is fine. Never by count, reward or kind: that would be another
    strategy, untested. Every study found is logged and followed, shown or not.
17. HYPE and ZEC carry a line: "Not one of the ten assets these rules were tested on." Studies of one day that point the same way carry
    another: "These move together. Read them as one idea."

## How often the rules find one

Counted before the run, on the ten assets of the test and at every look of it. No study was followed, so this says how often, never how well. It
leaves out rule 10, which needs outcomes.

| 77,280 looks | |
|---|---|
| TP1 pays less than 1R after fees | 36.8% |
| **a study** | **23.1%** |
| nothing happened in the last six bars | 18.9% |
| its stop has traded | 7.6% |
| back past its level | 4.4% |
| no opposing level | 4.1% |
| both ways on one bar | 3.3% |
| a flat bar in the last 14, or a freak bar in the last 84 | 1.7% |
| the stop is within 0.2% of the price | 0.02% |

- That is 17,868 studies from 12,649 event bars. At the 16:00 look it is about one a day for the five assets of rule 16.
- The count is 1 in 20% of them, 2 in 40%, 3 in 28%, 4 in 10%, 5 in 2% and 6 in 0.2%. "2 of 6 agree" is the usual study.
- In the middle one the stop is 1.0 ATR or 2.1% away, the fees are 0.04R, TP1 pays 1.8R and TP2 3.4R. A quarter have no TP2. Half are longs.

| part | agrees | is against |
|---|---|---|
| Support and resistance | 53% | 0% |
| Liquidity hunt | 66% | 11% |
| Liquidity levels | 52% | 5% |
| BTC and ETH | 16% | 27% |
| Fibonacci | 26% | 31% |
| Order block | 21% | 30% |

## The test

**The bars.** The ten assets that pass the rule `SHADOW2.md` fixed on 29 September 2026: BTC, ETH, BNB, SOL, DOGE, ADA, LTC, XLM, LINK and
AVAX. HYPE's bars begin on 6 June 2025 and 11% of ZEC's are flat, so neither is in any result. No bar is removed or repaired. The program
stops reading at the end of 2024.

**The looks.** Bar 0 of an asset's first look opens at 00:00 UTC on the first Monday with 500 bars before it: 29 March 2021, but
14 February 2022 for AVAX and 11 April 2022 for LINK. The last look is the close at 00:00 UTC on 16 December 2024. That makes 194, 148 and
140 whole weeks, and every study is over by 23 December 2024.

**Six daily runs.** One look a day would give too few studies to see anything. So the test looks at each of the day's six closes: six daily
runs, each with its own open study, put together. One event can be in more than one of them, and the ranges below allow for that. The 16:00
run, the one readers get, has its own row.

**Chance: the same studies in the wrong weeks.** Every logged study is placed again *k* weeks later, on the same asset, weekday and hour. It
keeps its side, its distances in ATRs and its fees in R, and rules 11 to 15 say what becomes of it. *k* runs from 8 to 132. That makes 125
copies of the whole log, each with the same studies, days and assets together as the real one, and none within eight weeks of it. Exactly:

- a study whose bar 0 is *p* bars after its asset's first goes to bar (*p* + 42*k*) mod 42*W*, *W* being the asset's weeks: past the last week
  comes the first again;
- the stop, TP1 and TP2 stand from the new bar's close at the study's own distances, times the new bar's ATR over the study's;
- a study is left out of a copy where rule 3 allows no look, or where one of its prices would not be above zero. Rules 4 to 10 are not asked.

These are the "random entries with the same stops and targets". Nothing is drawn by lot, so anyone gets the same numbers.

**The three questions.** Nothing else can earn a yes.

1. **Does it make money after fees?** Yes if the average R of all closed studies is above zero by more than luck would give, and the checks
   below hold. *More than luck*: a chance of 5% is shared equally by every idea in `IDEAS.csv`, this test's among them. With 59 ideas each has
   one chance in 1,180. For 46 months that takes 3.34 standard errors: what Student's *t* with 45 degrees of freedom passes, on one side, with
   that chance. The longer the list, the higher this bar.
2. **Is it better than chance?** Yes if at most one of the 125 copies has an average as high.
3. **Do studies with a higher count do better?** Yes if the slope of R on the count (least squares, all closed studies) is above zero, and at
   most one of the 125 copies has one as high.

**The checks** can only turn a yes to question 1 into a no. The average must be above zero

- on two thirds of the assets that are not "insufficient";
- with any one year left out;
- with two thirds of the twelve neighbours;
- without the studies that met a freak bar between the look and their end.

**Neighbours**, one change at a time, everything else as fixed: swings of 2 and of 4 bars a side; zones 0.33 and 0.67 ATR wide; both stops a
third nearer and a third farther; 28 and 56 bars at most; TP1 paying 0.67R and 1.33R or more; a start at bar 2's open whatever the price; a
stop that stays where it was after TP1. They are printed in this order, never called best, and none can replace the rules. They get no copies in
the wrong weeks, so their ranges come from the months alone.

**Also printed, for information only**, each beside its wrong weeks: the six hours, the four years, the ten assets, the five kinds of event,
each part alone (the studies where it agreed, the others, and the difference), each count, and every logged study counted from the look
itself, so that nothing can hide in "never triggered". Then the average with twice the fees, and without its five best studies.

**The range.** Studies that ran in the same month moved together, so the calendar month of bar 0 (UTC) is one group. With *n* studies in *G*
months, and *S* the sum of (result - average) in one month:

    standard error = root of ( G / (G - 1) x the sum of S² over the months ) / n

If the copies' averages for the same row have a larger standard deviation, that is used instead. The 95% range is the average plus or minus 2.01
standard errors for 46 months: Student's *t* with *G* - 1 degrees of freedom.

**"Insufficient"**: fewer than 30 closed studies from different event bars, or fewer than 6 months. No average is printed.

**A mistake found after a run** is fixed and run again as one more idea on the list. Both results stay in `RESULTS.md`.

## What this test can and can't see

Before this was written, forty made-up markets with nothing in them to find went through the whole test (`--made-up 101 140`).

- In each, about 14,900 studies were logged and 9,300 closed, from 7,200 event bars in 46 months. One study's result varies by about 1.5R.
- The average came out at -0.049R. The fees are 0.043R of that, and the stop coming first is the rest. The wrong weeks lost 0.044R.
- From one market to the next the average varied by 0.026R, which is what the range claims. Minus the fees lay inside the 95% range in 37 of 40.
- None of the forty got a yes to any question.

So the 95% range will be about 0.05R either way, wider if real prices move together more than these did. A yes to question 1 needs an average of
about +0.09R. A true edge of 0.12R a study would reach that nearly nine times in ten, one of 0.10R two times in three, one of 0.05R one time in ten.
The checks can only lower those odds. A small edge can hide from this test, and the answer would still be "no measured edge".

Questions 2 and 3 see a little further. Studies truly 0.08R better than chance would get a yes to question 2 eight times in ten, 0.05R five times in
ten. For question 3 it takes about 0.06R more for each part that agrees.

The live record can't settle it either. The twelve assets of the log give two or three studies a day, and two in five never start. A year of that is
some 500 closed studies, with a range of about 0.15R either way. After 30, a price with no direction is above zero four times in ten.

## 2025 and 2026

They were kept out of this test, but they are not unseen. `RESULTS.md` prints both years for the first setups: all lost there or could not be
told from zero. Ten splits of those trades were read over all years too. Only the full rules' result there is unknown.

- They are opened at most once, only if questions 1 and 2 are both yes, and only on the owner's written word.
- Looks from 6 January 2025 to the close at 00:00 UTC on 14 September 2026: 88 weeks, with 73 copies (*k* from 8 to 80). The rules as fixed, no
  neighbours. Looks between 16 December 2024 and 5 January 2025 belong to neither period.
- They can only take the claim away: the average must be above zero, and above the average of its wrong weeks.
- If they stay shut, they wait for the version with volume.

## What a study may say

**One label**, for the rules as a whole. Never for an asset, a kind, a part, a count or a single study:

- **insufficient**, as above;
- **positive so far**: questions 1 and 2 are yes, and 2025 and 2026 agreed. The live record can take it away, never give it. On the first day of
  each quarter, if that record is no longer insufficient and its average is below zero, the label goes;
- **no measured edge**: everything else. If the whole 95% range is below zero, it adds "and it lost money after fees". It means "not shown", never
  "shown to be nothing".

**On every study:**

| what | how |
|---|---|
| The levels and why each counts | the engine's, with the bars that made them |
| The stop, TP1 and TP2, and why there | the level behind each; TP1 and TP2 in R after fees |
| BTC and ETH | for a hunt: both, one or neither |
| The count | "2 of 6 agree, 1 is against", with the reason for the study named. Under it, unless question 3 is yes: "A higher count has not been shown to do better" |
| The break-even rate | how often TP1 must come before the stop: (1 + fees in R) / (1 + TP1's reward in R). Beside it, what a price with no direction does: 1 / (1 + that reward). With a TP2, also the stricter figure, for when TP2 is never reached: half the reward in the first formula |
| The measured record | MEASURED, three rows: all studies, those made by the same kind of event, those with the same count. Each has its number, average R after fees, 95% range and the average of its wrong weeks. Then how often TP1 came before the stop, with its range, and how often it had to; the ideas tried; the label |
| The live record | on its own line, never added to the measured one |
| Is this move normal? | the stop's distance over the average high-to-low range of the last 14 full UTC days, and the correlation of the last 180 changes of the 4-hour close with BTC's and with ETH's. Shown, never used |
| Always | "Educational purposes only", and the hypothetical-performance text above beside the measured record |

Never on a study: confident, likely, signal, recommended, beats random, or a win rate on its own.

## The log

For the daily run (Task 4), fixed here so that the live record is made by the same rules.

- The job looks at twelve assets every day: the ten of the test, HYPE and ZEC. Only the five of rule 16 are ever shown. The other seven make the live
  record grow more than twice as fast, and keep it comparable with the test.
- One row for each asset at each look: the study in full, or the reason there is none. Then one row for each thing that happens to it. Rows are
  added, never edited. A correction is a new row that names the old one.
- A look's rows must be written before bar 2 opens, at 20:00 UTC. If not, the day is "late": it has no study, and none is filled in later. What
  becomes of a study follows from the bars alone, so those rows can be written at any later look.
- Each row carries the time it was written, the commit of these rules, the SHA-256 of `levels.py`, `study.py` and the bars used, and the SHA-256
  of the row before it. Before adding, the job checks that chain and makes the last days' rows again from the stored bars. If they differ, it
  stops and a person looks.
- A bar is stored once and never fetched again. One that the exchange never gives is stored flat at the last close, as in the stored files, so
  rule 3 allows no look for the next 14 bars.
- The bars between the end of the stored files and the first day of the log only warm up the engine. Nothing is ever tested on them alone.
- How the time is proved to an outsider, and where the private log lives, is settled with Task 4.

## Ideas tried so far

An idea is a rule someone could pick from the results and follow from then on. `IDEAS.csv` lists them, one line each. 23 came before this test. It
adds 36: the full rules, the six hours, the five kinds of event, the six counts, the six parts and the twelve neighbours. That makes 59. Rows by
asset and by year are not ideas: they show whether one rule holds everywhere, and none of them is ever given a label.

A line is written before its run, and the result after it. The best of 59 worthless ideas would still look about 2.3 standard errors good, which is
why question 1 asks for 3.3. troid-shadow-1 and troid-shadow-2 are other strategies with their own files (`STRATEGY.md`, `SHADOW2.md`) and are not
on this list.

## What was wrong with the first tests' random entries

In `RESULTS.md` most setups lost less than random entries "with the same stops". That comparison was not a fair one, so it says nothing for the
levels.

1. **The stops were not the same.** They were carried over in per cent of the price. On a wilder day the same per cent is a far tighter stop: under
   a quarter of an ATR for 11.5% of the random entries beside the prior-day hunts, against 4.5% of the hunts. With a stop that near, one bar often
   reaches both the stop and the target, and the tests take the stop. A price with no direction should lose only the fees. These entries lost
   another 0.03R to 0.17R.
2. **A few were short when a coin came back.** After years of flat bars TRX opened at 0.326 on 16 April 2026, up from 0.067, and XRP at 0.7725 on
   14 July 2023, up from 0.297. One random entry lost 1,500R there. The setups had none of these.

With each setup's own stops in ATRs, its own fees and the same exits, on made-up prices with nothing in them:

| setup | measured, with its 95% range | random entries then | made-up prices |
|---|---|---|---|
| hunt, prior day | -0.080R [-0.106, -0.055] | -0.153R | -0.101R |
| hunt, prior week | -0.103R [-0.140, -0.067] | -0.235R | -0.101R |
| hunt, equal highs or lows | -0.111R [-0.176, -0.046] | -0.108R | -0.094R |
| bounce | -0.030R [-0.051, -0.008] | -0.095R | -0.040R |
| break | -0.018R [-0.048, +0.012] | -0.067R | -0.034R |

All five lie inside the setup's own range: nothing here tells the levels from chance. The setups' own figures stand. The rows under the 20-bar hunts
and the wave counts were drawn the same way. Here distances are carried over in ATRs, no asset was away for more than a day, and on made-up prices
the wrong weeks lose the fees and hardly more (above).

## What Task 1 left open, and what these rules say

| from kunjancollective/troid#89 | here |
|---|---|
| Which assets count | ten in the test; HYPE and ZEC are shown, with a line saying they are not in it |
| Two kinds of flat bars, freak wicks | rule 3, and the check without studies that met a freak bar |
| No second target, or a second inside the first's zone | rules 9 and 13. The engine's targets are taken as they are |
| A first target that overlaps the zone just traded, or is drawn on the trade's own side | the zone just traded lies behind the price: rule 8 |
| A start already back past the level | rule 8 at the look. After it the level no longer matters: the stop does |
| Two events on one bar | rule 5 |
| A level that did not stand before its own bar | kept, as tested. The study shows it as the event's own |
| A day's last bar | the 16:00 look has none. In the test one run in six does: the study shows the level hunted, and aims at those that stand next |
| A top or bottom shared by two bars | no swing, as in the engine |
| Stops within 0.2% of the entry | no study: rule 9. The first tests left them out too, which `RESULTS.md` did not say |
| Which Fibonacci legs count | every one the engine draws, however short, wherever price has gone since |
| The point of control's range | between the last swing high and the last swing low, as in the engine |
| Ideas already tried | `IDEAS.csv` |

## What is not covered

- Funding, and slippage beyond a stop that is jumped at a bar's open. The row with twice the fees stands in for both.
- Other venues. A wick on Binance.US need not have happened where a reader trades.
- Assets that disappeared: the ten are all still listed.
- The order of prices inside a bar. Where it matters the stop comes first; on made-up prices that costs less than 0.01R a study.
- RSI, relative volume and funding, which the plan names as supporting indicators. The handoff leaves them out, and so do these rules.
- Bitfunded's rule against opposite positions can't be seen from a chart. One open study an asset avoids it here. A reader's own account is the
  reader's to check.

## Before the run, and after

1. This file is committed. Then the program, with the dry run's output.
2. **The dry run**: ten made-up markets with nothing in them to find (`study_test.py --made-up 1 10`). The average must be minus the fees within its
   95% range on at least eight, and no more than one of them may get a yes to question 1 or 2.
3. **A second program**, written from this file and `levels.py` alone by someone who has not seen the first, must give the same studies on the stored
   bars, and the same results on made-up ones.
4. The owner says run. The test runs once on 2021 to 2024 and prints everything above, in the same order, whatever it says.
5. The output goes into `RESULTS.md` and `IDEAS.csv` as it is.

## Changes

None yet. A change before the run is listed here with its date and reason. After the run, a change is a new version.
