#!/usr/bin/env python3
"""Which sources answer from where this runs, and is their last month of 4-hour bars whole? (Task 2 of the overhaul handoff)

    python3 backtest/studies/feed_probe.py [source ...]

For each source and asset: one month of closed bars, read once from the source's public address with no key, put through bars_check.py.
It prints counts and nothing else: no bar is kept, and nothing here chooses a source or says its terms allow showing the data. Binance.US
is here because troid reads it every day (shadow.yml); any other source is added only once its terms have been read and allow it.

CryptoStruct gives the last 24 hours free, in 1-minute bars, so its month can't be asked for: the day's minutes are counted instead. The
sources that need a key or an account are asked once without one, only to see whether they answer from here: a refusal for want of a key
is an answer, a time-out or a block isn't.
"""
from __future__ import annotations

import csv
import datetime as dt
import io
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


def cryptostruct_day(asset):
    """The free last 24 hours of 1-minute bars of Binance's perpetual: how many minutes, how many missing or repeated."""
    q = f"https://cryptostruct.com/api/search?q={asset}USDT&venue=binance&class=perp&base={asset}"
    hits = [r for r in ask(q)["results"] if r["code"] == asset + "USDT"]
    if len(hits) != 1:
        return f"{len(hits)} instruments called {asset}USDT"
    i, had = hits[0]["instrument_id"], hits[0]["data"]
    req = urllib.request.Request(f"https://cryptostruct.com/api/analyze/instrument-last-24h-minutes/{i}?format=csv", headers={"User-Agent": "feed-check/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        rows = list(csv.DictReader(line for line in io.TextIOWrapper(r, "utf-8") if not line.startswith("#")))
    at = [int(dt.datetime.fromisoformat(r["time"].replace("Z", "+00:00")).timestamp()) // 60 if not r["time"].isdigit() else int(r["time"]) // (60000 if len(r["time"]) > 11 else 60) for r in rows]
    broken = sum(not 0 < float(r["low"]) <= min(float(r["open"]), float(r["close"])) <= max(float(r["open"]), float(r["close"])) <= float(r["high"]) for r in rows if r["open"])
    span = max(at) - min(at) + 1
    return (f"{hits[0]['exchange']['name']} {hits[0]['type']}, recorded {had['first_day']} to {had['last_day']} ({had['days']} days); free day: {len(rows)} minutes from "
            f"{when(min(at) * 60)} to {when(max(at) * 60)} UTC, {span - len(set(at))} missing, {len(at) - len(set(at))} repeated, {broken} broken, "
            f"about ${sum(float(r['turnover_usd'] or 0) for r in rows):,.0f} traded")


# asked once, with no key: only whether they answer from here
KEYED = {
    "0xArchive, 4-hour candles (a key is needed)": "https://api.0xarchive.io/v1/hyperliquid/candles/BTC?interval=4h",
    "Dwellir, 1-hour candles (a key is needed)": "https://api-hyperliquid-index.n.dwellir.com/v1/candles?market=BTC&interval=1h",
    "Hydromancer Reservoir, its S3 bucket (an AWS account is needed)": "https://hydromancer-reservoir.s3.ap-northeast-1.amazonaws.com/?list-type=2&max-keys=1",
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
    if names:
        return
    print("\nCryptoStruct, Binance's perpetuals, the free last 24 hours in 1-minute bars")
    for asset in ASSETS:
        try:
            print(f"  {asset:5} {cryptostruct_day(asset)}")
        except urllib.error.HTTPError as e:
            print(f"  {asset:5} refused: HTTP {e.code} {e.read(160).decode('utf-8', 'replace')!r}")
        except Exception as e:                                 # noqa: BLE001
            print(f"  {asset:5} not read: {type(e).__name__}: {str(e)[:160]}")
        time.sleep(1)
    print("\nAsked once without a key")
    for name, url in KEYED.items():
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "feed-check/1.0"}), timeout=30) as r:
                print(f"  {name}: HTTP {r.status}, {len(r.read(4096))} bytes or more")
        except urllib.error.HTTPError as e:
            print(f"  {name}: HTTP {e.code} {e.read(200).decode('utf-8', 'replace')!r}")
        except Exception as e:                                 # noqa: BLE001
            print(f"  {name}: no answer: {type(e).__name__}: {str(e)[:160]}")
    # Hydromancer's free copy, which needs no account: which files it has (names and sizes, no data)
    try:
        files = ask("https://huggingface.co/api/datasets/Hydromancer/hyperliquid-reservoir/tree/main?recursive=true&expand=false")
        bars = [f for f in files if "candle" in f["path"] and f["type"] == "file"]
        print(f"  Hydromancer's copy on Hugging Face: {len(files)} entries, {len(bars)} of candles, {sum(f['size'] for f in bars) / 1e9:.2f} GB")
        for f in bars[:3] + bars[-3:]:
            print(f"    {f['path']} {f['size'] / 1e6:.1f} MB")
    except Exception as e:                                     # noqa: BLE001
        print(f"  Hydromancer's copy on Hugging Face: not read: {type(e).__name__}: {str(e)[:200]}")


if __name__ == "__main__":
    main(sys.argv[1:])
