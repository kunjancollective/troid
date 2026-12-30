# First tests for the daily studies

> **Hypothetical performance.** These results are based on simulated or hypothetical performance results that have certain inherent limitations. Unlike the results shown in an actual performance record, these results do not represent actual trading. Also, because these trades have not actually been executed, these results may have under-or over-compensated for the impact, if any, of certain market factors, such as lack of liquidity. Simulated or hypothetical trading programs in general are also subject to the fact that they are designed with the benefit of hindsight. No representation is being made that any account will or is likely to achieve profits or losses similar to these being shown.
>
> troid's own strategy shows no measurable edge. Every row below is MEASURED, but for the last table's last column, which is MODELLED; none is stated as fact.

MEASURED, exploratory, 2026-12-24. Run from the repo root; the rules are fixed at the top of each script. 4h bars, api.binance.us, no volume.

**The "random" rows on this page are not a fair comparison** (found on 2026-12-30; why: the last section). Beside the five setups at named levels
they lost 0.01R to 0.13R more than a fair one does, and a fair one can't settle whether any of the five beats chance. The random rows under the
20-bar hunts ("sweep" below) and the wave counts were drawn the same way and have no fair one yet. Every other row stands. The tests also left out
each trade whose stop was within 0.2% of its entry.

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
