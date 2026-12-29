#!/usr/bin/env python3
"""Which sources answer from where this runs, and is their last month of 4-hour bars whole? (Task 2 of the overhaul handoff)

    python3 backtest/studies/feed_probe.py [source ...]

For each source and asset: one month of closed bars, read once from the source's public address with no key, put through bars_check.py.
It prints counts and nothing else: no bar is kept, and nothing here chooses a source or says its terms allow showing the data. Binance.US
is here because troid reads it every day (shadow.yml); any other source is added only once its terms have been read and allow it.
"""
from __future__ import annotations

import datetime as dt
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bars_check import BAR, check, when  # noqa: E402

ASSETS = ("BTC", "ETH", "SOL", "HYPE", "ZEC")
MONTH = 180                                                    # 30 days of 4-hour bars


def ask(url, body=None):
    req = urllib.request.Request(url, headers={"User-Agent": "feed-check/1.0", "Accept": "application/json"})
    if body is not None:
        req.data, req.headers["Content-type"] = json.dumps(body).encode(), "application/json"
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


def num(x):
    return None if x is None else float(x)


def binance_us(asset, start, end):
    k = ask(f"https://api.binance.us/api/v3/klines?symbol={asset}USDT&interval=4h&startTime={start * 1000}&endTime={end * 1000 - 1}&limit=1000")
    return [(int(b[0]) // 1000, *map(num, b[1:6])) for b in k]


SOURCES = {
    "Binance.US, spot against USDT": binance_us,
}


def main(names):
    end = int(time.time()) // BAR * BAR                        # the last bar that has closed opens 4 hours before this
    start = end - MONTH * BAR
    print(f"{when(start)} to {when(end)} UTC, {MONTH} bars asked for each asset; read {dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC")
    for name, fetch in SOURCES.items():
        if names and not any(n.lower() in name.lower() for n in names):
            continue
        print(f"\n{name}")
        for asset in ASSETS:
            try:
                r = check(fetch(asset, start, end), start, end)
            except urllib.error.HTTPError as e:
                print(f"  {asset:5} refused: HTTP {e.code} {e.read(160).decode('utf-8', 'replace')!r}")
            except Exception as e:                             # noqa: BLE001  a source that can't be read is an answer too
                print(f"  {asset:5} not read: {type(e).__name__}: {str(e)[:160]}")
            else:
                print(f"  {asset:5} {r['got']} of {r['asked']} bars, {r['missing']} missing, {r['repeated']} repeated, {r['no_trades']} without a trade, "
                      f"{r['flat']} flat, about ${r['traded'] / 30:,.0f} traded a day; " + ("clean" if not r["problems"] else "; ".join(r["problems"][:3])))
            time.sleep(0.5)


if __name__ == "__main__":
    main(sys.argv[1:])
