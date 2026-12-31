# troid MCP server

Prop-firm risk and compliance as tools, for any MCP client.

Connect alongside a market-data server (TradingView) and your assistant can size a setup
against the real rule set and check it for disqualification risk, in conversation.

## Tools

| tool | what |
|---|---|
| `check_budget` | Both loss ceilings, which one binds, the crossover equity |
| `size_trade` | Verdict, size, margin, fee share, losses remaining — net of fees |
| `check_compliance` | Tiered hold limit, the margin of every open position together, simultaneous trades, closed trades before a payout, account limits (FAQ; ToU 6.3), bots and purchased signals (ToU 9.1(c), 9.1(g)) — each finding with its section; also states two prohibitions a plan cannot show (copied, mirrored or coordinated trading, and opposite positions on one asset, within one account or across accounts, both ToU 9.1(b)), and names what wasn't given as not checked, except bots and purchased signals, which are taken as not used unless you say so |
| `asset_class` | Which of Bitfunded's three hold limits an asset has (major, minor or tradfi), from its ticker or its name; one troid can't place is "not checked", with the limits it could have |
| `asset_cost` | What an asset costs to trade, from its price and ATR: the stop, the size, the margin, fees as a share of risk, and the ATR multiple that keeps them under 5% |
| `explain_rule` | Rule mechanics with the arithmetic. 20 topics |
| `list_profiles` | Rule sets modelled, with room-before-max-loss for each |

## Install

```bash
python3 -m pip install "mcp[cli]>=1.2,<3"
```

It needs Python 3.10 or later, and runs on mcp 1.x and 2.x (tried on 1.30.0 and 2.4.1, 2026-12-29). Where pip refuses to
change the system's own Python ("externally-managed-environment"), or another server there needs its own version of mcp, give
troid an environment: `python3 -m venv troid-mcp`, then the line above with `troid-mcp/bin/python` in place of `python3`.

Claude Desktop — add to `claude_desktop_config.json`:

```json
{ "mcpServers": { "troid": { "command": "python3",
    "args": ["/absolute/path/to/troid/mcp/server.py"] } } }
```

`command` is the Python the package went into. A client may find another `python3` than your terminal does, so its full path is
safer: `python3 -c "import sys; print(sys.executable)"` prints it. If the server stops at once, its message says why, and what
to do.

## What it will not do

Generate entry signals. Place orders. Touch credentials.

The first is a product decision with a contractual basis: Bitfunded's ToU (8 December 2026,
read 2026-12-28) prohibit trading any account on purchased signals (9.1(g)), or with bots
unless permitted in writing (9.1(c)), so a signal tool could put users in breach of the
agreement they signed. troid evaluates the idea you bring; it does not produce one.

## Verified

`size_trade` reproduces `scripts/risk.py` exactly on its reference cases, including the
one where equity sits below the crossover and the max-drawdown ceiling binds instead of
the daily: quantity 1.62158302, notional 126,275.91, fees 101.17 (21.08% of risk),
losses remaining 4. The exit fee is priced at the stop, fee × (entry + stop), so the loss
at the stop with both fees is the risk to the cent, long or short; losses remaining are
the losses that leave equity above the floor, ceil(budget ÷ risk) − 1 (calculator
audit, 2026-09-29).
