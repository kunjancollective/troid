#!/usr/bin/env python3
"""troid MCP server — prop-firm risk and compliance as tools.

Connect alongside a market-data server (TradingView) and your AI can size a setup
against the real rule set and check it for disqualification risk, in conversation.

  python3 -m pip install "mcp[cli]>=1.2,<3"     # 1.x and 2.x both work; Python 3.10 or later
  python3 server.py                             # stdio

Design constraints, deliberate:
  - No tool places, modifies or closes an order. Ever.
  - No tool generates an entry signal. troid evaluates ideas, it doesn't produce them.
    Bitfunded ToU 9.1 prohibits purchased signals, bots and copied trading,
    so a signal tool would put users in breach of the agreement they signed.
  - No credential handling. Account state is passed in as numbers by the caller.
  - Arithmetic is shared with scripts/risk.py. Do not fork it; import it.
"""
from __future__ import annotations
import functools, sys, math, json
from decimal import Context, Decimal, ROUND_HALF_UP
from pathlib import Path
import re, unicodedata

NEEDS = "mcp[cli]>=1.2,<3"                  # as mcp/README.md gives it


def _cannot_start(e2, e1):
    """Why this Python can't load the package, and what to do about it. The commands are this Python's own: a bare "pip" is often
    another one's. Until 2026-12-29 it said "pip install 'mcp[cli]'", whatever was wrong, to people who had just done that."""
    from importlib.metadata import PackageNotFoundError, version
    python = sys.executable                         # quotes only where the path needs them: PowerShell takes a line that starts with one as text
    install = (python if re.fullmatch(r"[\w.:/\\+@-]+", python) else f'"{python}"') + " -m pip install"
    if sys.version_info < (3, 10):
        return (f"troid's MCP server needs the mcp package, which needs Python 3.10 or later, and it was started with Python "
                f"{sys.version_info[0]}.{sys.version_info[1]} ({python}). Install the package in a newer Python, and put that one's full path "
                f"in your client's \"command\": mcp/README.md shows how.")
    try:
        have = version("mcp")
    except PackageNotFoundError:
        return (f"troid's MCP server needs the mcp package, and the Python it was started with ({python}) doesn't have it. Install it there:\n"
                f"  {install} \"{NEEDS}\"\nOr put the full path of a Python that has it in your client's \"command\".")
    why = e1 if getattr(e2, "name", None) == "mcp.server.mcpserver" else e2       # no 2.x here: what 1.x said is the reason
    why = f": {why}" if str(have).split(".")[0] in ("1", "2") else ""             # another version may still carry 2.x's "pin mcp<2"
    found = getattr(sys.modules.get("mcp"), "__file__", None)                     # a folder or a file of one's own named mcp comes first
    return (f"mcp {have} is installed in {python}, and troid's MCP server can't use it{why}{f' (loaded from {found})' if found else ''}. "
            f"It needs mcp 1.2 or later, below 3. This puts the newest of those in its place:\n  {install} --force-reinstall \"{NEEDS}\"")


try:
    from mcp.server.mcpserver import MCPServer                   # mcp 2.x
    from mcp.server.mcpserver.exceptions import ToolError
except ImportError as _e2:
    try:
        from mcp.server.fastmcp import FastMCP as MCPServer      # mcp 1.x: the same class under its first name
        ToolError = RuntimeError                                 # 1.x tells the client any error's words
    except ImportError as _e1:
        sys.exit(_cannot_start(_e2, _e1))


class Server(MCPServer):
    """A call that fails says why, whichever mcp is installed: from 2.1 on it tells the client the words of its own ToolError and of
    no other error, so a division by zero reads "Error executing tool size_trade" and nothing more."""

    def tool(self, *args, **kwargs):
        add = super().tool(*args, **kwargs)

        def register(fn):
            @functools.wraps(fn)
            def call(*a, **k):
                try:
                    return fn(*a, **k)
                except Exception as e:
                    raise ToolError(str(e)) from e
            add(call)
            return fn
        return register


mcp = Server("troid")

# Rule sets. Percentages, so they hold for every account size the firm offers.
PROFILES = {
    "1step":    {"name": "Bitfunded 1-Step",       "daily": 4.0, "maxloss": 6.0,
                 "target": 10.0, "min_days": 0},
    "2step_s1": {"name": "Bitfunded 2-Step Stage 1","daily": 5.0, "maxloss": 10.0,
                 "target": 8.0,  "min_days": 0},
    "2step_s2": {"name": "Bitfunded 2-Step Stage 2","daily": 5.0, "maxloss": 8.0,
                 "target": 5.0,  "min_days": 0},
    # Flex is on Bitfunded's home page alone (Challenge Plans, read 2026-12-29): the Terms, the FAQ and the help centre don't
    # name it. No document gives its profit split, whether its fee is refunded or which margin steps apply.
    "flex_s1":  {"name": "Bitfunded Flex Stage 1", "daily": 4.0, "maxloss": 4.0,
                 "target": 4.0,  "min_days": 0,
                 "_note": "Daily and max are the SAME size, in both stages and once funded. Crossover is the "
                          "starting balance: both ceilings bind from the first dollar lost, as on the Express."},
    "flex_s2":  {"name": "Bitfunded Flex Stage 2", "daily": 4.0, "maxloss": 4.0,
                 "target": 8.0,  "min_days": 0},
    # Trader Stage (funded) limits by path: help centre, Challenge & Trader Stage (read 2026-09-23 via the
    # owner's research session). 80% split and 1:5 leverage on each; what disqualifies: explain_rule, funded_stage.
    "trader_1step":   {"name": "Bitfunded Trader Stage after the 1-Step", "daily": 4.0, "maxloss": 6.0,
                       "target": 0.0, "min_days": 0},
    "trader_express": {"name": "Bitfunded Trader Stage after the Express", "daily": 3.0, "maxloss": 3.0,
                       "target": 0.0, "min_days": 0},
    "trader_2step":   {"name": "Bitfunded Trader Stage after the 2-Step", "daily": 5.0, "maxloss": 8.0,
                       "target": 0.0, "min_days": 0},
    "trader_flex":    {"name": "Bitfunded Trader Stage after Flex", "daily": 4.0, "maxloss": 4.0,
                       "target": 0.0, "min_days": 0},       # its limits are the home page's too; no split stated
    "instant":  {"name": "Bitfunded Instant Funding", "daily": 3.0, "maxloss": 6.0,
                 "target": 0.0,  "min_days": 0,
                 "_note": "Confirmed from Bitfunded blog 2026-08-28: 3% daily, 6% static, no target, "
                          "60% split. RTP: 55% concentration ladder start, 3 closed trades min."},
    "express":  {"name": "Bitfunded 1-Step Express", "daily": 3.0, "maxloss": 3.0,
                 "target": 9.0,  "min_days": 0,
                 "_note": "Daily and max are the SAME size. Crossover is the starting balance: "
                          "both ceilings bind from the first dollar lost. Target 9% per the help "
                          "centre (Challenge & Trader Stage) and the FAQ; the 28 Aug 2026 blog "
                          "says 3%; the Terms name the Express and set no target."},
}
# Bitfunded's rules in a sentence, word for word firms.json's (this server runs without the repo's data files;
# web/test_fee_parity.js holds the two together). Terms of 8 December 2026, FAQ and help centre, read on the days below.
FIRM_RULES = {
    "concentration_limit":
        "All open positions count together: their combined exposure must stay below 65% of the account's "
        "available margin on a 2-Step or 1-Step, and below 55% on Instant Funding. From there the firm lists "
        "payout penalties, in steps from 50% to 70%. The majority of the margin in a single trade, fees "
        "included, is one of its examples of excessive concentration.",
    "payout_review":
        "Bitfunded reviews the trading before it grants a Trader Stage account, which it can refuse over a "
        "breach, and before it pays a payout (Terms 10.1, 10.2). A withdrawal marked \"Approved\" still goes "
        "to a final review before it is paid (help centre, How to withdraw?). During a review Bitfunded may "
        "ask for explanations or documents, and not answering in full and in time can count as a breach (Terms "
        "10.4). Repeated trading without a stop loss or take profit may be classed as excessive risk-taking "
        "(Restricted Trading Practices s.5). A restricted practice found at a payout review brings a 50% "
        "penalty on the profit the trader could withdraw, and the margin penalties can apply as well; repeated "
        "violations can bring further limits on the account or its payouts (Restricted Trading Practices s.8). "
        "A payout or fee refund paid because of fraud, a breach of section 5 of the Terms or a restricted "
        "practice must be repaid within 14 days of a written demand, and Bitfunded may take it from what it "
        "still owes (Terms 10.3). A review decision can be appealed once, in writing, within 7 days of being "
        "told of it (Terms 10.5).",
    "trader_stage_rule":
        "Breaching the daily or the maximum loss limit, floating losses included, disqualifies the account "
        "automatically, and a new challenge is required. For any other breach of its Terms or Rules, Bitfunded "
        "may disqualify the account or act in proportion: a warning, a payout penalty, trades left out, or a "
        "payout reduced, withheld or cancelled. A serious or repeated breach can close every account of the "
        "trader and of any linked person, with a permanent ban (Terms 10.2). Any breach of section 5 of the "
        "Terms counts as one: a second profile; sharing, selling or transferring an account; trading one that "
        "isn't yours; buying one for someone else, or having someone buy yours; sharing a device, IP address, "
        "payment method or wallet with another trader to operate accounts; giving false details. A chargeback "
        "can also close every account, unless Bitfunded was first given 15 days to resolve it, and either the "
        "payment wasn't authorised or the account never arrived (section 13). Bitfunded can also end an "
        "account without a breach: at once for legal, security or payment-partner reasons; or, for any other "
        "reason, on notice, paying what is already validly earned and refunding the fee of a challenge not yet "
        "used (Terms 23.2). A disqualified account can't be reinstated, and a payout or fee refund not yet "
        "paid is forfeited.",
    "payouts_note":
        "2-Step, 1-Step and Express: up to 2 per 30 days on one challenge and 5 across challenges; one a month "
        "after 10 in total. Instant: one a month from the start (FAQ; the help centre's 2 per 30 days doesn't "
        "except Instant, so this is the stricter); the first at any time with no minimum profit, 5% profit "
        "required from the second payout onward. Flex: at most 2 per 30 days on one challenge and 5 across "
        "challenges; one a month after 10 in total (the help centre's limits name no product, so troid applies "
        "them to Flex). Every payout but Instant's first waits for the Profit-Sharing "
        "Day: by default 30 days after the first trade, then 30 days after each withdrawal; the trader can set "
        "it from 2 to 60 days, and move it up to three times in any 30 days. All open trades are closed that "
        "day, and it moves 7 days later if the account is at a loss. Each payout also needs closed trades in "
        "its period, 2, or 3 on Instant, each open at least 10 minutes (Restricted Trading Practices s.4). Any "
        "identity check asked for must be complete, and a payout goes only to a wallet in the trader's own "
        "name (Terms 14.1, 14.4). The account's balance is adjusted after each payout (Terms 14.5).",
    "kyc":
        "Bitfunded may ask at any time for proof of identity, address, age, source of funds and any wallet or "
        "payment method. It doesn't have to pay a payout or a fee refund until that is completed to its "
        "satisfaction, and may refuse if it isn't completed within 30 days of the request. The help centre "
        "requires it once cumulative profit reaches $10,000, before any further withdrawal.",
    "earlier_challenges":
        "For a challenge bought before the Terms of 8 December 2026: a change to a product's price or "
        "parameters doesn't affect one already bought (Terms 11.3), except where legal, regulatory, security "
        "or integrity reasons require it (Terms 6.3), and targets, loss limits, leverage, instruments, profit "
        "split and other parameters follow the Rules at the time of purchase (Terms 6.2). An amendment to the "
        "Terms or the Rules takes effect when published or on the date it states; using the service after "
        "that counts as accepting it, and payouts already completed aren't affected (Terms 25.1, 25.2). The "
        "Terms don't say whether the restricted practices, payout limits and identity checks count as "
        "parameters fixed at purchase: ask Bitfunded in writing, and until it answers follow whichever rule "
        "is stricter, the older or the current. The older Terms were stricter in at least four places: a "
        "minimum of 5 trading days, on the 1-Step and on each stage of the 2-Step; no change of strategy "
        "between the evaluation and the funded account; no marketed strategy, or one from someone else, to "
        "pass an evaluation; and one active account per challenge level (an account size) without written "
        "consent. Ask Bitfunded about the fee refund too. The older Terms promised the whole fee back on every "
        "challenge level they listed, once the trader completed it and reached the first profit split day; they "
        "named neither the Express nor Instant, and the help centre and the FAQ gave the refund on the 2-Step "
        "only. The current Terms pay it on the 2-Step only, with the third successful payout (Terms 12.2), "
        "prevail over any earlier version of the Refund and Cancellation Policy (Terms 12.3) and are, with the "
        "Rules and two policies, the entire agreement (Terms 28.1). Until Bitfunded answers, don't count on a "
        "refund outside the 2-Step.",
    "prohibited_strategies":
        "more than one profile, or a shared account; hedging, including opposite positions on the same asset, "
        "in one account or across accounts; coordinated, copied or mirrored trading, between accounts, "
        "between traders or with any third-party account; bots, scripts, API automation or any other "
        "automated trading tool, unless permitted in writing; exploiting pricing errors, delayed or "
        "off-market prices, latency, malfunctions or any other system weakness; high-frequency trading, "
        "tick-scalping, arbitrage, or any strategy aimed at exploiting the simulation rather than at genuine "
        "trading; purchased signals, "
        "third-party account management, pass-my-challenge services or anyone else trading the account; "
        "non-public information, front-running or market manipulation; going past the limits on margin, "
        "holding time or open positions, or closing fewer trades in a payout period than the Rules require "
        "(2, or 3 on Instant, each open at least 10 minutes); and any other conduct Bitfunded reasonably "
        "considers abusive, against genuine trading or the spirit of the Rules, or harmful to it or to other "
        "traders",
}
# The documents behind them, as firms.json's provenance names them, and the rules each topic states. All were read on RULES_READ;
# READ_ON gives every day for a rule read on others too (the Terms before 8 December 2026; the payout limits, again for Flex).
RULES_READ = "2026-12-28"
READ_ON = {"earlier_challenges": "2026-09-21, 2026-09-23, 2026-10-18 and 2026-12-28", "payouts_note": "2026-12-28 and 2026-12-30"}
RULE_SOURCES = {
    "concentration_limit": "Bitfunded help centre — Restricted Trading Practices s.2, s.3",
    "payout_review": "Bitfunded help centre — Restricted Trading Practices s.5, s.8, How to withdraw?; Terms of Use 10.1, 10.2, 10.3, 10.4, 10.5",
    "trader_stage_rule": "Bitfunded help centre — Challenge & Trader Stage; Terms of Use 7.3, 10.2, 23.2, sections 5 and 13",
    "payouts_note": "Bitfunded FAQ; help centre — How to withdraw?, Restricted Trading Practices s.4; Terms of Use 14.1, 14.4, 14.5",
    "kyc": "Bitfunded help centre — How to withdraw?; Terms of Use 5.4",
    "earlier_challenges": "Bitfunded Terms of Use 6.2, 6.3, 11.3, 12.2, 12.3, 25.1, 25.2, 28.1; its Terms before 8 December 2026; "
                          "help centre — Challenge & Trader Stage; FAQ",
    "prohibited_strategies": "Bitfunded Terms of Use 9.1; help centre — Restricted Trading Practices s.4",
    # topics whose text is troid's own, not a sentence of firms.json
    "accounts": "Bitfunded Terms of Use 4.4, 5.1, 6.3, section 5; help centre — Restricted Trading Practices s.7; FAQ",
    "hold_limit": "Bitfunded help centre — Restricted Trading Practices s.1, s.8; Terms of Use 9.1, 10.2; FAQ",
    "marketed_strategies": "Bitfunded Terms of Use 9.1",
    "opposite_positions": "Bitfunded Terms of Use 9.1",
}
TOPIC_RULES = {"funded_stage": ("trader_stage_rule", "payout_review"), "concentration": ("concentration_limit",),
               "payouts": ("payouts_note", "payout_review"), "kyc": ("kyc",), "earlier_challenges": ("earlier_challenges",),
               "restricted_practices": ("prohibited_strategies",), "accounts": ("accounts",), "hold_limit": ("hold_limit",),
               "marketed_strategies": ("marketed_strategies",), "opposite_positions": ("opposite_positions",)}
