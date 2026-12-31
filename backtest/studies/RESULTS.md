# The daily studies: every test, as it came out

> **Hypothetical performance.** These results are based on simulated or hypothetical performance results that have certain inherent limitations. Unlike the results shown in an actual performance record, these results do not represent actual trading. Also, because these trades have not actually been executed, these results may have under-or over-compensated for the impact, if any, of certain market factors, such as lack of liquidity. Simulated or hypothetical trading programs in general are also subject to the fact that they are designed with the benefit of hindsight. No representation is being made that any account will or is likely to achieve profits or losses similar to these being shown.
>
> troid's own strategy shows no measurable edge. Every row below is MEASURED, but for the last column of the table under "What was wrong with the random rows", which is MODELLED; none is stated as fact.

**The full rules were tested once, on 31 December 2026, on the years 2021 to 2024: no measured edge, and they lost money after fees.** MEASURED:
10,016 closed studies averaged -0.078R after fees, 95% range -0.123R to -0.033R. The same studies in the wrong weeks averaged -0.037R, so the
rules did no better than chance. Studies on which more parts agreed did no better either, and none of the twelve neighbouring settings made money.
So 2025 and 2026 stay shut, as `DESIGN.md` says. The whole output is the last section.

## The first tests (2026-12-24)

MEASURED, exploratory, 2026-12-24. Run from the repo root; the rules are fixed at the top of each script. 4h bars, api.binance.us, no volume.

**The "random" rows of the first tests are not a fair comparison** (found on 2026-12-30; why: "What was wrong with the random rows"). Beside the
five setups at named levels they lost 0.01R to 0.13R more than a fair one does, and a fair one can't settle whether any of the five beats chance.
The random rows under the 20-bar hunts ("sweep" below) and the wave counts were drawn the same way and have no fair one yet. Every other row
stands. The tests also left out each trade whose stop was within 0.2% of its entry.

```
A sweep, all                 n=16216 mean=-0.081R CI[-0.110,-0.051] win=48%
B sweep with trend           n= 5757 mean=-0.042R CI[-0.087,+0.002] win=49%
random, same stops           n=58659 mean=-0.138R CI[-0.162,-0.114] win=44%
A 2021-2024                  n=10831 mean=-0.077R CI[-0.112,-0.041] win=48%
A 2025-2026                  n= 5385 mean=-0.089R CI[-0.143,-0.035] win=47%
B 2021-2024                  n= 3815 mean=-0.028R CI[-0.081,+0.025] win=50%
B 2025-2026                  n= 1942 mean=-0.070R CI[-0.152,+0.012] win=48%
20 2 {'ATOMUSDT': (980, -0.079), 'BCHUSDT': (880, 0.008), 'XRPUSDT': (482, -0.159), 'DOTUSDT': (786, -0.053), 'LINKUSDT': (867, -0.098), 'ADAUSDT': (990, -0.096), 'AVAXUSDT': (828, -0.073), 'SOLUSDT': (1089, -0.101), 'BTCUSDT': (1038, -0.138), 'LTCUSDT': (988, -0.086), 'UNIUSDT': (921, -0.075), 'DOGEUSDT': (937, -0.081), 'TRXUSDT': (172, 0.101), 'ETHUSDT': (1055, -0.041), 'XLMUSDT': (941, -0.111), 'HYPEUSDT': (219, -0.051), 'ZECUSDT': (631, -0.07), 'BNBUSDT': (925, -0.08), 'ALGOUSDT': (763, -0.126), 'ETCUSDT': (724, -0.058)}

k 3
  end of wave 2              n=  727 mean=+0.015R CI[-0.056,+0.085] win=57%
  random, same stops/targets 2 n= 7864 mean=-0.034R CI[-0.071,+0.004] win=54%
     2021-2024               n=  476 mean=+0.072R CI[-0.012,+0.155] win=61%
     2025-2026               n=  251 mean=-0.093R CI[-0.219,+0.033] win=51%
     assets positive 13 of 20
  end of wave 4              n=  220 mean=-0.111R CI[-0.197,-0.025] win=65%
  random, same stops/targets 4 n= 1776 mean=+0.010R CI[-0.021,+0.041] win=70%
     2021-2024               n=  149 mean=-0.117R CI[-0.227,-0.008] win=66%
     2025-2026               n=   71 mean=-0.098R CI[-0.234,+0.038] win=65%
     assets positive 7 of 20
k 2
  end of wave 2              n= 1189 mean=-0.026R CI[-0.083,+0.032] win=57%
  random, same stops/targets 2 n=14240 mean=-0.019R CI[-0.037,+0.000] win=56%
  end of wave 4              n=  378 mean=-0.069R CI[-0.133,-0.004] win=67%
  random, same stops/targets 4 n= 3048 mean=-0.018R CI[-0.040,+0.005] win=68%
k 4
  end of wave 2              n=  523 mean=-0.005R CI[-0.085,+0.074] win=56%
  random, same stops/targets 2 n= 5504 mean=-0.025R CI[-0.047,-0.004] win=55%
  end of wave 4              n=  143 mean=-0.116R CI[-0.235,+0.003] win=63%
  random, same stops/targets 4 n= 1168 mean=+0.001R CI[-0.051,+0.054] win=71%
```

