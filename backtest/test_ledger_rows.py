#!/usr/bin/env python3
"""The rows that another feed's bars gave are shown, marked and left out of every total (ledger_rows.py). About 3 seconds.

  python backtest/test_ledger_rows.py
"""
import csv
import datetime as dt
import json
import re
import sys
import tempfile
from pathlib import Path

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import gen_ledger  # noqa: E402
import gen_tearsheet  # noqa: E402
import i18n  # noqa: E402
import ledger_rows  # noqa: E402

done = {"passed": 0, "failed": 0}


def ok(what, good, got=""):
    done["passed" if good else "failed"] += 1
    if not good:
        print("FAILED:", what, got)


raw = list(csv.DictReader(ledger_rows.JOURNAL.open()))
rows = ledger_rows.read()
out = [r for r in rows if not r["counts"]]
keys = [tuple(r[k] for k in ledger_rows.KEY) for r in raw]
ok("a trade's four fields name one row", len(set(keys)) == len(keys))
ok("every row of the journal is there, in its order, as logged", [{k: v for k, v in r.items() if k != "counts"} for r in rows] == raw)
ok("three rows don't count", [(r["exit_utc"][:16], r["side"], r["r"]) for r in out] == [
    ("2026-10-01T16:00", "long", "-0.0496"), ("2026-11-19T04:00", "short", "0.0932"), ("2026-11-19T16:00", "long", "-0.0597")], out)
ok("each says why", all(len(r["why"]) > 20 for r in csv.DictReader(ledger_rows.OTHER.open())))

d = gen_ledger.ledger_data()
ok("the ledger counts the others", (d["n"], len(d["every"])) == (len(raw) - 3, len(raw)))
ok("so does the tearsheet", len(gen_tearsheet.load()[0]) == len(raw) - 3)

page = gen_ledger.render_ledger(i18n.Strings("en"), ["en"])
table = page[page.index("<h1"):]
shown = [r for r in rows[-40:] if not r["counts"]]
marked = re.findall(r'<tr style="color:var\(--dim\)">.*?</tr>', table, flags=re.S)
ok("the list shows them, dim and marked", len(marked) == len(shown) and all("◇" in m for m in marked), (len(marked), len(shown)))
ok("no other row is marked", table.count("◇</span>") == len(shown))
ok("the list is the last 40 rows of the journal", page.count('<td class="num" style="color:') == min(40, len(raw)))
ok("the note says how many and why", "3 more rows of journal.csv are not counted" in page and "never opened on api.binance.us" in page)
drawn = {(t["side"], t["exit_t"]) for t in json.loads(re.search(r"var TRADES=(\[.*?\]);\n", page).group(1))}
when = lambda r: (1 if r["side"] == "long" else -1, int(dt.datetime.fromisoformat(r["exit_utc"]).timestamp()))  # noqa: E731
ok("the charts are the last 20 trades that count", drawn == {when(r) for r in ledger_rows.counted(rows)[-20:]} and not drawn & {when(r) for r in out})

with tempfile.TemporaryDirectory() as t:
    other = Path(t) / "other.csv"
    other.write_text(ledger_rows.OTHER.read_text() + "2026-12-31T00:00:00+00:00,2026-12-30T00:00:00+00:00,long,pullback,no such row\n")
    try:
        ledger_rows.read(other=other)
        ok("a name the journal doesn't hold stops the build", False)
    except SystemExit as stop:
        ok("a name the journal doesn't hold stops the build", "doesn't hold" in str(stop))
    ok("with no such file every row counts", all(r["counts"] for r in ledger_rows.read(other=Path(t) / "none.csv")))

print(f"RESULT: {done['passed']} passed, {done['failed']} failed")
sys.exit(1 if done["failed"] else 0)
