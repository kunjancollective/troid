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
from volume_compare import compare, said  # noqa: E402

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
    hits = [r for r in ask(f"https://cryptostruct.com/api/search?q={asset}USDT&class=perp")["results"] if (r["exchange"]["code"], r["code"]) == ("binance_swap", asset + "USDT")]
    if len(hits) != 1:
        return f"{len(hits)} instruments called {asset}USDT"
    i, had = hits[0]["instrument_id"], hits[0]["data"]
    req = urllib.request.Request(f"https://cryptostruct.com/api/analyze/instrument-last-24h-minutes/{i}?format=csv", headers={"User-Agent": "feed-check/1.0"})
    with urllib.request.urlopen(req, timeout=60) as r:
        rows = list(csv.DictReader(line for line in io.TextIOWrapper(r, "utf-8") if not line.startswith("#")))
    at = [int(dt.datetime.fromisoformat(r["time"].replace("Z", "+00:00")).timestamp()) // 60 if not r["time"].isdigit() else int(r["time"]) // (60000 if len(r["time"]) > 11 else 60) for r in rows]
    v = [tuple(float(r[k]) for k in ("open", "high", "low", "close")) for r in rows if r["open"]]
    off = {"open above the high": sum(o > h for o, h, l, c in v), "open under the low": sum(o < l for o, h, l, c in v), "close above the high": sum(c > h for o, h, l, c in v),
           "close under the low": sum(c < l for o, h, l, c in v), "open is not the last close": sum(b[0] != a[3] for a, b in zip(v, v[1:]))}
    span = max(at) - min(at) + 1
    return (f"{hits[0]['exchange']['name']} {hits[0]['type']}, recorded {had['first_day']} to {had['last_day']} ({had['days']} days); free day: {len(rows)} minutes from "
            f"{when(min(at) * 60)} to {when(max(at) * 60)} UTC, {span - len(set(at))} missing, {len(at) - len(set(at))} repeated, {off}, "
            f"about ${sum(float(r['turnover_usd'] or 0) for r in rows):,.0f} traded")


def reservoir():
    """Hydromancer's free copy on Hugging Face (CC BY 4.0, no key): how fresh it is, and its last 30 days of 1-minute bars added up to 4 hours.
    A minute in which nothing traded has no row, so a quiet minute isn't a gap: the longest stretch without a row is named instead."""
    import tempfile
    import pyarrow as pa
    import pyarrow.compute as pc
    import pyarrow.parquet as pq
    repo, base = "Hydromancer/hyperliquid-reservoir", "https://huggingface.co"
    files = sorted(f["path"] for f in ask(f"{base}/api/datasets/{repo}/tree/main/candles_1m") if f["type"] == "file")
    print(f"\nHydromancer Reservoir's copy on Hugging Face: {len(files)} days of 1-minute bars, {files[0]} to {files[-1]}")
    added = {}
    for f in ask(f"{base}/api/datasets/{repo}/paths-info/main", {"paths": files[-60:], "expand": True}):
        added.setdefault(f["lastCommit"]["date"][:16], []).append(f["path"][-18:-8])
    for when_added, had in sorted(added.items()):
        print(f"  added {when_added} UTC: {len(had)} days, {min(had)} to {max(had)}")
    day, clock = lambda f: dt.date.fromisoformat(f[-18:-8]), "minute"      # noqa: E731
    files = files[-30:]
    start, end = (int(dt.datetime.combine(d, dt.time(), dt.timezone.utc).timestamp()) for d in (day(files[0]), day(files[-1]) + dt.timedelta(1)))
    rows, five = {a: [] for a in ASSETS}, lambda table: pc.is_in(table["coin"], value_set=pa.array(ASSETS))      # noqa: E731
    for f in files:
        with tempfile.NamedTemporaryFile(suffix=".parquet") as t:
            with urllib.request.urlopen(urllib.request.Request(f"{base}/datasets/{repo}/resolve/main/{f}", headers={"User-Agent": "feed-check/1.0"}), timeout=120) as r:
                t.write(r.read())
            t.flush()
            table = pq.read_table(t.name)
        if f == files[0]:
            print("  columns:", ", ".join(f"{c.name} {c.type}" for c in table.schema))
        if "dex" in table.column_names:
            if f == files[0]:
                print("  venues of the five:", sorted(set(table.filter(five(table))["dex"].to_pylist()), key=str))
        for b in table.filter(five(table)).to_pylist():
            rows[b["coin"]].append((int(b[clock].timestamp()), *(num(b[k]) for k in ("open", "high", "low", "close", "volume"))))
    volume = {}
    for a, r in rows.items():
        if not r:
            print(f"  {a:5} no rows")
            continue
        r.sort()
        at, by = [x[0] for x in r], {}
        for x in r:
            by.setdefault(x[0] - x[0] % BAR, []).append(x)
        bars = [(t, g[0][1], max(x[2] for x in g), min(x[3] for x in g), g[-1][4], sum(x[5] for x in g)) for t, g in sorted(by.items())]
        volume[a] = {b[0]: b[5] for b in bars}
        c = check(bars, start, end)
        gap, after = max((b - a, a) for a, b in zip(at, at[1:]))
        print(f"  {a:5} {c['got']} of {c['asked']} 4-hour bars, {c['missing']} missing, {len(at) - len(set(at))} repeated minutes, {len(set(at))} of {(end - start) // 60} minutes have a trade, "
              f"longest stretch without one {gap // 60 - 1} min after {when(after)}, {c['flat']} flat, about ${c['traded'] / 30:,.0f} traded a day; " + ("; ".join(c["problems"][:3]) or ("clean" if len(at) == len(set(at)) else "minutes repeated")))
    print(f"\nThe two volume levels on Binance.US's prices, {when(start)} to {when(end)} UTC: drawn with its own volume, and with Hyperliquid's")
    for a, v in volume.items():
        bars = binance_us(a, start, end)
        c = check(bars, start, end)
        if c["problems"]:
            print(f"  {a:5} not compared: {'; '.join(c['problems'][:3])}")
            continue
        for kind, drawn in compare(bars, v).items():
            print(f"  {a:5} {kind:16} {said(drawn)}")
        time.sleep(0.5)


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
    try:
        reservoir()
    except Exception as e:                                     # noqa: BLE001
        print(f"  not read: {type(e).__name__}: {str(e)[:300]}")


if __name__ == "__main__":
    main(sys.argv[1:])