## Hunts at named levels, support and resistance (levels_test.py, 2026-12-28)

MEASURED, exploratory. Same bars, exits and cost as above.

```
hunt: prior day              n=14797 mean=-0.080R CI[-0.106,-0.055] win=48%
   random, same stops        n=67779 mean=-0.153R CI[-0.164,-0.141] win=43%
   2021-2024                 n=10144 mean=-0.072R CI[-0.102,-0.042] win=48%
   2025-2026                 n= 4653 mean=-0.100R CI[-0.147,-0.053] win=47%
    assets positive 3 of 20
hunt: prior week             n= 5169 mean=-0.103R CI[-0.140,-0.067] win=47%
   random, same stops        n=20541 mean=-0.235R CI[-0.382,-0.087] win=44%
   2021-2024                 n= 3446 mean=-0.123R CI[-0.168,-0.078] win=46%
   2025-2026                 n= 1723 mean=-0.063R CI[-0.127,-0.000] win=49%
    assets positive 1 of 20
hunt: equal highs/lows       n= 1275 mean=-0.111R CI[-0.176,-0.046] win=46%
   random, same stops        n= 3915 mean=-0.108R CI[-0.141,-0.075] win=45%
   2021-2024                 n=  871 mean=-0.129R CI[-0.209,-0.050] win=45%
   2025-2026                 n=  404 mean=-0.070R CI[-0.182,+0.042] win=47%
    assets positive 4 of 20
bounce off support/resistance n=12628 mean=-0.030R CI[-0.051,-0.008] win=49%
   random, same stops        n=125052 mean=-0.095R CI[-0.126,-0.064] win=46%
   2021-2024                 n= 8210 mean=-0.023R CI[-0.049,+0.004] win=50%
   2025-2026                 n= 4418 mean=-0.043R CI[-0.079,-0.006] win=49%
    assets positive 3 of 20
break of support/resistance  n=10761 mean=-0.018R CI[-0.048,+0.012] win=50%
   random, same stops        n=66063 mean=-0.067R CI[-0.088,-0.047] win=47%
   2021-2024                 n= 6843 mean=-0.009R CI[-0.046,+0.027] win=50%
   2025-2026                 n= 3918 mean=-0.033R CI[-0.085,+0.019] win=49%
    assets positive 9 of 20
```

## Ten splits of those trades (splits_test.py, 2026-12-28)

MEASURED, exploratory. The same trades, read once over all years while the engine was checked. Someone could have picked one of these rows, so each
is an idea tried: lines 14 to 23 of `IDEAS.csv`.

```
split: bounce, zone already in that role n=10885 mean=-0.040R CI[-0.064,-0.016] win=49%
split: bounce, zone in the other role n= 1743 mean=+0.037R CI[-0.024,+0.097] win=52%
split: break that changed the role n= 7452 mean=-0.013R CI[-0.051,+0.025] win=50%
split: break that did not    n= 3309 mean=-0.029R CI[-0.069,+0.011] win=50%
split: day level, first pass n=10546 mean=-0.093R CI[-0.122,-0.064] win=48%
split: day level, traded through n= 1881 mean=-0.066R CI[-0.123,-0.008] win=48%
split: day level, closed beyond n= 2370 mean=-0.037R CI[-0.092,+0.018] win=49%
split: week level, first pass n= 1953 mean=-0.089R CI[-0.149,-0.030] win=47%
split: week level, traded through n=  623 mean=-0.108R CI[-0.195,-0.021] win=47%
split: week level, closed beyond n= 2593 mean=-0.112R CI[-0.160,-0.065] win=46%
```

## What was wrong with the random rows (2026-12-30)

