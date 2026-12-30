#!/usr/bin/env python3
"""The ledger's one feed (CLAUDE.md, Feeds): every fetch asks api.binance.us, and a run whose bars name any other feed,
or none, stops before it logs a trade.

  python backtest/test_one_feed.py
Copies the repository's files to a temporary folder and runs them there. No network, and nothing in the repository changes.
"""
from __future__ import annotations

import csv
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
US, COM = "https://api.binance.us", "https://api.binance.com"
fails, n = [], 0


def ok(name, cond, info=""):
    global n
    n += 1
    print(("ok   " if cond else "FAIL ") + name + ("" if cond else f"  {str(info)[:400]}"))
    if not cond:
        fails.append(name)


def run(cwd, *args, **env):
    """A script in its own process, without the caller's BINANCE_HOSTS and TROID_RUN: (stopped, everything it said)."""
    e = {k: v for k, v in os.environ.items() if k not in ("BINANCE_HOSTS", "TROID_RUN")}
    r = subprocess.run([sys.executable, *args], cwd=cwd, env=dict(e, PYTHONDONTWRITEBYTECODE="1", **env), capture_output=True, text=True)
    return r.returncode != 0, r.stdout + r.stderr


def folder():
    """backtest/ as a run finds it, without the web pages: the programs, the config, the journal, the state and the bars."""
    d = Path(tempfile.mkdtemp()) / "backtest"
    (d / "data").mkdir(parents=True)
    for f in ("engine.py", "engine_v2.py", "forward.py", "stitch_bars.py", "fetch_binance.py", "strategy_config.json",
              "journal.csv", "runs.csv", "state.json", "data/btc_4h.csv", "data/live_4h.csv"):
        shutil.copy(HERE / f, d / f)
    return d


def head(path, line):
    """The file with another first line, or with none."""
    rest = path.read_text().split("\n", 1)[1]
    path.write_text((f'"{line}"\n' if line else "") + rest)


# ---- the workflows
fetching = []
for wf in sorted((HERE.parent / ".github" / "workflows").glob("*.yml")):
    for step in re.split(r"(?m)^      - ", wf.read_text())[1:]:
        code = "\n".join(line for line in step.splitlines() if not line.lstrip().startswith("#"))
        if "fetch_binance.py" in code:
            fetching.append((wf.name, re.findall(r"BINANCE_HOSTS\s*[:=]\s*(\S+)", code)))
ok("the ledger's run and the history's fetch both ask for bars", {"shadow.yml", "data.yml"} <= {w for w, _ in fetching}, fetching)
ok("every step that asks for bars pins api.binance.us", all(pins == [US] for _, pins in fetching), fetching)

# ---- the fetch
d = folder()
ask = "import sys, fetch_binance as F; print(F.HOSTS)"
ok("by itself fetch_binance.py asks api.binance.us alone", run(d, "-c", ask) == (False, f"['{US}']\n"), run(d, "-c", ask))
fetch = """import sys, fetch_binance as F
def get(host, params):                    # the exchange's answer: every bar the last run stored but the two filled gaps, then one still forming
    import csv
    rows = [r for r in csv.reader(open("data/live_4h.csv")) if not r[0].startswith("#") and len(set(r[1:5])) > 1]
    rows.append([str(int(float(rows[-1][0])) + F.STEP), *rows[-1][1:]])
    rows = [r for r in rows if int(float(r[0])) * 1000 >= params.get("startTime", 0)][:params["limit"]]
    return [[int(float(r[0])) * 1000, *r[1:5], "0", (int(float(r[0])) + F.STEP) * 1000 - 1] for r in rows]
F.get, F.time.sleep = get, lambda s: None
F.main("BTCUSDT", "2026-01-08T04:00:00", "data/fresh_4h.csv")
"""
stitch = ("stitch_bars.py", "data/btc_4h.csv", "data/fresh_4h.csv", "data/live_4h.csv")
stopped, said = run(d, "-c", fetch)
ok("the fetched file's first line names the host it came from",
   not stopped and f" from {US}," in (d / "data/fresh_4h.csv").open().readline(), said)

# ---- the stitch, on what the fetch wrote
stopped, said = run(d, *stitch)
ok("api.binance.us's bars extend the frozen sample to the file the last run stored, byte for byte",
   not stopped and (d / "data/live_4h.csv").read_bytes() == (HERE / "data/live_4h.csv").read_bytes(), said)