FEE_PER_SIDE = 0.0004        # 0.04% on notional, each side
MAX_LEVERAGE = 5.0
MAX_OPEN_TRADES = 5          # Restricted Trading Practices s.3
MAJORS = ("BTC", "ETH", "BNB", "XRP", "SOL", "TRX", "HYPE", "ZEC", "DOGE", "ADA")
HOLD_DAYS = {"major": 10, "minor": 7, "tradfi": 5}      # RTP s.1, tiered by asset class
# RTP s.2: margin% threshold -> payout penalty %, the margin of every open position together (RTP s.3)
PENALTY_LADDER = [(65,50),(75,60),(90,65),(96,70)]
PENALTY_LADDER_IF = [(55,50),(65,55),(75,60),(90,65),(96,70)]   # Instant Funding
MIN_CLOSED_TRADES = {"default": 2, "instant": 3}         # RTP s.4, per stage, each open >= 10 min
MMR = 0.005                  # maintenance margin rate; Bitfunded's exact figure unconfirmed
BUDGET_CAP_PCT = 35.0        # troid default: cap a trade at this share of remaining budget

# What an asset is, however its name is written, for the hold limit (help centre, Restricted Trading Practices s.1): one of the
# ten coins the page names, any other crypto, or a traditional pair, of which it names XAU, XAG and TSLA. The other names below
# are troid's reading of what a name is, never a list of what the firm offers. A coin that has a listed company's ticker is read as
# the coin (DASH, LTC, STX), but a ticker crypto venues use for both (SPX, META) and a commodity's that is a coin's too (GAS, CORN)
# are on no list, and gold in a token is neither a coin nor gold until the firm says which (UNSURE). What isn't on one, once its
# venue, quote, contract and multiplier are off, isn't placed: None, and never a limit by a guess. web/api/troid.js has the same lists and takes
# the same steps (web/test_fee_parity.js).
MAJOR_NAMES = "XBT BITCOIN ETHER ETHEREUM BINANCECOIN RIPPLE SOLANA TRON HYPERLIQUID ZCASH DOGECOIN CARDANO".split()
OTHER_CRYPTO = ("0G 1000SATS 1INCH AAVE ACE ACH AERO AERODROMEFINANCE AEVO AGIX AGLD AI16Z AIOZ AIXBT AKT ALCH ALCX ALGO ALGORAND "
                "ALICE ANIME ANKR APE APECOIN API3 APT APTOS AR ARB ARBITRUM ARKM ARTIFICIALSUPERINTELLIGENCEALLIANCE ARWEAVE "
                "ASTER ASTR ATH ATOM AUCTION AUDIO AVALANCHE AVAX AVNT AXIEINFINITY AXL AXS BABY BABYDOGE BAL BANANA BAND BAT BCH "
                "BEAM BEAMX BERA BERACHAIN BGB BICO BIGTIME BINANCELIFE BIO BITCOINCASH BITCOINGOLD BITCOINSV BITTENSOR BLUAI "
                "BLUR BLZ BNSOL BNT BOME BONK BRETT BSV BTCB BTG BTT BTTC C98 CAKE CANTONNETWORK CARV CATI CBBTC CBETH CELESTIA "
                "CELO CELR CETUS CFX CGPT CHAINLINK CHILIZ CHILLGUY CHR CHZ CKB COAI COMP COOKIE COSMOS COSMOSHUB COTI COW CPOOL "
                "CRO CRONOS CRV CSPR CTK CTSI CUDOS CURVEDAO CVC CYBER DASH DCR DECENTRALAND DECRED DEEP DEGEN DENT DEXE DGB "
                "DIGIBYTE DIMO DODO DOGECHAIN DOGS DOGWIFHAT DOLO DOOD DOT DRIFT DUSK DYDX DYM EDU EGLD EIGEN EIGENLAYER ELF ENA "
                "ENJ ENS ENSO EOS ETC ETHENA ETHEREUMCLASSIC ETHERFI ETHFI ETHW EUL EZETH FANTOM FARTCOIN FET FETCHAI FIL "
                "FILECOIN FIRO FLOCK FLOKI FLOW FLR FLUID FLUX FORM FORTH FRAXSHARE FRAXSHARES FRXETH FTM FTT FWOG FXS GALA GEOD "
                "GHST GLM GLMR GMT GMX GNO GOAT GRASS GRIFFAIN GRT GTC HAEDAL HBAR HEDERA HFT HMSTR HNT HOOK HORIZEN HOT HTX HUMA "
                "HYPER HYPERLANE ICP ICX ID IDEX ILV IMMUTABLE IMX INIT INJ INJECTIVE INTERNETCOMPUTER IO IOST IOTA IOTX IP JASMY "
                "JELLYJELLY JITO JITOSOL JOE JST JTO JUP JUPITER JUPSOL KAIA KAITO KAS KASPA KAVA KBONK KCS KDA KDOGS KEETA "
                "KERNEL KFLOKI KITE KLAY KLUNC KMNO KNC KNEIRO KPEPE KSHIB KSM KTA KUCOINSHARES KUJI LAUNCHCOIN LAYER LAYERZERO "
                "LBTC LDO LEO LIDO LIDODAO LIDOSTAKEDETHER LINEA LINK LISTA LITECOIN LPT LQTY LRC LSK LTC LUMIA LUNA LUNA2 LUNC "
                "MAGIC MAGICEDEN MAKER MAKERDAO MANA MANTA MANTLE MASK MATIC MAVIA MBOX ME MELANIA MERL METIS MEW MICHI MINA MKR "
                "MNT MOCA MOG MON MONAD MONERO MOODENG MORPHO MOVE MOVR MSOL MTL MUBARAK MYRO MYX NEAR NEIRO NEO NEWT NEXO NFP "
                "NIL NKN NMR NOT NOTCOIN NTRN NXPC OBOL OCEAN OFFICIALTRUMP OKB OM OMNI ONDO ONDOFINANCE ONE ONG ONT ONYXCOIN OP "
                "OPTIMISM ORCA ORDI OSMO OXT PANCAKESWAP PARTI PEAQ PENDLE PENGU PEOPLE PEPE PEPECOIN PHA PHB PIEVERSE PINETWORK "
                "PIPPIN PIXEL PLUME PNUT POL POLKADOT POLYGON POLYX PONKE POPCAT PORTAL POWR PROVE PUDGYPENGUINS PUFFER PUMP "
                "PUNDIX PUPS PYTH QNT QTUM QUICK RAVENCOIN RAY RAYDIUM RED RENDER RESOLV RETH REZ RIF RLC RNDR ROCKETPOOL RON "
                "RONIN ROSE RPL RSETH RSR RUNE RVN SAFE SAGA SAHARA SAMO SAND SAPIEN SC SCR SCRT SEI SFP SFRXETH SHIB SHIB1000 "
                "SHIBA SHIBAINU SIACOIN SIGN SKL SKY SLERF SLP SNEK SNX SOLV SOMI SONIC SOPH SPELL SPK SPX6900 SQD SSV STACKS "
                "STAKEDETHER STARKNET STEEM STELLAR STELLARLUMENS STETH STG STORJ STRAX STRK STX SUI SUN SUPER SUSHI SUSHISWAP "
                "SWARMS SWELL SXP SYN SYNTHETIX SYRUP SYS TAIKO TAO TERRACLASSIC TEZOS TFUEL THEGRAPH THESANDBOX THETA "
                "THORCHAIN TIA TLM TNSR TON TONCOIN TOSHI TOWNS TRAC TRB TRUMP TST TURBO TWT UMA UNI UNISWAP USDC USDCOIN USELESS "
                "USTC USUAL UXLINK VANA VANRY VAULTA VECHAIN VELODROME VET VIC VINE VIRTUAL VIRTUALS VTHO VVV WAL WAVES WAXP "
                "WBETH WBT WBTC WCT WEETH WIF WLD WLFI WOO WORLDCOIN WORLDLIBERTYFINANCIAL WORMHOLE WRAPPEDBITCOIN WSTETH X2Y2 "
                "XAI XCH XCN XDC XEC XEM XLM XMR XPIN XPL XRD XTZ XVG XVS YFI YGG ZBCN ZEBEC ZEN ZENT ZEREBRO ZETA ZIL ZILLIQA ZK "
                "ZKJ ZKSYNC ZORA ZRC ZRO ZRX").split()