1. **The stops were not the same.** They were carried over in per cent of the price. On a wilder day the same per cent is a far tighter stop: under
   a quarter of an ATR for 11.5% of the random entries beside the prior-day hunts, against 4.5% of the hunts. With a stop that near, one bar often
   reaches both the stop and the target, and the tests take the stop.
2. **A few were short when a coin came back.** After years of flat bars TRX opened at 0.326 on 16 April 2026, up from 0.067, and XRP at 0.7725 on
   14 July 2023, up from 0.297. One random entry lost 1,500R there. The setups had none of these.

A fair one is MODELLED here, by a program that is not in this repository: each setup's own stops in ATRs, its own fees and the same exits, from
random bars of made-up prices with nothing in them to find (about 96,000 for each setup: right within 0.006R for those prices).

| setup | measured, with its 95% range | random rows above | fair, on made-up prices |
|---|---|---|---|
| hunt, prior day | -0.080R [-0.106, -0.055] | -0.153R | -0.101R |
| hunt, prior week | -0.103R [-0.140, -0.067] | -0.235R | -0.101R |
| hunt, equal highs or lows | -0.111R [-0.176, -0.046] | -0.108R | -0.094R |
| bounce | -0.030R [-0.051, -0.008] | -0.095R | -0.040R |
| break | -0.018R [-0.048, +0.012] | -0.067R | -0.034R |

All five lie inside the setup's own range. Other kinds of made-up prices move the last column by up to 0.02R (prior-day hunts: -0.097R to
-0.118R, often outside their range). So this can't tell the levels from chance, either way.

## The full rules, 2021 to 2024 (run once, 2026-12-31)

The owner said "Run the test" on 31 December 2026. The rules are `DESIGN.md` as it stood before the run, in commit 5fe89e9: the SHA-256 of it and of
`IDEAS.csv` below are that commit's. Below is all the program printed, as it is, but for the 42 lines that went into `IDEAS.csv`.

A second program, not in this repository, was run on the same bars afterwards. Its looks, studies and ends were written from `DESIGN.md` and
`levels.py` alone, before the run; its figures from the formulas on that page, after it. It gave the same 14,929 studies, each with the same end and
result, the same 125 wrong weeks, and every line below the bars' hashes, word for word.

No row below is a finding. Only the three questions could earn a yes, and none did.

