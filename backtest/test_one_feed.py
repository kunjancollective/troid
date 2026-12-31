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
TMP = tempfile.TemporaryDirectory()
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
    d = Path(tempfile.mkdtemp(dir=TMP.name)) / "backtest"
    (d / "data").mkdir(parents=True)
    for f in ("engine.py", "engine_v2.py", "forward.py", "stitch_bars.py", "fetch_binance.py", "strategy_config.json",
              "journal.csv", "runs.csv", "state.json", "data/btc_4h.csv", "data/live_4h.csv"):
        shutil.copyfile(HERE / f, d / f)
    return d


def head(path, line):
    """The file with another first line, or with none."""
    rest = path.read_text().split("\n", 1)[1]
    path.write_text((f'"{line}"\n' if line else "") + rest)


# ---- the workflows
fetching = []
for wf in sorted((HERE.parent / ".github" / "workflows").glob("*.y*ml")):
    for step in re.split(r"(?m)^      - ", wf.read_text())[1:]:
        code = "\n".join(line for line in step.splitlines() if not line.lstrip().startswith("#"))
        if "fetch_binance.py" in code:
            fetching.append((wf.name, re.findall(r"BINANCE_HOSTS\s*[:=]\s*(\S+)", code)))
ok("the ledger's run and the history's fetch both ask for bars", {"shadow.yml", "data.yml"} <= {w for w, _ in fetching}, fetching)
ok("every step that asks for bars pins api.binance.us", all(pins == [US] for _, pins in fetching), fetching)
job = (HERE.parent / ".github" / "workflows" / "shadow.yml").read_text()
ok("nothing in the ledger's run goes on after a step has failed", not re.search(r"\|\| *(true|:)|set \+e|continue-on-error|(?m:^ +if:)", job))

# ---- the fetch
d = folder()
ask = "import sys, fetch_binance as F; print(F.HOSTS)"
ok("by itself fetch_binance.py asks api.binance.us alone", run(d, "-c", ask) == (False, f"['{US}']\n"), run(d, "-c", ask))
fetch = """import csv, io, json, sys, fetch_binance as F
class Answer(io.BytesIO):
    def geturl(self):                     # where the answer came from: another host if the script names a second one, as after a redirect
        return sys.argv[-1] + "/api/v3/klines"
def urlopen(url, timeout):                # the exchange, asked through any host: only the one the script names first answers
    host, q = url.split("/api/v3/klines?")
    if host != sys.argv[1]:
        raise OSError("451")
    q = dict(p.split("=") for p in q.split("&"))
    old = [r for r in csv.reader(open("data/live_4h.csv")) if not r[0].startswith("#")]
    rows = [r[:] for p, r in zip([[""] * 5] + old, old) if r[1:5] != [p[4]] * 4]      # the bars the last run stored, without the filled gaps
    rows[0][4] = "1.0"                    # a bar of the frozen sample, with another close
    rows.append([str(int(float(rows[-1][0])) + F.STEP), *rows[-1][1:]])                # and one still forming
    ms = lambda r: int(float(r[0])) * 1000
    rows = [r for r in rows if ms(r) >= int(q.get("startTime", 0))][:int(q["limit"])]
    return Answer(json.dumps([[ms(r), *r[1:5], "0", ms(r) + F.STEP * 1000 - 1] for r in rows]).encode())
F.urllib.request.urlopen, F.time.sleep = urlopen, lambda s: None
F.main("BTCUSDT", "2026-01-08T04:00:00", "data/fresh_4h.csv")
"""
stitch = ("stitch_bars.py", "data/btc_4h.csv", "data/fresh_4h.csv", "data/live_4h.csv")
fresh = d / "data/fresh_4h.csv"
for what, hosts in [("api.binance.us refuses, though api.binance.com would answer", (COM,)), ("a redirect brings another host's answer", (US, COM))]:
    stopped, said = run(d, "-c", fetch, *hosts)
    ok(f"the fetch stops and writes no file if {what}", stopped and "no reachable Binance host" in said and not fresh.exists(), said)
stopped, said = run(d, "-c", fetch, US)
ok("the fetched file's first line names the host it came from", not stopped and f" from {US}," in fresh.open().readline(), said)

# ---- the stitch, on what the fetch wrote
stopped, said = run(d, *stitch)
bars = lambda f: re.sub(rb"gaps forward-filled: \d+", b"", (f / "data/live_4h.csv").read_bytes())  # noqa: E731
ok("api.binance.us's bars extend the frozen sample to the file the last run stored, byte for byte; a fetched bar never replaces a frozen one",
   not stopped and bars(d) == bars(HERE), said)
d = folder()
run(d, "-c", fetch, COM, BINANCE_HOSTS=f"{US},{COM}")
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
    run(d, "-c", fetch, US)
    head(d / "data/fresh_4h.csv", line)
    stopped, said = run(d, *stitch)
    ok(f"so does a fetched file with {what}",
       stopped and "logs nothing" in said and (d / "data/live_4h.csv").read_bytes() == before, said)
d = folder()
run(d, "-c", fetch, US)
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


def forget(d, k=5):
    """The journal without its k newest trades, so that a run has some to log; what every file then holds. More than one, because the
    newest may be a trade that a run on api.binance.com logged before 2026-12-31, and no run on api.binance.us gives that one again."""
    lines = (d / "journal.csv").read_text().splitlines(keepends=True)
    (d / "journal.csv").write_text("".join(lines[:-k]))
    return held(d)


d = folder()
was = forget(d)
stopped, said = run(d, "forward.py", "live_4h.csv", TROID_RUN="shadow")
logged = lambda d: [(r["exit_utc"], r["side"], r["kind"]) for r in csv.DictReader((d / "journal.csv").open())]
old, new = logged(HERE), logged(d)
kept, back = new[:len(old) - 5], new[len(old) - 5:]
ok("with trades to log, a run on api.binance.us logs them",
   not stopped and kept == old[:-5] and back and set(back) <= set(old[-5:]) and held(d)["runs.csv"] != was["runs.csv"], said)
for what, line in [("api.binance.com's name", "# frozen data/btc_4h.csv; then live bars (" + ROW.format(COM) + ")")] + BAD:
    d = folder()
    was = forget(d)
    head(d / "data/live_4h.csv", line)
    stopped, said = run(d, "forward.py", "live_4h.csv", **(dict(TROID_RUN="shadow") if line else {}))      # with no first line: a run by hand
    ok(f"the same run logs nothing at all from a file with {what}", stopped and "live_4h.csv" in said and held(d) == was, said)

# ---- the bars in the repository
stored = {f.name: re.findall(r"https?://[^\s,;()\"]+", f.open().readline()) for f in sorted((HERE / "data").glob("*_4h.csv"))}
ok("every file of bars in the repository names api.binance.us alone", len(stored) >= 2 and all(set(h) == {US} for h in stored.values()),
   {k: v for k, v in stored.items() if set(v) != {US}})

print(f"\n{n - len(fails)} of {n} checks passed" + (f"; FAILED: {fails}" if fails else ""))
sys.exit(1 if fails else 0)