TRADFI = ("XAU XAG TSLA GOLD SILVER TESLA XPT XPD XCU PLATINUM PALLADIUM COPPER OIL WTI USOIL UKOIL BRENT CRUDE CRUDEOIL XTI XBR "
          "NATGAS NATURALGAS SP500 SPX500 US500 NDX NAS100 US100 USTEC USTEC100 USTECH100 NASDAQ NASDAQ100 DJI DJIA US30 WS30 DOW "
          "DOWJONES US2000 RUSSELL2000 DAX DAX40 DE30 DE40 GER30 GER40 EU50 STOXX50 FTSE FTSE100 UK100 JP225 NIKKEI NIKKEI225 HK50 "
          "VIX DXY SPY QQQ AAPL APPLE MSFT MICROSOFT NVDA NVIDIA AMZN AMAZON GOOGL GOOG GOOGLE ALPHABET NFLX NETFLIX AMD INTC "
          "INTEL AVGO BROADCOM TSM ORCL ORACLE PLTR PALANTIR COIN MSTR MICROSTRATEGY HOOD CRCL METAPLATFORMS FACEBOOK BABA ALIBABA "
          "WTICO BCO USOUSD UKOUSD XNG NGAS HSI HANGSENG CAC40 FRA40 AUS200 ASX200 JPN225 JAPAN225 DJ30 EUSTX50 EUROSTOXX50 SPA35 "
          "IBEX35 NIFTY50 RUSSELL COINBASE ROBINHOOD").split()
FIAT = "EUR GBP JPY CHF AUD CAD NZD CNH CNY HKD SGD SEK NOK DKK MXN ZAR TRY PLN INR KRW BRL".split()
# two things under one name. PAXG and XAUT are gold in a token; the others are a coin either way: Ripple USD, a dollar coin written as XRP's pair is; tBTCUSD,
# Bitfinex's code for BTC and the pair of another coin, tBTC; BTCBUSD, BTC in BUSD or BTCB in dollars; and Binance Bitcoin, BTC on Binance or BTCB's full name
UNSURE, EITHER_COIN = ["PAXG", "XAUT"], ["RIPPLEUSD", "TBTC", "BTCBUSD", "BINANCEBITCOIN"]
ASSET_TIER = {**dict.fromkeys([*MAJORS, *MAJOR_NAMES], "major"), **dict.fromkeys(OTHER_CRYPTO, "minor"),
              **dict.fromkeys([*TRADFI, *FIAT], "tradfi"), **dict.fromkeys(UNSURE, "unsure"), **dict.fromkeys(EITHER_COIN, "crypto")}
QUOTED_IN = ["USDTM", "USDCM", "USDM", "USDT", "USDC", "FDUSD", "USD", "BTC", "ETH", "BNB", *FIAT]    # as the end of a ticker: BTCUSDT, KuCoin's XBTUSDTM, ETHBTC
PRICED_IN = {*"USD USDT USDC FDUSD BUSD TUSD USDE USDS USD1 DAI RLUSD PYUSD USDG TETHERUS".split(), *FIAT}    # as a word of its own: BTC/BUSD, Bitcoin / TetherUS
# words that say nothing about which asset it is ("BTC (Major Crypto Assets)" is how firms.json lists it), and words that say it is a coin ("coin" is one too, but COIN is Coinbase's ticker)
CONTRACT_WORDS = set("PERP PERPS PERPETUAL PERPETUALS SWAP SPOT FUTURE FUTURES CONTRACT CFD PF INDEX NETWORK PROTOCOL CHAIN THE SYMBOL "
                     "TICKER PAIR PAIRS ASSET ASSETS MARKET INSTRUMENT POSITION TRADE TRADING LONG SHORT BUY SELL MAJOR MINOR TRADITIONAL TRADFI".split())
COIN_WORDS = set("COINS TOKEN TOKENS CRYPTO CRYPTOS CRYPTOCURRENCY ALTCOIN ALTCOINS MEMECOIN MEMECOINS STABLECOIN".split())
CHAINS = set("ETHEREUM SOLANA TRON HYPERLIQUID CARDANO".split())      # "Ethereum token" may be any coin on Ethereum; "ETH token" is ETH
COMPANY_WORDS, DENIALS = set("STOCK STOCKS SHARE SHARES EQUITY ETF INC CORP CORPORATION PLC LTD".split()), {"NOT", "NO", "NON", "ISN", "ISNT"}
NOT_A_COIN = re.compile(rf"(?:\A| )(?:NOT|NO|NON|ISNT|ISN T)(?: AN?)? (?:{'|'.join(COIN_WORDS)})")      # "non-crypto", "isn't a coin"
STOCK_VENUES = set("NASDAQ NASDAQGS NASDAQGM NASDAQCM XNAS NYSE XNYS NYSEAMERICAN AMEX ARCA NYSEARCA US BATS CBOE OTC LSE XETR FWB EURONEXT "
                   "TSX ASX HKEX TSE NSE BSE SSE SZSE KRX COMEX NYMEX CBOT MINI TVC".split())      # CME_MINI:ES1! and TradingView's TVC:GOLD among them
VENUES = set("BINANCE BINANCEUS BYBIT OKX COINBASE KRAKEN BITSTAMP BITFINEX GEMINI KUCOIN GATE GATEIO MEXC HTX HUOBI BITGET BINGX PHEMEX "
             "DERIBIT BITMEX BITFUNDED CRYPTOCAP".split())
VENUE_COINS = set("HYPERLIQUID ASTER DYDX WOO JUPITER GMX DRIFT AEVO UNISWAP PANCAKESWAP SUSHI SUSHISWAP ORCA RAYDIUM CETUS VELODROME PYTH SYNTHETIX "
                  "MYX ROBINHOOD".split())      # each a venue, and a coin or a company
EXPIRY = re.compile(r"([0-9]{6}|[0-9]{8}|[0-9]{1,2}(JAN|FEB|MAR|APR|MAY|JUN|JUL|AUG|SEP|OCT|NOV|DEC)([0-9]{2}|[0-9]{4}))")


def _asset_words(t):
    return re.findall(r"[^\W_]+", t)         # letters of any script: BTC现金 is Bitcoin Cash, not BTC


def _joined_tier(ws):
    x = re.sub(r"COINS\Z", "COIN", "".join(ws))      # Bitcoin Cash, Binance coin, US 30; never BTC-BUSD
    return ASSET_TIER.get(x) if len(ws) > 1 and ws[-1] not in PRICED_IN and (len(x) > 4 or re.search("[0-9]", x)) else None


def _one_name(ws):
    x = [w for w in ws if w not in PRICED_IN]            # Binance coin USDT, KuCoin Shares token
    return _joined_tier(x) or _joined_tier([w for w in x if w not in COIN_WORDS])


def _tier_of(name):
    """One name, as it is or without a contract's ending (BTCPERP), a multiplier (1000PEPE) and a quote (BTCUSDT); USDJPY is two currencies."""
    m = re.fullmatch(r"(.+)PERP|(.+USD[TC]?)SWAP", name)
    x = (m[1] or m[2]) if m else name
    one = lambda b: ASSET_TIER.get(b) or ("minor" if ASSET_TIER.get(re.sub(r"^1(0{6}|0{4}|0{3}|M)", "", b)) == "minor" else None)
    if one(x):
        return one(x)
    for q in QUOTED_IN:
        if x.endswith(q):
            b = x[:-len(q)]
            tier = "tradfi" if b == "USD" and q in FIAT else one(b)
            if tier:
                return tier
    return None


NOTHING = "nothing"                          # no asset is named: USDT, or "perp"