```
MEASURED. 2021 to 2024, api.binance.us, 4-hour bars, 0.04% a side. The owner's word to run it: https://github.com/kunjancollective/troid/pull/118
Python 3.13.18
  b6b072581872ecd10d447ea6dfc4781429d1a90188049f8557f25fd5ff036490  DESIGN.md
  3a47682546d66217ccf70b483d504e3d6eff30881af9ba8463b8251e0c3ef095  IDEAS.csv
  e51598b7b8143d7865b98ae0b0e643dbba5e5bb6a5f88a58fde48f4f9b008cbf  levels.py
  e7105eadd78f67df889e74ddaa2c7f504a5bf49977ec826c8ed320809b6cea82  study.py
  b70bb4bf9d4b18cabfb4036aab2ea5ad8f5307455ff989579b19dedcbf23118d  study_test.py
  cb8d927defbc75081bcc6dbed2495893811a5e147244b4ed8416a6fbaf6f3fd0  later_test.py
  fef1ee93af748b1cd790e074f1e872f14ba2139d01782bc1f34680829e687f07  BTC, 8,766 bars
  eb79b3a76af9cb16d3e2275649c2698bb0e073aa2dc524e92acf8ebe79cddf1a  ETH, 8,766 bars
  5f0411329bf9babcb742439cc3e8b7ecc58dc6064cb5ca19affec3ffa4263f10  BNB, 8,766 bars
  21ce1d367fc8451599281292c8da3caa3d57680a75715732cf69e6b24394d70a  SOL, 8,766 bars
  b7c492060fe5ed8da135b8481dbdd9b463f6bce39efca015bf120b335d146cb7  DOGE, 8,766 bars
  49d2326d4e38370de6e5c1fbdf2d89c59aa2d1855e9a27ecc01a152a484b840b  ADA, 8,766 bars
  0e4ea27fff5e180ff6378b686a07fbf881de0582c0b9e7283ebeaadf53d070ee  LTC, 8,766 bars
  74af6bd87619cce67b75da2ebb52059ddd775f42b22282eb75bf2ff552d7361a  XLM, 8,766 bars
  5f9648c50dd4e735bba02a904f4678efa6e8095f4e7800ce63b0595c111aa55f  LINK, 6,498 bars
  5b23c218300ab48c1730d0f80dc847f7f1df74cd3cdc34e7e9beab97af3b5af8  AVAX, 6,837 bars

77,280 looks, and what each found:
  TP1 pays less than 1R after fees                                36.8%
  a study                                                         23.1%
  nothing happened                                                18.9%
  its stop has traded                                              7.6%
  back past its level                                              4.4%
  no opposing level                                                4.1%
  both ways on one bar                                             3.3%
  a flat bar in the last 14                                        1.0%
  a freak bar in the last 84                                       0.7%
  the stop is within 0.2% of the entry, or already passed          0.0%
14,929 studies logged (2,939 more left out: the asset's last one was still open); 10,016 closed, from 7,359 events in 46 months. What became of them:
  TP1                                                             10.5%  wrong weeks  10.6%
  TP2                                                              7.9%  wrong weeks   8.0%
  expired                                                          1.5%  wrong weeks   2.1%
  never triggered: TP1 first                                      11.0%  wrong weeks  11.8%
  never triggered: price did not come back                         4.8%  wrong weeks   4.2%
  never triggered: stop first                                     17.1%  wrong weeks  17.8%
  stopped                                                         47.1%  wrong weeks  45.5%
  TP1 before the stop in 28.1% [26.7%, 29.6%] of those that met either; from where they started, 31.4% needed
  The fees are 0.0426R a study

1 money after fees?    -0.0781R, 95% range [-0.1233, -0.0330]: no
    above +0.0756R, the bar with 65 ideas: no
    above zero on two thirds of the 10 assets: no
    above zero with any one year left out: no
    above zero on BTC, ETH and SOL together: no
    above zero in the 16:00 run: no
    above zero without the studies that met a freak bar: no
    above zero with two thirds of the 12 neighbours: no
2 better than chance?  the whole range above the wrong weeks' -0.0369R: no
3 more agree, better?  -0.0043R for each part more, 95% range [-0.0464, +0.0378]; all of it above zero and above the wrong weeks' -0.0006R: no
So: no measured edge, and it lost money after fees

Closed studies, their average R after fees and its 95% range. By luck alone about one range in twenty leaves its wrong weeks out.
all                                          n= 10016  -0.078R [-0.123, -0.033]  wrong weeks -0.037R
look at 00:00 UTC                            n=  1008  -0.131R [-0.229, -0.032]  wrong weeks -0.057R
look at 04:00 UTC                            n=  1901  -0.137R [-0.215, -0.059]  wrong weeks -0.040R
look at 08:00 UTC                            n=  1886  -0.081R [-0.155, -0.007]  wrong weeks -0.044R
look at 12:00 UTC                            n=  1633  -0.105R [-0.185, -0.024]  wrong weeks -0.043R
look at 16:00 UTC                            n=  1721  -0.060R [-0.142, +0.023]  wrong weeks -0.021R
look at 20:00 UTC                            n=  1867  +0.019R [-0.059, +0.096]  wrong weeks -0.024R
2021                                         n=  1700  -0.034R [-0.174, +0.107]  wrong weeks -0.033R
2022                                         n=  2838  -0.067R [-0.159, +0.024]  wrong weeks -0.038R
2023                                         n=  2730  -0.093R [-0.217, +0.031]  wrong weeks -0.048R
2024                                         n=  2748  -0.102R [-0.191, -0.012]  wrong weeks -0.027R
BTC                                          n=   967  -0.156R [-0.304, -0.008]  wrong weeks -0.064R
ETH                                          n=  1097  -0.035R [-0.185, +0.115]  wrong weeks -0.044R
BNB                                          n=  1066  -0.075R [-0.223, +0.072]  wrong weeks -0.030R
SOL                                          n=  1040  -0.112R [-0.229, +0.005]  wrong weeks -0.011R
DOGE                                         n=  1191  -0.017R [-0.142, +0.109]  wrong weeks -0.015R
ADA                                          n=  1010  -0.094R [-0.232, +0.045]  wrong weeks -0.022R
LTC                                          n=  1132  -0.046R [-0.159, +0.067]  wrong weeks -0.060R
XLM                                          n=  1040  -0.057R [-0.186, +0.073]  wrong weeks -0.064R
LINK                                         n=   684  -0.057R [-0.202, +0.089]  wrong weeks -0.047R
AVAX                                         n=   789  -0.166R [-0.311, -0.022]  wrong weeks -0.014R
made by a hunt of a day level                n=  4256  -0.152R [-0.224, -0.080]  wrong weeks -0.044R
made by a hunt of a week level               n=   932  +0.059R [-0.122, +0.239]  wrong weeks -0.041R
made by a hunt of equal highs or lows        n=   195  +0.416R [-0.032, +0.864]  wrong weeks -0.029R
made by a bounce                             n=  4112  -0.027R [-0.094, +0.039]  wrong weeks -0.033R
made by a break                              n=  1625  -0.077R [-0.164, +0.010]  wrong weeks -0.022R
count 1                                      n=  2095  -0.060R [-0.148, +0.027]  wrong weeks -0.034R
count 2                                      n=  3969  -0.090R [-0.159, -0.022]  wrong weeks -0.037R
count 3                                      n=  2791  -0.063R [-0.146, +0.020]  wrong weeks -0.039R
count 4                                      n=   932  -0.119R [-0.226, -0.012]  wrong weeks -0.036R
count 5                                      n=   205  -0.093R [-0.338, +0.151]  wrong weeks -0.034R
count 6                                      n=    24  insufficient
support and resistance: agrees               n=  5958  -0.045R [-0.104, +0.015]  wrong weeks -0.031R
support and resistance: does not             n=  4058  -0.127R [-0.210, -0.045]  wrong weeks -0.045R
  the difference                                       +0.083R [-0.012, +0.178]  wrong weeks +0.014R
liquidity hunt: agrees                       n=  6126  -0.082R [-0.140, -0.023]  wrong weeks -0.041R
liquidity hunt: does not                     n=  3890  -0.073R [-0.141, -0.004]  wrong weeks -0.030R
  the difference                                       -0.009R [-0.098, +0.080]  wrong weeks -0.011R
liquidity levels: agrees                     n=  5101  -0.056R [-0.119, +0.008]  wrong weeks -0.036R
liquidity levels: does not                   n=  4915  -0.102R [-0.159, -0.044]  wrong weeks -0.038R
  the difference                                       +0.046R [-0.039, +0.131]  wrong weeks +0.002R
BTC and ETH: agrees                          n=  1509  -0.157R [-0.299, -0.014]  wrong weeks -0.040R
BTC and ETH: does not                        n=  8507  -0.064R [-0.109, -0.019]  wrong weeks -0.036R
  the difference                                       -0.092R [-0.243, +0.058]  wrong weeks -0.004R
Fibonacci: agrees                            n=  2535  -0.088R [-0.166, -0.010]  wrong weeks -0.037R
Fibonacci: does not                          n=  7481  -0.075R [-0.126, -0.023]  wrong weeks -0.037R
  the difference                                       -0.014R [-0.110, +0.083]  wrong weeks +0.000R
order block: agrees                          n=  2074  -0.171R [-0.255, -0.086]  wrong weeks -0.043R
order block: does not                        n=  7942  -0.054R [-0.105, -0.003]  wrong weeks -0.035R
  the difference                                       -0.117R [-0.213, -0.020]  wrong weeks -0.008R
counted from the look itself, all logged     n= 14929  -0.051R [-0.096, -0.006]  wrong weeks -0.031R
with twice the fees                          n= 10016  -0.121R [-0.167, -0.074]
without its five best                        n= 10011  -0.083R [-0.127, -0.040]
neighbour: swing of 2 bars                             n=  8126  -0.116R [-0.172, -0.060]
neighbour: swing of 4 bars                             n= 10413  -0.068R [-0.114, -0.023]
neighbour: zones 1/3 ATR wide                          n= 10582  -0.099R [-0.142, -0.057]
neighbour: zones 2/3 ATR wide                          n=  9137  -0.088R [-0.135, -0.041]
neighbour: stops 1/15 and 1/3 ATR past their level     n= 10799  -0.079R [-0.123, -0.035]
neighbour: stops 2/15 and 2/3 ATR past their level     n=  9126  -0.074R [-0.123, -0.026]
neighbour: at most 28 bars                             n= 10214  -0.077R [-0.119, -0.034]
neighbour: at most 56 bars                             n=  9897  -0.080R [-0.126, -0.035]
neighbour: TP1 pays 2/3R or more                       n= 13439  -0.065R [-0.102, -0.028]
neighbour: TP1 pays 4/3R or more                       n=  7356  -0.086R [-0.141, -0.032]
neighbour: starts at bar 2's open, whatever the price  n= 11466  -0.066R [-0.115, -0.018]
neighbour: the stop stays where it was after TP1       n=  9909  -0.083R [-0.129, -0.038]
```