d = folder()
run(d, "-c", fetch, BINANCE_HOSTS=COM)
before = (d / "data/live_4h.csv").read_bytes()
stopped, said = run(d, *stitch)
ok("bars from api.binance.com stop the stitch, it says which file and which host, and it writes nothing",
   stopped and "data/fresh_4h.csv" in said and COM in said and (d / "data/live_4h.csv").read_bytes() == before, said)
ROW = "BTCUSDT 4h from {}, t,o,h,l,c, gaps forward-filled: 0"
BAD = [("no first line of its own", None), ("a first line that names no host", "# BTCUSDT 4h, t,o,h,l,c"),
       ("both feeds in its first line", "# " + ROW.format(f"{US} and {COM}")), ("a look-alike's name", "# " + ROW.format(US + ".example.com")),
       ("another exchange's name", "# " + ROW.format("https://api.kraken.com"))]
for what, line in BAD:
    d = folder()
    run(d, "-c", fetch)
    head(d / "data/fresh_4h.csv", line)
    stopped, said = run(d, *stitch)
    ok(f"so does a fetched file with {what}",
       stopped and "logs nothing" in said and (d / "data/live_4h.csv").read_bytes() == before, said)
d = folder()
run(d, "-c", fetch)
head(d / "data/btc_4h.csv", "# " + ROW.format(COM))
stopped, said = run(d, *stitch)
ok("so does a frozen sample from another feed",
   stopped and "data/btc_4h.csv" in said and (d / "data/live_4h.csv").read_bytes() == before, said)
d = folder()
short = [line for line in (d / "data/btc_4h.csv").read_text().splitlines() if line][:-1]
(d / "data/fresh_4h.csv").write_text("\n".join(short) + "\n")
stopped, said = run(d, *stitch)
stopped2, said2 = run(d, "forward.py", "live_4h.csv")
ok("a fetch with no newer bar still leaves a file the ledger can run on", not stopped and not stopped2, said + said2)

# ---- the journal
LOG = ("journal.csv", "runs.csv", "state.json")
held = lambda d: {f: re.sub(rb'"trades_new_this_run": \d+', b"", (d / f).read_bytes()) for f in LOG}
d = folder()
was = held(d)
stopped, said = run(d, "forward.py", "live_4h.csv")
ok("on the stored bars the ledger logs nothing twice and keeps its state",
   not stopped and "0 new trade(s) journaled" in said and held(d) == was, said)


def forget_last(d):
    """The journal without its newest trade, so that a run has one to log; what every file then holds."""
    lines = (d / "journal.csv").read_text().splitlines(keepends=True)
    (d / "journal.csv").write_text("".join(lines[:-1]))
    return held(d)


d = folder()
was = forget_last(d)
stopped, said = run(d, "forward.py", "live_4h.csv", TROID_RUN="shadow")
logged = lambda d: [(r["exit_utc"], r["side"], r["kind"]) for r in csv.DictReader((d / "journal.csv").open())]
ok("with a trade to log, a run on api.binance.us logs it",
   not stopped and logged(d) == logged(HERE) and held(d)["runs.csv"] != was["runs.csv"], said)
for what, line in [("api.binance.com's name", "# frozen data/btc_4h.csv; then live bars (" + ROW.format(COM) + ")")] + BAD:
    d = folder()
    was = forget_last(d)
    head(d / "data/live_4h.csv", line)
    stopped, said = run(d, "forward.py", "live_4h.csv", TROID_RUN="shadow")
    ok(f"the same run logs nothing at all from a file with {what}", stopped and "live_4h.csv" in said and held(d) == was, said)

# ---- the bars in the repository
stored = {f.name: re.findall(r"https?://[^\s,;()\"]+", f.open().readline()) for f in sorted((HERE / "data").glob("*_4h.csv"))}
ok("every file of bars in the repository names api.binance.us alone", len(stored) >= 2 and all(set(h) == {US} for h in stored.values()),
   {k: v for k, v in stored.items() if set(v) != {US}})

print(f"\n{n - len(fails)} of {n} checks passed" + (f"; FAILED: {fails}" if fails else ""))
sys.exit(1 if fails else 0)