def _kind_of(text):
    """One asset as it was written: major, minor or tradfi; "crypto" where it is a coin and nothing says which; "unsure"; None where
    troid can't tell; NOTHING where no asset is named."""
    words = _asset_words(text)
    has = lambda *xs: bool(set(xs) & set(words))
    if any(w in COMPANY_WORDS and not (i and w in ("SHARE", "SHARES") and words[i - 1] in ("FRAX", "KUCOIN")) for i, w in enumerate(words)):
        return None if DENIALS & set(words) else "tradfi"
    if ("RIPPLE", "USD") in zip(words, words[1:]):
        return "crypto"                      # "Ripple USD coin" is the dollar coin, not XRP
    if ":" in text:                          # a venue before the pair (BINANCE:BTCUSDT), or what it is priced or settles in after it (BTC/USDT:USDT)
        before, after = text.rsplit(":", 1)
        b, a = _asset_words(before), _asset_words(after)
        names, coin = bool(set(a) - PRICED_IN - CONTRACT_WORDS), a in (["BTC"], ["ETH"], ["BNB"])
        if names and STOCK_VENUES & set(b):
            return "tradfi"
        if not names or "/" in before:
            return _kind_of(before)
        if not set(b) - VENUES - CONTRACT_WORDS - COIN_WORDS - {"COIN"}:
            return _kind_of(after)
        if coin and b[0] not in VENUE_COINS:
            return _kind_of(before)          # Bitfinex's AVAX:BTC is AVAX, priced in BTC
        if not coin and (not any(map(_tier_of, b)) or (len(b) == 1 and b[0] in VENUE_COINS)):
            return _kind_of(after)
        kind = _kind_of(before)              # two names (SUI, on Solana): they have to agree
        return kind if kind == _kind_of(after) else None
    # TradingView's perpetual (BTCUSDT.P) and next futures contract (BTC1!), a broker's XAUUSD.r and US30.cash, never Bitcoin.cash
    s = re.sub(r"(\.(P|PRO|ECN|RAW|R|M)|(?<!BITCOIN)(?<!BTC)\.CASH|[12]!)[\W_]*\Z", "", text)
    # SUI/BTC and "Chainlink / Bitcoin" are the first, and "altcoin vs BTC" is some coin; KRW-BTC is BTC, and so is PERP_BTC_USDC; wrapped-bitcoin is one name
    s = re.sub(r"([A-Z0-9]+)( */ *|[_-]| +VS\.? +)(BTC|ETH|BNB|XBT|BITCOIN|ETHEREUM)(?![^\W_])", lambda m: m[0] if (
        m[2] in "_-" and len(m[3]) > 3) or m[1] in PRICED_IN | CONTRACT_WORDS | VENUES else m[1], s)
    tiers, said, more = set(), [], any(not EXPIRY.fullmatch(w) for w in set(_asset_words(s)) - VENUES - CONTRACT_WORDS - COIN_WORDS - PRICED_IN)
    for part in re.split(r"[()[\]{}]+", s):  # what is in brackets is a second name, and has to be the same kind of asset: Bitcoin (BTC), Bitcoin Cash (BCH)
        raw = [_asset_words(x) for x in re.split(r"/|(?<![^\W_])VS(?![^\W_])", part)]      # two words are one name only on the same side: "Bitcoin vs gold" isn't Bitcoin Gold
        if len(raw) < 2 and _joined_tier(raw[0]):                                                            # Doge Chain
            tiers.add(_joined_tier(raw[0]))
            continue
        sides = [[w for w in x if w not in CONTRACT_WORDS and not EXPIRY.fullmatch(w)] for x in raw]
        # "Binance BTCUSDT" and "BTC/USDT (Coinbase)" are BTC, but COINBASE-USD is Coinbase; KuCoin Shares is a name, and "BTC / Coinbase" may be two assets
        sides = [x if _one_name(x) or (len(raw) > 1 and len(x) == 1 and _tier_of(x[0]))
                 else [w for w in x if w not in VENUES or (not more and _tier_of(w))] for x in sides]
        ws = [w for x in sides for w in x]
        own = [w for w in ws if w not in COIN_WORDS]
        named = [w for w in own if w not in PRICED_IN]
        said += [w for w in ws if w in COIN_WORDS]
        if [w for i, w in enumerate(own) if i < 2 or w not in PRICED_IN] == ["USD", "COIN"]:                 # USD Coin / TetherUS is USDC, not Coinbase's COIN
            tiers.add("minor")
            continue
        if (named or len(own) > 2) and any({a, b} <= PRICED_IN and {a, b} & set(FIAT) for a, b in zip(own, own[1:])):      # BTC/USDT EUR/USD is a coin and a pair of currencies
            tiers.add("tradfi")
        if own and own != ["USD"] and all(w == "USD" or w in FIAT for w in own):                             # USD/JPY
            tiers.add("tradfi")
        elif named:
            for x in sides:
                tiers |= {_one_name(x)} if _one_name(x) else {_tier_of(w) for w in x if w in named}
        elif set(own) - {"USD", "USDT"}:                                                                     # USDC/USDT
            tiers.add(_tier_of(own[0]))
    kind = next(iter(tiers), NOTHING)
    if len(tiers) > 1 or (has("INDEX") and (said or kind not in ("tradfi", NOTHING))):                       # the MOVE index isn't MOVE
        return None
    if kind == NOTHING and not said:
        return NOTHING
    # "Solana memecoin", "Solana coins" and "BNB chain coin" are a coin on that chain, never SOL or BNB: of the ten only DOGE is a memecoin,
    # and none is a stablecoin. "OGN token" is a coin; "gold token" may be one, and "coin" alone may be Coinbase's ticker
    other = lambda w: (not any(x.startswith("DOGE") for x in words) if re.match("MEME|STABLE", w)
                       else has("CHAIN", "NETWORK") or (re.match("TOKEN|ALT|CRYPTOS", w) and has(*CHAINS))
                       or (w.startswith("ALT") and has("BTC", "XBT", "BITCOIN", "PAIR", "PAIRS")))
    if kind == NOTHING:
        kind = "crypto" if set(said) - {"COINS"} else None
    elif kind == "major" and any(map(other, said)):
        kind = "crypto"
    elif said:
        kind = {None: "crypto", "tradfi": None}.get(kind, kind)
    # a name that says it is something else is left: "minor crypto (Solana)", "DASH (tradfi)"; and a crypto miner or treasury is a company
    if (kind == "major" and has("MINOR")) or (kind != "tradfi" and has("TRADFI", "TRADITIONAL")) or (
            kind == "crypto" and has("MINER", "MINERS", "MINING", "COMPANY", "TREASURY")):
        return None
    return kind


def _asset_tier(symbol):
    given = str(symbol).strip()
    if len(given) > 100:                     # no asset's name is that long, and a page of text would take seconds to read as one
        return None
    s = re.sub(r"(?<![^\W_])coins(?![^\W_])", "tokens", given, flags=re.I)      # "Solana coins" are coins on Solana, "Solana coin" is SOL
    s = re.sub(r"(?<![^\W_])[Cc]oin(?![^\W_]|\s*[/:_-])", "coins", s)      # "OGN coin", never COIN or coin/usdt
    s = unicodedata.normalize("NFKC", s).upper().replace("₮", "T")
    s = re.sub(r"U\.S\. DOLLAR|US DOLLAR", "USD", s)
    plain = " ".join(w for w in _asset_words(s) if w not in CONTRACT_WORDS | PRICED_IN)
    if NOT_A_COIN.search(plain) and not (re.fullmatch("NOT (COINS|TOKENS?)", plain) and "NOT" in given):
        return None                          # "DASH, not the coin"; "NOT coin" is Notcoin
    # a list (never Nike, Inc., or Procter & Gamble stock) has to name one kind of asset: BTC/USDT, EUR/USD is two
    parts = [y for x in re.split(r"[,;|\n](?!\s*(?:INC|CORP|LTD|PLC)(?![^\W_]))", s)
             for y in ([x] if COMPANY_WORDS & set(_asset_words(x)) else re.split(r"\+|\s&\s", x))]
    kinds = set(map(_kind_of, parts)) - {NOTHING}
    kind = kinds.pop() if len(kinds) == 1 else None
    return None if kind == "unsure" else kind


MAJOR_LIMIT, MINOR_LIMIT = f"{HOLD_DAYS['major']} days for {', '.join(MAJORS[:-1])} and {MAJORS[-1]}", f"{HOLD_DAYS['minor']} days for every other crypto"
HOLD_LIMITS = f"{MAJOR_LIMIT}, {MINOR_LIMIT} and {HOLD_DAYS['tradfi']} days for traditional pairs such as XAU, XAG and TSLA"
COIN_LIMITS = f"{MAJOR_LIMIT}, and {MINOR_LIMIT}"
NAME_IT = ('give symbol: the asset by its ticker or its name, such as BTC, LINK or TSLA; a coin with the word "coin" after it, a stock with the '
           'word "stock".')
NAME_THE_COIN = "give symbol: the coin by its ticker or its name, such as BTC or LINK."


def _asset_name(symbol):
    """An asset as troid repeats it: without a link, a line break or a quote mark of its own."""
    s = re.sub(r"[^\w /.,;+&$:()!%'=-]+", "", re.sub(r"[\s\ufeff]+", " ", str(symbol)))
    return re.sub(r"/{2,}", "/", s).strip()[:40].strip()


def _hold_finding(symbol, days):
    """The hold limit for an asset as it was written and the days it is held (None when not given): one finding, or None. An asset that
    isn't placed, or isn't given, settles nothing between the shortest limit and the longest, and a coin troid doesn't know nothing between
    a coin's two: that is said, with the three. Until 2026-12-29 a plan with no asset was read as BTC's, so 8 days was clear. ask troid
    says all of it in the same words."""
    kind, name = _asset_tier(symbol), _asset_name(symbol)
    cls, coin = kind if kind in HOLD_DAYS else None, kind == "crypto"
    least, most = HOLD_DAYS[cls or ("minor" if coin else "tradfi")], HOLD_DAYS[cls or "major"]
    limits, whichever = (COIN_LIMITS, "whichever coin it is") if coin else (HOLD_LIMITS, "whatever the asset is")
    found = lambda severity, detail: {"severity": severity, "rule": "RTP s.1", "detail": detail}
    if days is not None and days > most:
        dec = 1
        while dec < 8 and float(_fixed(days, dec)) <= most:      # 10.04 days, never "10.0 days exceeds the 10-day maximum"
            dec += 1
        return found("breach", f"Position held {_fixed(days, dec)} days exceeds the " +
                     (f"{most}-day maximum for {cls} assets ({name}). Majors 10d, other crypto 7d, TradFi 5d." if cls else
                      f"hold limit, {whichever}: {limits}."))
    if cls or (not name and days is None):
        return None
    who = f'troid can\'t tell {"which coin" if coin else "what kind of asset"} "{name}" is' if name else "No asset given"
    check = f"To check it, {NAME_THE_COIN if coin else NAME_IT}"
    if days is None:
        return found("info", f"{who}, so the hold limit isn't known: it is {limits}. {check}")
    held = _fixed(days, 8).rstrip("0").rstrip(".") + (" day" if days == 1 else " days")
    if days <= least:
        return found("info", f"{who}. Held {held}, it is within the hold limit {whichever}: {limits}.")
    within = ("the first and past the second" if coin else "the first two and past the third" if days <= HOLD_DAYS["minor"] else
              "the first and past the other two")
    return found("warning", f"{who}, so the hold limit isn't checked: it is {limits}. {held} is within {within}, and the plan isn't clear "
                            f"until the {'coin' if coin else 'asset'} is known. {check}")


# A default that nobody gave, told apart from the same value given: 0 days is a same-day plan, and 0 closed trades is short of the two
# a payout needs. Each still is its number or its text, so the inputs the server lists are unchanged.
class NotGiven: pass
class NoDays(NotGiven, float): pass
class NoCount(NotGiven, int): pass
class NoText(NotGiven, str): pass


def _side(side):
    """1 for a long, -1 for a short, None for anything else, "long/short" too. A "buy" was read as a short until 2026-12-29."""
    m = re.match(r"(l\Z|long|buy)|(s\Z|short|sell)", str(side).strip(), re.I)
    return None if not m or re.search("short|sell" if m[1] else "long|buy", str(side), re.I) else 1 if m[1] else -1


def _mode(margin_mode):
    """cross, which a blank one is too, or isolated; None for anything else."""
    m = re.match(r"cross|isolated|\Z", margin_mode.strip(), re.I)
    return m and (m[0].lower() or "cross")


def _bad_figures(side, mode=None, or_zero=(), **figures):
    """What a trade can't be worked out from, each by its name, as _budgets answers for the balances: until 2026-12-29 a stop of 0 read "OK",
    and so did an entry of NaN, with every figure null. or_zero: where 0 is no figure given, a target. ask troid answers the same."""
    bad = [] if _side(side) else [f"side must be long or short (got {json.dumps(str(side), ensure_ascii=False)[:40]})"]
    bad += [f"{k} must be a number{', 0 or more' if k in or_zero else ' above zero'} (got {v:.15g})" for k, v in figures.items()
            if not (0 < v < math.inf or (v == 0 and k in or_zero))]
    if mode is not None and not _mode(mode):
        bad.append(f"margin_mode must be cross or isolated (got {json.dumps(mode, ensure_ascii=False)[:40]})")
    return bad


def _fixed(v, d):
    """v to d decimals, a tie up, as ask troid's toFixed has it: 12.125 is 12.13 in both."""
    return format(Decimal(v).quantize(Decimal(1).scaleb(-d), ROUND_HALF_UP, Context(prec=400)), "f") if math.isfinite(v) else str(v)      # "f": str() gives 0 as "0E-8"


def _decimals(v):
    """How many decimals v has, to 12 digits: 0.08149999999999999 has 4, as 0.0815 does."""
    m, e = f"{v:.11e}".split("e")
    return max(0, len(m.rstrip("0")) - 2 - int(e))


