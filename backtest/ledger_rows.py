#!/usr/bin/env python3
"""The journal's rows, and which of them count.

journal.csv keeps every row it was ever given. Two runs, on 13 October and 24 November 2026, read api.binance.com's bars instead of
api.binance.us's and logged three trades that the ledger's own feed never gave. other_feed.csv names them, each with why. The ledger page
shows them marked; its totals and the tearsheet leave them out. Nothing is added to that file without the owner's word. A run on
any other feed now stops before it logs (stitch_bars.py, forward.py).
"""
import csv
from pathlib import Path

HERE = Path(__file__).parent
JOURNAL, OTHER = HERE / "journal.csv", HERE / "other_feed.csv"
KEY = ("logged_utc", "exit_utc", "side", "kind")


def read(journal=JOURNAL, other=OTHER):
    """Every row of the journal, in its order, each with "counts": False if other_feed.csv names it. Every row it names must be there,
    and without its names nothing is built: the three rows would count again, and no page would say so."""
    rows = list(csv.DictReader(journal.open())) if journal.exists() else []
    named = {tuple(r[k] for k in KEY) for r in csv.DictReader(other.open())} if other.exists() else set()
    if not named:
        raise SystemExit(f"{other.name} names no row: the ledger would count the rows it leaves out")
    lost = named - {tuple(r[k] for k in KEY) for r in rows}
    if lost:
        raise SystemExit(f"{other.name} names rows the journal doesn't hold: {sorted(lost)}")
    return [dict(r, counts=tuple(r[k] for k in KEY) not in named) for r in rows]


def counted(rows):
    return [r for r in rows if r["counts"]]
