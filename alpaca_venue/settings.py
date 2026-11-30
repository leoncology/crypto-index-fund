"""Settings for the Alpaca experiment only. config.py (the Coinbase fund) is not touched.

The folder is named alpaca_venue, not alpaca, so it can never clash with the
official alpaca-py library (which also imports as "alpaca") if it is installed later.
"""

import config

# Every Alpaca output lives under its own folder, so the Coinbase results are never overwritten
ALPACA_RESULTS_DIR = config.RESULTS_DIR / "alpaca"
ALPACA_PAPER_DIR = ALPACA_RESULTS_DIR / "paper"

# The Alpaca dashboard shows the backtest first; there is no Alpaca paper or live data yet
ALPACA_DASHBOARD_MODE = "BACKTEST"

# ---- Alpaca costs (checked 2026-11-30) ----
# Tier 1 (under $100k 30-day volume) from https://alpaca.markets/support/crypto-maker-taker-gmt-faq
ALPACA_TAKER_FEE = 0.0025   # 0.25% taker, the base case (the backtest trades at the close like a market order)
ALPACA_MAKER_FEE = 0.0015   # 0.15% maker, kept for a later sensitivity run
# Alpaca sets a minimum per coin in coin units (e.g. BTC 0.0001), readable only with a key.
# UNVERIFIED placeholder: $10 per order, the figure the spec quotes for Alpaca (05_execution_and_risk.md).
ALPACA_MIN_ORDER_USD = 10.0
# Sensitivity: the same run if the real minimum turns out to be about $1
ALPACA_MIN_ORDER_USD_LOW = 1.0

# Port for the Alpaca dashboard, so it can run next to the original on 8501
ALPACA_DASHBOARD_PORT = 8502