def _priced(x, d, far, *given):
    """A trade's price to d decimals where that moves it by no more than far; else to as many as the given prices have, and more while it
    still moves it further, as ask troid rounds it. Until 2026-12-29 a target was rounded to cents whatever the coin cost: a long from
    0.0821 had one of 0.08, under its entry, for 0.0833."""
    def to(n):
        p = float(10 ** n)
        return (x * p // 1 + (x * p % 1 >= 0.5)) / p      # a tie up, as Math.round has it
    v = to(d)
    for n in range(max(d, *map(_decimals, given)), 23):
        if abs(v - x) <= far * (1 + 1e-6):      # moved by exactly far is close enough, whatever the arithmetic adds
            break
        v = to(n)
    return v


def _ladder(profile):
    """The margin steps troid checks a profile against, and whether troid has recorded them as that profile's own.
    The firm's page heads one ladder "2-Step & 1-Step" and one "Instant Funding". troid hasn't recorded which one applies
    to the Express, or to an account funded after a challenge (its owner's to settle, asked 2026-12-28), and no document
    says which applies to Flex, so there it goes on checking one trade's margin against the 2-Step & 1-Step's, and says so."""
    return (PENALTY_LADDER_IF if profile == "instant" else PENALTY_LADDER), not (profile == "express" or profile.startswith(("flex_", "trader_")))


def _budgets(quota, equity, day_start, prof):
    # The balances both sizing tools work from, checked before any figure is worked out: each a number above zero, or an
    # error that names the field, as ask troid's tools answer (balances() in web/api/troid.js). The SDK already refuses
    # "102,000", a blank and a field left out, by name; it lets zero, a negative, NaN and infinity through. Until 2026-12-29
    # a day start of 0 gave a $100,000 1-Step at $96,000 a daily floor of -$4,000 and $100,000 of daily room.
    bad = [f"{k} must be a number above zero (got {v:.15g})" for k, v in
           (("quota", quota), ("equity", equity), ("day_start_balance", day_start)) if not 0 < v < math.inf]
    if bad:
        return {"error": "; ".join(bad)}
    p = PROFILES[prof]
    daily_limit = quota * p["daily"] / 100            # FIXED from initial (Bitfunded FAQ)
    daily_floor = day_start - daily_limit
    dd_floor = quota * (1 - p["maxloss"] / 100)
    daily_budget = equity - daily_floor
    dd_budget = equity - dd_floor
    if daily_budget <= dd_budget:
        binding, eff = "daily loss limit", daily_budget
    else:
        binding, eff = "max drawdown", dd_budget
    # equity at which the two ceilings swap, on a fresh day
    crossover = dd_floor + daily_limit
    return dict(profile=p["name"], daily_floor=daily_floor, daily_budget=daily_budget,
                dd_floor=dd_floor, dd_budget=dd_budget, binding=binding,
                effective_budget=eff, crossover_equity=crossover)


@mcp.tool()
def check_budget(quota: float, equity: float, day_start_balance: float,
                 profile: str = "1step") -> dict:
    """How much room is left, and which of the two loss ceilings actually binds.

    A funded account has two ceilings that bind at different times. Traders blow
    challenges by sizing against the one that isn't currently binding. Below the
    crossover equity the static max loss governs and the advertised daily limit is
    irrelevant.

    profile: 1step | 2step_s1 | 2step_s2 | flex_s1 | flex_s2 | express | instant | trader_1step | trader_express | trader_2step | trader_flex
    """
    if profile not in PROFILES:
        return {"error": f"unknown profile. options: {', '.join(PROFILES)}"}
    b = _budgets(quota, equity, day_start_balance, profile)
    if "error" in b:
        return b
    b["note"] = (f"Size against {b['binding']}: ${b['effective_budget']:,.2f}. "
                 f"Ceilings swap at ${b['crossover_equity']:,.2f} equity.")
    return b


def _breakers(mode, side, entry, stop, equity, notional, leverage, daily_budget, dd_budget):   # a helper, not a tool
    stop_pct = abs(entry - stop) / entry * 100
    daily_pct = daily_budget / notional * 100
    floor_pct = dd_budget / notional * 100
    # adverse move = (m - MMR) / (1 - MMR) long, (m - MMR) / (1 + MMR) short: the maintenance margin is charged on the
    # notional at the liquidation price. m = 1/leverage isolated, equity/notional cross. <= 0: already below maintenance.
    m = 1 / leverage if mode == "isolated" else (equity / notional if notional > 0 else None)
    liq = (m - MMR) / (1 - side * MMR) * 100 if m is not None else 1e9
    # A long can't fall more than 100%: at 100% or more it has no liquidation above zero, and says so in place of the
    # figure (cross with equity above the notional, isolated at 1x). A short can rise without limit; its figure stands.
    none_above_zero = side > 0 and m is not None and liq >= 100 - 1e-9
    liq_name = f"exchange liquidation ({mode})"
    # With none above zero the liquidation never stops you, so it sorts last, as troid's desk sorts it (review
    # 2026-09-30: sorted by its raw 100%+ figure it came ahead of a max-loss floor past 100%, one that can bind). The
    # output below names it before its infinite figure would be read.
    order = sorted([("your stop", stop_pct), ("daily loss limit", daily_pct),
                    ("max loss floor", floor_pct), (liq_name, float("inf") if none_above_zero else max(liq, 0))],
                   key=lambda e: e[1])
    warn = []
    if order[0][0] != "your stop":
        warn.append(f"DANGER: {order[0][0]} binds at {order[0][1]:.2f}% adverse, inside your "
                    f"{stop_pct:.2f}% stop. The stop cannot save you at this size.")
    if mode == "cross" and liq > floor_pct:
        warn.append("Cross margin: nothing cuts a runaway position before the firm's floor. "
                    "Your stop is the only circuit breaker in front of it.")
    if mode == "isolated":
        # What comes next past the stop. The exchange takes the position's own margin alone only if it comes before both of
        # the firm's limits and that margin is less than either has left: a floating loss counts toward each, so a limit that
        # comes first fails the account, and so does a margin that reaches one. Until 2026-12-28 this compared the liquidation
        # with the floor alone, and said nothing at 1x, where a long has none above zero.
        limit, limit_pct = min(("daily loss limit", daily_pct), ("max loss floor", floor_pct), key=lambda e: e[1])
        margin = notional / leverage
        if not none_above_zero and liq < limit_pct:
            warn.append(f"Isolated margin: the exchange liquidates this position at {liq:.1f}% adverse for its own margin, "
                        + ("before the firm's daily limit and floor." if margin < min(daily_budget, dd_budget) - 1e-9
                           else f"${margin:,.2f}, and that loss reaches the {limit}: the account fails too."))
        elif order[0][0] == "your stop" and (side < 0 or limit_pct < 100 - 1e-9):     # a long can't fall 100% or more
            warn.append(f"Isolated margin: past your stop, the {limit} comes next, at {limit_pct:.2f}% adverse, and fails "
                        "the account. " + (f"At {leverage:g}x the exchange has no liquidation price above zero." if none_above_zero
                                           else f"The exchange would liquidate this position later, at {liq:.2f}%."))
    return {"margin_mode": mode, "first_to_bind": order[0][0],
            "order": [{"event": e, "adverse_move_pct": "none above zero" if e == liq_name and none_above_zero
                       else round(v, 2) if v < 1e8 else None} for e, v in order],
            "runaway_max_loss": round(notional / leverage if mode == "isolated" else min(notional, dd_budget), 2),
            "warnings": warn}


@mcp.tool()
def size_trade(quota: float, equity: float, day_start_balance: float,
               side: str, entry: float, stop: float,
               target: float = 0.0, target_r: float = 0.0,
               risk_pct_of_balance: float = 0.5, leverage: float = 5.0,
               profile: str = "1step", margin_mode: str = "cross") -> dict:
    """Size a trade the user is considering, net of fees, against the binding ceiling.

    This evaluates an idea the user brings. It does not generate one. Returns a
    verdict (OK / REDUCE / BLOCK), position size, margin, the fee share of risk, and
    how many further losses the account survives at this size.

    side: "long" or "short". Give target OR target_r, not both.
    margin_mode: "cross" (troid's default model) or "isolated": Bitfunded lets the trader use either (help
    centre, Margin Mode). Changes only the order of circuit breakers, never the risk arithmetic.
    """
    if profile not in PROFILES:
        return {"error": f"unknown profile. options: {', '.join(PROFILES)}"}
    s = _side(side)
    bad = _bad_figures(side, margin_mode, ("target", "target_r"), entry=entry, stop=stop, risk_pct_of_balance=risk_pct_of_balance,
                       leverage=leverage, target=target, target_r=target_r)
    if s and 0 < entry < math.inf and 0 < target < math.inf and (target - entry) * s <= 0:      # it had a reward-to-risk of 2, on a target that loses
        bad.append(f"target must be {'above' if s > 0 else 'under'} the entry on a {'long' if s > 0 else 'short'} (got {target:.15g})")
    b = _budgets(quota, equity, day_start_balance, profile)
    if "error" in b:
        return {"error": "; ".join([b["error"], *bad])}
    if bad and b["effective_budget"] > 0:      # with no budget left there is nothing to size, whatever the trade
        return {"error": "; ".join(bad)}
    margin_mode = _mode(margin_mode)
    d = abs(entry - stop)
    blocks, notes = [], []

    if not bad:
        if s > 0 and stop >= entry:
            blocks.append("Stop is at or above entry on a long.")
        if s < 0 and stop <= entry:
            blocks.append("Stop is at or below entry on a short.")
        if d <= 0:
            blocks.append("Stop distance is zero.")
    if b["effective_budget"] <= 0:             # alone where the trade's own figures can't be read
        blocks.append(f"No budget left — {b['binding']} already breached.")
    if not bad and leverage > MAX_LEVERAGE:
        blocks.append(f"Leverage {leverage}x exceeds the {MAX_LEVERAGE}x firm cap.")
    if blocks:
        return {"verdict": "BLOCK", "reasons": blocks, **b}

    intended = risk_pct_of_balance / 100 * equity
    cap = BUDGET_CAP_PCT / 100 * max(b["effective_budget"], 0)
    risk = min(intended, cap)
    reduced = risk < intended - 1e-9

    # The exit fee is charged on the exit notional, quantity x stop at the stop, so the fee per unit is
    # fee x (entry + stop), and the loss at the stop with both fees is the risk to the cent, long or short.
    fee_unit = FEE_PER_SIDE * (entry + stop)
    qty = risk / (d + fee_unit)
    notional = qty * entry
    margin = notional / leverage
    fees = qty * fee_unit
    fee_share = fees / risk * 100 if risk else 0.0
    # to within a hundredth of the least of the stop distance, the target's own distance from the entry and its price: its R is within 0.01 of the
    # one asked for, and it stays on its own side of the entry. A short's can come out at or under zero, where no price goes: none is given then,
    # and a note says so, with the most it can gain, up to as many decimals as the R given has (four at most), and never above that R
    tgt = target if target else (entry + s * target_r * d if target_r else None)
    if tgt is not None and not target and tgt <= entry * 1e-7:
        p = 10 ** min(4, max(2, _decimals(target_r)))
        notes.append(f"This target can't be reached: {target_r:.15g}R below the entry is at or under zero, and no price is. With this stop a "
                     f"short can gain less than {min(target_r, math.ceil(entry / d * (1 - 1e-6) * p) / p):.15g}R, before fees.")
        tgt = None
    rr = abs(tgt - entry) / d if tgt else None
    consumes = risk / b["effective_budget"] * 100
    # Losses that leave equity above the floor: a breach is reaching the limit, so a loss that lands exactly on it
    # isn't one more left ($4,000 at $500 leaves 7, not 8). The epsilon reads 4.000000000000001 as 4.
    losses_left = math.ceil(b["effective_budget"] / risk - 1e-9) - 1 if risk > 0 else 0

    margin_pct = round(margin / equity * 100, 8)      # 64.99999999999997 is 65, where the first step starts
    ladder, listed = _ladder(profile)
    if margin_pct >= ladder[0][0]:
        blocks.append(f"Margin is {margin_pct:.0f}% of capital, and Bitfunded's payout penalties start at {ladder[0][0]}%"
                      + (" on this product, all open positions together (Restricted Trading Practices s.2, s.3)." if listed else
                         " on the 2-Step and 1-Step (Restricted Trading Practices s.2). troid hasn't recorded which of the "
                         "firm's ladders applies to this profile, and blocks at that one."))
    if fee_share > 15:
        notes.append(f"Fees are {fee_share:.0f}% of risk (${fees:,.2f} on ${notional:,.0f} "
                     f"notional). Notional scales inversely with stop distance, so tight "
                     f"stops are punished hardest.")
    if reduced:
        notes.append(f"Cut from ${intended:,.2f} to ${risk:,.2f} — the {b['binding']} "
                     f"budget caps it at {BUDGET_CAP_PCT:.0f}% of what remains.")
    # "N more losses" after this trade counted one too many (the owner, 2026-10-08): the count includes this trade
    if losses_left > 0:
        reach = losses_left + 1
        suffix = "th" if 11 <= reach % 100 <= 13 else {1: "st", 2: "nd", 3: "rd"}.get(reach % 10, "th")
        notes.append(f"{losses_left} {'loss' if losses_left == 1 else 'losses'} at this size fit, this one included; "
                     f"the {reach}{suffix} reaches the {b['binding']}.")
    else:
        notes.append(f"A loss at this size reaches the {b['binding']}.")
    notes.append(f"Leverage does not change this loss. At the stop you lose ${risk:,.2f} "
                 f"whether you use 2x or 25x; leverage sets margin and liquidation distance.")

    cb = _breakers(margin_mode, s, entry, stop, equity, notional, leverage,
                   b["daily_budget"], b["dd_budget"])
    notes.extend(cb["warnings"])
    verdict = "BLOCK" if blocks else ("REDUCE" if reduced else "OK")
    return {"verdict": verdict, "reasons": blocks, "notes": notes, "circuit_breakers": cb,
            "quantity": round(qty, 8), "notional": round(notional, 2),
            "margin": round(margin, 2), "margin_pct_of_equity": round(margin_pct, 2),
            "risk": round(risk, 2), "fees": round(fees, 2),
            "fee_share_of_risk_pct": round(fee_share, 2),
            "stop_distance_pct": round(d / entry * 100, 3),
            "target": _priced(tgt, 2, min(d, abs(tgt - entry) or d, tgt) / 100, entry, stop, target or entry) if tgt else None,
            "rr": round(rr, 2) if rr else None,
            "consumes_pct_of_budget": round(consumes, 1),
            "losses_remaining": losses_left, **b}


@mcp.tool()
def asset_class(symbol: str) -> str:
    """major | minor | tradfi, per Bitfunded's hold-duration tiers."""
    kind, name = _asset_tier(symbol), _asset_name(symbol)
    if kind in HOLD_DAYS:
        return kind
    coin = kind == "crypto"
    who = f'troid can\'t tell {"which coin" if coin else "what kind of asset"} "{name}" is' if name else "no asset given"
    return (f"not checked: {who}. The hold limit is {COIN_LIMITS if coin else HOLD_LIMITS}. "
            f"To check it, {NAME_THE_COIN if coin else NAME_IT}")


@mcp.tool()
def check_compliance(hold_days: float = NoDays(0), open_trades: int = 0,
                     margin_pct_of_capital: float = 0.0, trading_days_so_far: int = 0,
                     uses_third_party_strategy: bool = False,
                     accounts_at_this_level: int = NoCount(1), profile: str = NoText("1step"),
                     symbol: str = NoText("BTCUSDT"), closed_trades_this_stage: int = NoCount(0),
                     total_margin_pct_of_capital: float = 0.0) -> dict:
    """Check a trade plan against the firm's restricted practices: holding time, open positions, margin,
    closed trades before a payout, third-party strategies, funded accounts per size.

    These are the rules people breach without knowing, because they live in the Terms and the help
    centre rather than on the challenge page. Returns findings with severity and section refs.

    open_trades: open positions at once, this trade included; 0 if not known.
    margin_pct_of_capital: this trade's margin, as a percent of the account.
    total_margin_pct_of_capital: the margin of every open position together, this trade included, as a percent of the
    account. The firm counts them all together, so give it whenever more than one is open: on a 2-Step, 1-Step or
    Instant, a plan with several open and only one trade's margin isn't clear.
    """
    if profile not in PROFILES:      # it fell back to the 1-Step: an Instant plan at 60% read clear under "Instant"
        return {"error": f"unknown profile. options: {', '.join(PROFILES)}"}
    p = PROFILES[profile]
    findings, counts = [], []      # counts: what is only information, after the findings
    # a figure that can't be read, or is under 0, is said, never passed over: a hold of nan days read clear until 2026-12-29
    cant = lambda names, what: (f"Can't be read as given: {' and '.join([', '.join(names[:-1])] * (len(names) > 1) + names[-1:])}. So {what}, and the plan "
                                f"isn't clear until {'they are given as numbers' if len(names) > 1 else 'it is given as a number'}, 0 or more.")
    unreadable, funded = lambda v: not 0 <= v < 1e15, profile == "instant" or profile.startswith("trader_")      # Instant starts funded (ToU 7.2)
    for v, name, what, rule in ((hold_days, "how many days it is held", "the hold limit", "RTP s.1"),
                                (closed_trades_this_stage, "how many trades are closed this stage", "whether there are enough for a payout", "RTP s.4")):
        if unreadable(v):
            findings.append({"severity": "warning", "rule": rule, "detail": cant([name], what + " isn't checked")})
    if unreadable(accounts_at_this_level):
        size = "how many accounts there are of one size"
        (findings if funded else counts).append({"severity": "warning" if funded else "info", "rule": "FAQ; ToU 6.3",
            "detail": cant([size], "the limit on funded accounts of one size isn't checked") if funded else
                      f"Can't be read as given: {size}. Several challenges are allowed, so it doesn't change this answer; only one Trader "
                      f"Stage account per account size can be active at a time."})
    symbol = "" if isinstance(symbol, NotGiven) else symbol
    held = _hold_finding(symbol,
                         None if isinstance(hold_days, NotGiven) or unreadable(hold_days) else float(_fixed(hold_days, 8)))
    if held:
        (counts if held["severity"] == "info" else findings).append(held)
    if open_trades > MAX_OPEN_TRADES and not unreadable(open_trades):
        findings.append({"severity": "breach", "rule": "RTP s.3",
            "detail": f"{open_trades} simultaneous trades exceeds the {MAX_OPEN_TRADES} cap."})
    # Bitfunded counts the margin of every open position together (RTP s.3, read 2026-12-28): 20% each with four open is
    # 80%. A total smaller than one trade's own margin isn't all of them, whatever the count; 0 is no figure given. To eight
    # decimals: 7.1 + 29.2 + 28.4 + 0.3 comes to 64.99999999999999, and that isn't under 65.
    (ladder, listed), given = _ladder(profile), {"this trade's margin": margin_pct_of_capital, "the total margin": total_margin_pct_of_capital,
                                                 "how many are open": open_trades}
    own, total = (0.0 if unreadable(v) else float(_fixed(v, 8)) for v in (margin_pct_of_capital, total_margin_pct_of_capital))
    n, start = 0 if unreadable(open_trades) else open_trades, ladder[0][0]
    several = n > 1
    one = own or (total if n == 1 else 0.0)      # one open: the total is its own margin
    # what can't be read withholds clear only where it could change the answer: this trade's margin can't beside the total, nor a total
    # no ladder is recorded for
    idle = {"this trade's margin": listed and total and "So only the margin of every open position together is checked, which is what Bitfunded counts.",
            "the total margin": not listed and (own or n != 1) and "troid has no ladder recorded for this product to check it against."}
    counts += [{"severity": "info", "rule": "RTP s.2", "detail": f"Can't be read as given: {k}. {why}"} for k, why in idle.items() if why and unreadable(given[k])]
    unread = [k for k, v in given.items() if unreadable(v) and not idle.get(k)]
    less = 0 < total < one
    whole, used = not less and (not several or total > one), max(one, total) if listed else one
    step = lambda m: next((pct for thr, pct in reversed(ladder) if m >= thr), None)
    top = lambda m: m > 100 or m >= ladder[-1][0]
    between = lambda m: any(thr - 1 < m < thr for thr, _ in ladder[1:])        # past the last whole percent of one range, short of the next
    def show(v):        # two decimals, or more where two would put the figure on the other side of a step, of a range's end or of the
        d = 2           # whole account (64.9998% isn't 65%, and 74.001% isn't 74%)
        while d < 8 and (step(float(_fixed(v, d))) != step(v) or between(float(_fixed(v, d))) != between(v) or (float(_fixed(v, d)) > 100) != (v > 100)):
            d += 1
        return _fixed(v, d).rstrip("0").rstrip(".") + "%"
    def says(m):        # the firm prints whole percents (65-74%, then 75-89%): a share between two of its ranges is in neither
        after = next(((thr, pct) for thr, pct in ladder if thr > m), None)
        if m > 100:
            return "more than the account has"
        if after and m > after[0] - 1:
            return f'between two of the firm\'s ranges, "{step(m)}% payout penalty" up to {after[0] - 1}% and "{after[1]}% payout penalty" from {after[0]}%'
        return f'in a range the firm gives as "{step(m)}% payout penalty"'
    reads = lambda m: (f"{says(m)}; this product's ladder starts at {start}%" if step(m)
                       else f"under the {start}% where this product's ladder starts")
    begins, together = f"This product's ladder starts at {start}%.", "until the margin of all of them together is known"
    alone = f" If {show(one)} is already all of them together, give it there alone, without margin_pct_of_capital."
    added, each, every = float(_fixed(one + total, 8)), float(_fixed(n * one, 8)), "both" if n == 2 else f"all {n}"
    if unread:
        count = "how many are open" in unread
        alone0 = count and len(unread) == 1 and (total or not listed)      # the count alone, and the margin doesn't wait for it
        findings.append({"severity": "warning", "rule": "RTP s.3" if alone0 else "RTP s.2, s.3" if count else "RTP s.2",
            "detail": cant(unread, f"the limit of {MAX_OPEN_TRADES} open positions isn't checked" if alone0 else f"neither the limit of {MAX_OPEN_TRADES} open "
                           "positions nor the margin of all of them together is checked" if count else "the margin isn't fully checked")})
    if step(used) and not listed:
        findings.append({"severity": "penalty", "rule": "RTP s.2",
            "detail": f"Margin at {show(used)} of the account is {says(used)}" + ("" if used > 100 else f" on the 2-Step and 1-Step, "
                      f"whose ladder starts at {start}%") + ". troid hasn't recorded which of the firm's ladders applies to this profile."})
    elif listed and whole and step(used):
        # with one figure and at most one open, the answer says what it took it for: "1 open" can be the one already open
        alone_or_all = "all open positions together" if several or total else "checked as the only open position"
        findings.append({"severity": "penalty", "rule": "RTP s.2, s.3",
            "detail": f"Margin at {show(used)} of the account, {alone_or_all}, is {says(used)}. {begins}" +
                      (" Any other open position adds to it." if not several and not total and used <= 100 else "")})
    # past the first step with one figure that may be this trade's alone: the step it reaches is the least it can be
    elif listed and less and step(one):
        findings.append({"severity": "penalty", "rule": "RTP s.2, s.3",
            "detail": f"Margin at {show(one)} of the account, this trade alone, is {says(one)}. {begins}" + ("" if top(one) else
                      f" The total given, {show(total)}, is less than that, so it isn't the margin of every open position together. "
                      f"If it is what the other positions use, all of them together use {show(added)}, {says(added)}. The penalty isn't settled "
                      f"{together}: give total_margin_pct_of_capital.")})
    elif listed and not whole and top(one):
        findings.append({"severity": "penalty", "rule": "RTP s.2, s.3",
            "detail": f"Margin at {show(one)} of the account, whether that is this trade alone or {every} together, is "
                      f"{says(one)}. {begins}"})
    elif listed and not whole and step(one):
        findings.append({"severity": "penalty", "rule": "RTP s.2, s.3",
            "detail": f"Margin at {show(one)} of the account, if that is {every} together, is {says(one)}. {begins} If it is this "
                      f"trade alone, the other{'s add' if n > 2 else ' adds'} to it and the penalty can be higher: it isn't settled "
                      f"{together}: give total_margin_pct_of_capital.{alone}"})
    elif listed and less:
        findings.append({"severity": "warning", "rule": "RTP s.2, s.3" if step(added) else "RTP s.3",
            "detail": f"The total given, {show(total)}, is less than this one trade's own {show(one)}, so it isn't the margin of "
                      f"every open position together. If it is what the other positions use, all of them together use {show(added)}, {reads(added)}. "
                      f"The plan isn't clear {together}: give total_margin_pct_of_capital."})
    elif listed and not whole and one:
        findings.append({"severity": "warning", "rule": "RTP s.2, s.3" if step(each) else "RTP s.3",
            "detail": (f"The total given, {show(total)}, is no more than this one trade's margin, so it leaves nothing for the "
                       f"others. " if total else "") +
                      f"Bitfunded counts the margin of every open position together: {n} are open, this trade included, "
                      f"and only {show(one)} is given. If that is one trade and the other{'s use' if n > 2 else ' uses'} the same, together "
                      f"they use {show(each)}, {reads(each)}. The plan isn't clear {together}: give total_margin_pct_of_capital."
                      f"{alone}"})
    elif not (one or total) and listed:
        if not unread:
            counts.append({"severity": "info", "rule": "RTP s.3",
                "detail": f"No margin given, so concentration isn't checked. Bitfunded counts the margin of every open position together, and "
                          f"this product's ladder starts at {start}%. To check it, give "
                          f"{'margin_pct_of_capital' if n == 1 else 'total_margin_pct_of_capital'}."})
    elif listed and (several or total):
        counts.append({"severity": "info", "rule": "RTP s.2, s.3",
            "detail": f"Margin at {show(used)} of the account, all open positions together, is under the {start}% where this "
                      f"product's ladder starts."})
    elif listed and one:
        counts.append({"severity": "info", "rule": "RTP s.3",
            "detail": f"Checked as the only open position. Bitfunded counts the margin of every open position together, and this "
                      f"product's ladder starts at {start}%."})
    elif not listed and (one or total or not unread):      # the reason, whether or not a margin is given
        counts.append({"severity": "info", "rule": "RTP s.2",
            "detail": ("" if one or total else "No margin given. ") + f"troid hasn't recorded which of the firm's concentration ladders applies to this profile. One trade's margin is "
                      f"checked against the 2-Step and 1-Step's, which starts at {start}%; several open positions together aren't."})
    if listed and whole and one > 50 and not step(used):      # under the ladder, and still the firm's first example of it
        counts.append({"severity": "info", "rule": "RTP s.2",
            "detail": f"More than half of the account's margin is in this one trade: under the {start}% where this product's ladder "
                      f"starts, but the firm's first example of excessive concentration is \"the majority of account margin\" in "
                      f"a single trade, fees included."})
    need, closed = MIN_CLOSED_TRADES["instant" if profile == "instant" else "default"], closed_trades_this_stage
    if not isinstance(closed, NotGiven) and 0 <= closed < need:      # 0 is short of it too
        findings.append({"severity": "warning", "rule": "RTP s.4",
            "detail": f"{closed} closed trade{'' if closed == 1 else 's'} this stage; {need} required "
                      f"(each open ≥ 10 min) before a payout request."})
    elif not isinstance(closed, NotGiven) and not unreadable(closed):
        counts.append({"severity": "info", "rule": "RTP s.4",
            "detail": f"{closed} closed trades this stage. A payout needs {need} in its own payout period, each open for at least 10 minutes; "
                      f"troid can't check from the inputs when these closed or how long they were open."})
    if uses_third_party_strategy:
        findings.append({"severity": "breach", "rule": "ToU 9.1(c), 9.1(g)",
            "detail": "Bots (unless permitted in writing), purchased signals, third-party account "
                      "management and pass-my-challenge services are prohibited. Using one on a challenge "
                      "may void the account regardless of result."})
    if accounts_at_this_level > 1 and not unreadable(accounts_at_this_level):      # only the funded accounts are limited to one (FAQ; ToU 6.3)
        (findings if funded else counts).append({"severity": "warning" if funded else "info",
            "rule": "FAQ; ToU 6.3, 7.2" if profile == "instant" else "FAQ; ToU 6.3" if funded else "FAQ; ToU 6.3; the older ToU 6(b)",
            "detail": f"{accounts_at_this_level} accounts of one size. Several challenges are "
                      f"allowed, but only one Trader Stage account per account size can be active at a time." +
                      (" An Instant Funding account starts in the Trader Stage." if profile == "instant" else "" if funded else
                       " The Terms before 8 December 2026 allowed one per size without written consent: for a challenge bought then, ask "
                       "Bitfunded in writing, and keep to one until it answers.")})
    # what nobody gave is said, once, and never passes for checked; 0 open is no count given
    listing = lambda xs: " and ".join([", ".join(xs[:-1])] * (len(xs) > 1) + xs[-1:])
    nameless = not _asset_name(symbol)
    missing = [(k, what, rule) for k, what, rule, gone in (
        (["symbol"] * nameless + ["hold_days"], f"{'which asset it is and ' if nameless else ''}how many days it is held (the hold limit)", "s.1",
         isinstance(hold_days, NotGiven)),
        (["open_trades"], f"how many are open (the limit of {MAX_OPEN_TRADES} open positions)", "s.3", open_trades == 0),
        (["closed_trades_this_stage"], "how many trades are closed this stage (whether there are enough for a payout)", "s.4",
         isinstance(closed, NotGiven))) if gone]
    if missing:
        counts.append({"severity": "info", "rule": "RTP " + ", ".join(r for _, _, r in missing),
            "detail": f"Not given, so not checked: {listing([w for _, w, _ in missing])}. To check {'them' if len(missing) > 1 else 'it'}, "
                      f"give {listing([k for ks, _, _ in missing for k in ks])}."})
    if funded and isinstance(accounts_at_this_level, NotGiven):
        counts.append({"severity": "info", "rule": "FAQ; ToU 6.3",
            "detail": "Not given, so not checked: how many accounts there are of one size (the limit on funded accounts of one size). "
                      "To check it, give accounts_at_this_level."})
    if p["min_days"] and 0 < trading_days_so_far < p["min_days"]:
        findings.append({"severity": "warning", "rule": "Rules",
            "detail": f"{trading_days_so_far} trading days so far; {p['min_days']} required "
                      f"to clear the stage."})
    for f in findings:      # the ladder isn't all that a share past its first step can bring; said only beside a penalty the finding names
        if f["severity"] == "penalty" and listed and 'payout penalty"' in f["detail"]:
            f["also"] = ("It is a restricted practice too (Terms 9.1(f)): besides the payout penalty, Bitfunded may leave the trade out of the "
                         "calculation, cancel the payout or disqualify the account (Terms 10.2).")
    # The product nobody gave is said too: until 2026-12-29 an Instant plan at 60% read clear with not a word that the 1-Step's rules were
    # used. Instant's are the strictest (its ladder starts at 55%, a payout needs 3 closed trades, and it is a funded account), so where it
    # isn't clear under them, the plan waits for the product
    if isinstance(profile, NotGiven):
        strict = [] if findings else [f for f in check_compliance(
            hold_days, open_trades, margin_pct_of_capital, trading_days_so_far, uses_third_party_strategy, accounts_at_this_level, "instant",
            symbol, closed_trades_this_stage, total_margin_pct_of_capital)["findings"] if f["severity"] not in ("info", "ok")]
        (findings if strict else counts).append({"severity": "warning" if strict else "info", "rule": "; ".join(f["rule"] for f in strict) or "—",
            "detail": "No product given, so this was checked as the 1-Step." +
                      (f" On Instant Funding it isn't clear: {' '.join(f['detail'] for f in strict)} So the plan isn't clear until the product "
                       f"is known." if strict else "") + f" To check another, give profile: {', '.join(PROFILES)}."})
    clear = not findings
    findings = findings or [{"severity": "ok", "rule": "—",
                             "detail": "No breach detected against the rules modelled here."}]
    findings += counts
    # The firm's page names the 2-Step, the 1-Step and Instant above these limits, and Flex nowhere (ask troid says it in the same words)
    if profile.startswith("flex_") or profile.endswith("_flex"):
        findings.append({"severity": "info", "rule": "RTP (Flex)",
            "detail": "Bitfunded's page of restricted practices names the 2-Step, the 1-Step and Instant, not Flex (read 2026-12-28). "
                      "troid checks a Flex plan against that page's limits on holding time, open positions and closed trades all the "
                      "same, the stricter reading: ask Bitfunded in writing."})
    # Prohibited practices a trade plan cannot show: stated every time, as information.
    findings += [{"severity": "info", "rule": "ToU 9.1(b)",
                  "detail": "Copied, mirrored or coordinated trading is prohibited, between accounts, between "
                            "traders or with any third-party account. troid cannot check this from the inputs."},
                 {"severity": "info", "rule": "ToU 9.1(b)",
                  "detail": "Opposite positions on the same asset are prohibited, within one account or across "
                            "accounts, such as a long on one and a short on another. troid cannot check this "
                            "from the inputs."}]
    return {"profile": p["name"], "clear": clear, "findings": findings,
            "caveat": "Checks only the rules modelled above. A finding marked info is information, and where troid "
                      "can't check a rule from the inputs it says so. Not a substitute for reading the firm's "
                      "Terms. Verify anything material with the firm directly."}


@mcp.tool()
def explain_rule(topic: str) -> dict:
    """Explain a prop-firm rule and why it matters, with the arithmetic.

    topics: crossover, reset, fees, leverage, cross, drawdown, ladder, ruin, min_days,
            hold_limit, accounts, marketed_strategies, strategy_switching,
            opposite_positions, funded_stage, concentration, payouts, kyc,
            earlier_challenges, restricted_practices
    """
    t = topic.lower().strip().replace(" ", "_")
    lib = {
      "crossover": "A funded account has two loss ceilings. Under Bitfunded the daily limit "
        "is a FIXED amount from the initial balance (FAQ); the max loss is a fixed floor from "
        "your starting quota. They swap where the day-start balance equals "
        "quota*(1 - maxloss + daily). On a $100k 1-Step that is $98,000 — only $2,000 below "
        "the start. A day that starts below $98,000 is bound by the max-loss floor, and the "
        "4% daily limit is not the constraint that day; above it, the daily limit binds. "
        "Intraday, which ceiling binds depends on that day's starting balance, not on equity "
        "alone. Size against the smaller of the two, always.",
      "reset": "Bitfunded's trading day resets at 00:00 UTC+8, which is 16:00 UTC all year "
        "(UTC+8 is a fixed offset). Not midnight. Local clocks move with daylight saving and UTC "
        "doesn't, so a local hour for the reset holds only for the date it was converted for. "
        "Because of the platform's settlement process the reset can take effect any time between "
        "00:00 and 00:10 UTC+8 (help centre, Criteria to be Success): 16:00-16:10 UTC. Those ten "
        "minutes are ambiguous: a fresh daily budget is certain only from 16:10 UTC. For a trader "
        "in New York the reset lands mid-session in every season, so a loss at 15:45 UTC and a "
        "loss at 16:15 UTC fall on different trading days and draw on different daily budgets. "
        "The trap: a floating "
        "loss that survives the reset counts in full against the new day, because the prior "
        "day's profit does not carry over, so a position inside the limit just before the "
        "reset can breach just after it without price moving.",
      "fees": "0.04% per side on notional: on the entry notional, and on the exit notional, "
        "which at the stop is quantity x stop. So the fee per unit is f x (entry + stop), and "
        "the fee share of risk is f(2 - s)/(s + f(2 - s)) on a long, f(2 + s)/(s + f(2 + s)) on a "
        "short, s the stop distance as a fraction of entry. Notional scales inversely with stop "
        "distance, so tight stops are punished hardest. At a 3.9% stop that's about 2% of risk; "
        "at a 0.3% scalp stop about 21%, either side.",
      "leverage": "Leverage does not determine your loss — the stop does. risk = "
        "|entry-stop| x quantity, and leverage appears nowhere in it. What leverage changes "
        "is margin posted and liquidation distance. Under ISOLATED margin a long is liquidated "
        "near entry x (1 - 1/leverage) and a short near entry x (1 + 1/leverage): a distance of "
        "about entry / leverage, ~20% at 5x, a little less after the exchange's maintenance "
        "margin. Under CROSS margin the whole account "
        "backs the position, so at any size a 5x cap allows the firm's own 4%/6% floors are "
        "breached long before exchange liquidation. troid models cross margin by default; "
        "Bitfunded lets the trader use either, cross or isolated (help centre, Margin Mode, read 2026-12-30). "
        "See 'cross'.",
      "cross": "Under cross margin, troid's default model (Bitfunded lets the trader use either, cross or isolated: "
        "help centre, Margin Mode, read 2026-12-30; the 5x leverage cap is from the help centre, Challenge & "
        "Trader Stage), every position is backed by the entire account balance. Consequence one: exchange liquidation never binds — even at the 65% "
        "margin cap it sits at ~31% adverse move while the 6% floor binds at 1.85%. The firm's "
        "floors ARE your liquidation model. Consequence two: nothing cuts a runaway position "
        "before the firm fails you. Under isolated, the exchange would liquidate at ~20% for "
        "the position's own margin, and the account survives only if that comes before the "
        "daily limit and the floor, and takes less than either has left: a floating loss counts "
        "toward both, and on a large position the daily limit comes first. Your stop is the only circuit breaker in "
        "front of the firm's. Consequence three, the danger zone: at the 65% margin cap the "
        "daily limit binds at a 1.23% adverse move — TIGHTER than a normal 1.66% stop. At that "
        "size your stop sits behind the breach line and cannot save you.",
      "drawdown": "Bitfunded's max loss is STATIC — measured from the account quota, not a "
        "high-water mark. So profit widens the buffer until it is withdrawn: up $3,000 and the floor "
        "is unchanged while your room grows. The opening stretch is the dangerous one, and "
        "the account gets structurally safer the further ahead it gets. Trailing drawdown "
        "(BrightFunded 1-Step, Crypto Fund Trader's former 1-Phase) works the opposite way: the floor "
        "follows the high-water mark up until it locks at the initial balance after +6%. "
        "Crypto Fund Trader's 1-Phase Classic, Pro and Turbo and its 2-Phase are static from the initial balance. "
        "A drawdown type belongs to a product, not a firm.",
      "ladder": "Scaling in does not increase position size at fixed risk — it decreases it. "
        "With the stop anchored to the first entry's structure, later tranches sit further "
        "from the stop and earn less quantity. Five strength tranches hold about 34% LESS "
        "than a single entry at the same risk. The benefit is conditionality: you fill more "
        "on trades that work than on trades that don't.",
      "ruin": "Under a proportional cap (risk at most c of the REMAINING budget), budget "
        "after n losses is B(1-c)^n — it approaches zero without reaching it, so ruin by "
        "realized losses is unreachable and the real failure mode is a stalled account. "
        "Uncapped, a fixed fraction f of quota reaches the floor in ceil(maxloss/f) losses: "
        "12 at 0.5%, 6 at 1%, 3 at 2%, and reaching it is the breach. At a professional "
        "+0.35R edge, 1% uncapped blows up 68% of the time within a year; 2% is 100% "
        "(MODELLED: income_math.py). Under a cap, zero.",
      "min_days": "No minimum number of trading days (FAQ; the help centre shows none). The Terms "
        "before 8 December 2026 said five; the current Terms state no number. A payout needs at "
        "least 2 closed trades in the period, 3 on Instant, each open 10 minutes (RTP s.4).",
      "hold_limit": "The hold limit is tiered by asset (help centre, Restricted Trading "
        "Practices s.1): majors (" + ", ".join(sorted(MAJORS)) + ") 10 days, other crypto 7, "
        "TradFi 5, counted in exact hours (FAQ). The limit follows the asset, not the product. Holding "
        "longer is a restricted practice (Terms 9.1(f)): found at a payout review, it brings a 50% penalty "
        "on the profit the trader could withdraw (Restricted Trading Practices s.8), and Bitfunded may also "
        "leave the trade out of the calculation, cancel the payout or disqualify the account (Terms 10.2).",
      "accounts": "One User Profile per person (ToU 5.1), and one active Trader Stage account per "
        "account size (FAQ; ToU 6.3 lets Bitfunded set that limit). Across the seven sizes from $5,000 to $150,000 that caps funded capital at "
        "$355,000 — not ten copies of the largest account, which is what most multi-account plans assume. An "
        "account is personal: it can't be shared, sold or transferred, traded by or for someone else, or bought "
        "for or by someone else, and no device, IP address, payment method or wallet may be shared with another "
        "trader to operate accounts. Bitfunded may treat profiles that share a device, network, payment method, "
        "wallet or trading pattern as one person's, unless the trader proves otherwise (section 5 of its Terms). "
        "The help centre goes further: the account, the device it runs on and the wallet may not be shared with "
        "anyone (Restricted Trading Practices s.7). A VPN is allowed but discouraged: it can make activity look "
        "connected to another user, which triggers an account integrity review (FAQ). Using one to hide a "
        "location, or to reach Bitfunded from a restricted place, is prohibited (Terms 4.4).",
      "marketed_strategies": "ToU 9.1 prohibits purchased signals, bots (unless permitted in writing), copied or "
        "mirrored trading, third-party account management and pass-my-challenge services. Using one on a "
        "challenge may place you in breach regardless of how it performs.",
      "strategy_switching": "The Terms before 8 December 2026 prohibited switching strategies "
        "between assessment and funded accounts. The current Terms do not state that rule.",
      "opposite_positions": "ToU 9.1(b) prohibits opposite positions on one asset, within or across "
        "accounts: a long on one account and a short on the same asset on another. Hedged "
        "pairs cancel each other's market risk while each account keeps its own chance of "
        "passing, which is why firms prohibit them. troid cannot see connected accounts.",
      "funded_stage": "Trader Stage limits depend on the path (help centre, Challenge & Trader "
        "Stage): after the 1-Step 4% daily / 6% max, after the Express 3% / 3%, after the "
        "2-Step 5% / 8%, each with an 80% split; Instant 3% / 6% with a 60% split; leverage "
        "1:5 on each. After Flex 4% / 4%, leverage 1:5 (home page, Challenge Plans, read 2026-12-29); "
        "its split is pending, since no document states it. " + FIRM_RULES["trader_stage_rule"] + " " + FIRM_RULES["payout_review"],
      "concentration": "Bitfunded counts margin across the whole account, not one trade at a time "
        "(Restricted Trading Practices s.3). " + FIRM_RULES["concentration_limit"] + " Another is "
        "four positions of 2,000 USDT each, open at once on a 10,000 USDT account: 80% (s.2). The page "
        "also warns against several highly correlated positions (s.2). It heads its penalty steps 2-Step & "
        "1-Step and Instant Funding: which apply to the Express, to Flex, or to an account funded after a "
        "challenge, troid hasn't recorded. It doesn't define exposure; troid reads it as margin posted.",
      "payouts": "Bitfunded's payouts, by product. " + FIRM_RULES["payouts_note"] + " On Instant "
        "no single pair may make up 60% or more of the period's net profit: one that does brings a 50% "
        "penalty on the withdrawable profit. " + FIRM_RULES["payout_review"],
      "kyc": "Bitfunded's identity checks (Terms 5.4; help centre, How to withdraw?). " + FIRM_RULES["kyc"],
      "earlier_challenges": "Bitfunded's Terms on a challenge already bought. " + FIRM_RULES["earlier_challenges"],
      "restricted_practices": "Bitfunded prohibits (Terms 9.1): " + FIRM_RULES["prohibited_strategies"] + ". troid can't "
        "see most of these in a trade plan, so it can't check them. What a breach can bring is under the topics "
        "funded_stage and payouts.",
    }
    if t not in lib:
        return {"error": f"unknown topic. options: {', '.join(sorted(lib))}"}
    return {"topic": t, "explanation": lib[t],
            "tier": "DERIVED or SOURCED — run verify_claims.py in the repo to reproduce.",
            **({"sources": [f"{RULE_SOURCES[k]}, read {READ_ON.get(k, RULES_READ)}" for k in TOPIC_RULES[t]]} if t in TOPIC_RULES else {})}


@mcp.tool()
def asset_cost(price: float, atr: float, atr_multiple: float = 1.5,
               risk: float = 500.0, leverage: float = 5.0, side: str = "long") -> dict:
    """What a given asset costs you to trade, from its price and ATR.

    Fee drag depends only on stop distance as a percentage of price, and slightly on the
    side (the exit fee is charged at the stop, below entry on a long, above it on a short)
    — the instrument is irrelevant. But with ATR-based stops the asset's normalised
    volatility sets that percentage, so the asset decides your drag indirectly. Works on
    any instrument the firm lists, crypto or otherwise.

    side: "long" or "short", priced at entry = price.
    """
    s = _side(side)
    bad = _bad_figures(side, price=price, atr=atr, atr_multiple=atr_multiple, risk=risk, leverage=leverage)
    if not bad and s > 0 and atr_multiple * atr >= price:
        bad = [f"atr_multiple x atr must be under the price on a long (got {atr_multiple * atr:.15g}): the stop would be at zero or below"]
    if bad:
        return {"error": "; ".join(bad)}
    atr_pct = atr / price * 100
    stop_dist = atr_multiple * atr
    stop_frac = stop_dist / price
    stop = price - s * stop_dist
    fee_unit = FEE_PER_SIDE * (price + stop)          # fee x (entry + stop), as size_trade prices it
    qty = risk / (stop_dist + fee_unit)
    notional = qty * price
    drag = fee_unit / (stop_dist + fee_unit) * 100
    # the stop fraction x at which drag is D = 5%: f(2 - s*x)(1 - D) = D*x, so x = 2f(1 - D) / (D + s*f(1 - D))
    min_stop_5 = 2 * FEE_PER_SIDE * 0.95 / (0.05 + s * FEE_PER_SIDE * 0.95)
    return {
        "atr_pct_of_price": round(atr_pct, 3),
        "stop_pct": round(stop_frac * 100, 3),
        "fee_drag_pct_of_risk": round(drag, 2),
        "quantity": round(qty, 8),
        "notional": round(notional, 2),
        "margin": round(notional / leverage, 2),
        "min_atr_multiple_for_5pct_drag": round(min_stop_5 / (atr / price), 2),
        "note": (f"A {stop_frac*100:.2f}% stop hands {drag:.1f}% of your risk to fees. "
                 f"Keep drag under 5% by stopping wider than {min_stop_5*100:.2f}% of "
                 f"price, which on this asset is {min_stop_5/(atr/price):.2f}x ATR."),
    }


@mcp.tool()
def list_profiles() -> dict:
    """List the challenge rule sets troid models, with the crossover for each."""
    out = {}
    for k, p in PROFILES.items():
        cross = (1 - p["maxloss"] / 100) + p["daily"] / 100
        out[k] = {"name": p["name"], "daily_loss_pct": p["daily"],
                  "max_loss_pct": p["maxloss"], "profit_target_pct": p["target"],
                  "min_trading_days": p["min_days"],
                  "crossover_pct_of_quota": round(cross * 100, 2),
                  "room_before_max_loss_binds_pct": round((1 - cross) * 100, 2)}
    out["_note"] = ("Express is the tightest structure (3% daily, 3% maximum: its crossover is the starting "
                    "balance). Instant (3%, 6%) and Flex (4%, 4%: its crossover is the starting balance too) come next, "
                    "neither tighter than the other in both limits, then the 1-Step (4%, 6%, the highest target). Sizing "
                    "that clears a structure clears one no tighter in either limit, on the same account.")
    return out


if __name__ == "__main__":
    mcp.run()
