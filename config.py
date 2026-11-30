"""All tunable settings live here. Logic files import from this file."""

from pathlib import Path

# Folder that holds this file = the project root
PROJECT_ROOT = Path(__file__).resolve().parent

# --- API safety guardrails ---
DRY_RUN = True          # True = only print planned calls, never hit the network
MAX_API_CALLS = 20      # hard cap of real calls per run; raises RuntimeError when hit
SLEEP_SECONDS = 1.0     # pause between real calls so we don't hammer the API

# --- Folders ---
RAW_CACHE_DIR = PROJECT_ROOT / "data" / "raw"      # raw API responses (.json), never edited
CLEAN_DATA_DIR = PROJECT_ROOT / "data" / "clean"   # cleaned tables (.csv)
LOG_DIR = PROJECT_ROOT / "logs"                    # api_calls.csv lives here
RESULTS_DIR = PROJECT_ROOT / "results"             # reports and backtest outputs

# --- Dates (fixed text, never "today", so API cache keys never change) ---
DATA_START = "2019-07-01"       # first day of data we pull (12 months of seasoning before the backtest)
BACKTEST_START = "2020-07-01"   # first rebalance date of the backtest
BACKTEST_END = "2026-10-31"     # last day of data and of the full test period
HOLDOUT_MONTHS = 12             # last 12 months (2025-11-01 to 2026-10-31) are kept untouched until Task 8
SEASONING_MONTHS = 12           # a coin needs 12+ months of history before it can enter the universe

# --- Universe ---
UNIVERSE_POOL_SIZE = 100        # screen 1: top 100 by circulating market cap
SCORING_POOL_SIZE = 30          # Decision B: after all screens keep only the top 30 by market cap
VOLUME_WINDOW_DAYS = 30         # days used for "average daily USD volume"
MIN_AVG_DAILY_VOLUME_USD = 10_000_000  # screen 5: minimum 30-day average daily USD volume ($10M, Leon's choice 2026-11-14)

UNIVERSE_ALWAYS_KEEP_SYMBOLS = ["BTC", "ETH"]  # screen 2 never drops these (spec: "BTC and ETH stay in")
# Extra staked/wrapped tickers to drop in screen 2 (Blockworks has no "staked" flag). Spelled as in
# assets.csv; build_universe.py compares them in upper case, so case does not matter.
UNIVERSE_EXCLUDE_SYMBOLS = ["MSOL", "cbeth", "jitosol", "lseth"]  # Marinade SOL, Coinbase staked ETH, Jito SOL, Liquid staked ETH
VOLUME_DIST_THRESHOLDS = [1e6, 5e6, 1e7, 2.5e7, 5e7, 1e8]  # sample volume floors (USD/day) shown in the
                                                            # volume distribution table, to help pick the screen-5 threshold

# --- Scoring ---
SCORE_WEIGHT_TURNOVER = 0.50    # weight of the turnover (volume / market cap) score
SCORE_WEIGHT_MCAP = 0.50        # weight of the market-cap score

# --- Portfolio and weights ---
PORTFOLIO_SIZE = 10             # coins held
BUFFER_RANK = 15                # an incumbent is kept while its rank is 15 or better
WEIGHT_FLOOR = 5                # added to every (score - lowest score) so the lowest coin keeps a nonzero weight
WEIGHT_CAP = 0.20               # no coin above 20% of the portfolio

# --- Trading rules and costs ---
STARTING_CAPITAL_USD = 100.0    # money at the start of the backtest
REBALANCE_DAY = 1               # rebalance on the 1st of each month
MIN_TRADE_USD = 2.0             # skip any trade smaller than $2
MAKER_FEE = 0.0050              # 0.50% Coinbase Advanced maker fee (sensitivity case)
TAKER_FEE = 0.0090              # 0.90% Coinbase Advanced taker fee (base case)
SLIPPAGE_LARGE = 0.0010         # 0.10% slippage for large coins (placeholder, unverified)
SLIPPAGE_SMALL = 0.0030         # 0.30% slippage for smaller coins (placeholder, unverified)
# Rule for "large" (Leon's decision, Task 5): a coin whose circulating market-cap rank among ALL coins
# in marketcap_daily.csv, at the prior-day close before the rebalance, is 10 or better pays
# SLIPPAGE_LARGE; every other coin pays SLIPPAGE_SMALL.
SLIPPAGE_LARGE_MAX_RANK = 10

# --- Backtest engine (Task 5) ---
PRE_HOLDOUT_END = "2025-10-31"  # default backtest end; the script refuses to go later without --holdout
COST_MULTIPLIER = 1.0           # scales fees AND slippage together (2.0 = the "2x costs" sanity check)
EXECUTION_PRICE_FIELD = "close" # trades on the 1st fill at that day's close (decision used the day before's close)
EQUAL_WEIGHT_SIZE = 10          # equal-weight benchmark: the 10 largest coins by market cap in the eligible pool
BTC_SYMBOL = "BTC"              # symbol used to find BTC in assets.csv for the buy-and-hold benchmark
SP500_FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=SP500"  # public, no key
SP500_FILE = CLEAN_DATA_DIR / "sp500_fred.csv"  # downloaded once, then always read from disk

# --- Metrics (Task 6) ---
RISK_FREE_RATE = 0.0              # yearly risk-free rate used in Sharpe and Sortino (0% = ignore cash interest)
SP500_TRADING_DAYS_PER_YEAR = 252 # the S&P 500 trades about 252 days a year (crypto trades all 365)
SUB_PERIODS = [                   # (label, first day, last day), both days included; all before the holdout
    ("2020-21", "2020-07-01", "2021-12-31"),
    ("2022", "2022-01-01", "2022-12-31"),
    ("2023 to Oct 2025", "2023-01-01", "2025-10-31"),
]

# --- Research modules (all OFF; test one at a time in Task 7) ---
# Each can also be switched on for one run from the command line of backtest/run_backtest.py
# (--momentum factor|filter, --vol-weights, --corr-filter), so these stay at baseline (False).
# Module code: research/signals.py. Comparison runs: backtest/run_modules.py.
USE_MOMENTUM = False
MOMENTUM_MODE = "factor"          # "factor" = third scored factor; "filter" = drop coins with momentum < 0
MOMENTUM_LOOKBACK_DAYS = 90       # trailing return window in days (spec: 90, also test 30 and 180)
# Factor weights when momentum is a third factor. ASSUMPTION: the spec gives none; one third each,
# not yet confirmed by Leon. They must add up to 1.
MOMENTUM_SCORE_WEIGHTS = {"turnover": 1 / 3, "mcap": 1 / 3, "momentum": 1 / 3}

USE_VOL_ADJUSTED_WEIGHTS = False
VOL_LOOKBACK_DAYS = 60            # weight proportional to 1 / annualized volatility of the last 60 daily returns
VOL_MIN_RETURNS = 45              # fewer daily returns than this in the window -> volatility unknown

USE_CORRELATION_FILTER = False
CORR_LOOKBACK_DAYS = 90           # correlation of daily returns over the last 90 days
CORR_THRESHOLD = 0.85             # swap a pick whose correlation to the other picks is above this (also test 0.90)
CORR_MIN_RETURNS = 60             # fewer shared daily returns than this -> correlation unknown

# --- Data pull settings ---
COINBASE_EARLIEST = "2015-01-01"    # Coinbase USD trading began around 2015; listing search starts here
BLOCKWORKS_TOP_N = 400              # candidate set for the market-cap pull: today's top 400 by rank
BLOCKWORKS_EXTRA_SYMBOLS = ["LUNC", "FTT"]  # crashed coins added if not already in the top 400
BLOCKWORKS_BATCH_SIZE = 10          # Blockworks allows at most 10 coins per request
BLOCKWORKS_MAX_POINTS = 9000        # Blockworks allows at most 9,000 points per request

# --- Data update after BACKTEST_END (Task 9; data/pull_blockworks_update.py) ---
# The history pull above stays fixed at DATA_START..BACKTEST_END so its cache keys never change.
# The update pulls only the days after each coin's last cached day and lists every request it
# made in this file, so data/build_clean_tables.py can add those days on a rebuild.
BLOCKWORKS_UPDATE_MANIFEST = PROJECT_ROOT / "data" / "blockworks_update_requests.csv"
UPDATE_MODELS = ["asset-marketcap", "asset-price"]  # supply is only used by quality checks; add it with --with-supply
UPDATE_ACTIVE_DAYS = 30           # skip coins whose data stopped more than 30 days before the last cached day (dead feeds)
BLOCKWORKS_CALLS_PER_HOUR = 25    # observed rate limit of this account (resets on the hour); used to estimate hours

# --- Paper trading (Task 9; paper/run_rebalance.py) ---
# ---- live trading (live\run_live_rebalance.py). Real money. Orders are sent only when Leon runs it with --live. ----
LIVE_MODE = "LIVE"                          # value of the "mode" column for real fills in results/trades.csv
LIVE_DIR = RESULTS_DIR / "live"             # the live fund's own state, apart from paper and backtest
# The fund's cash is ALL the USD available in Coinbase on each run (Leon, 2026-11-17): deposit more and it joins the fund.
LIVE_ORDER_WAIT_MINUTES = 10                # how long a post-only order may rest before what is left is cancelled
LIVE_POLL_SECONDS = 15                      # how often to ask Coinbase whether the orders have filled
LIVE_CASH_BUFFER = 0.015                    # share of cash kept back from buys so fees never overdraw the fund
LIVE_MAX_ORDER_SHARE = 0.35                 # safety stop: refuse to run if any single order is over 35% of the fund (weights cap at 20%)
AUTO_REBALANCE_MAX_CALLS = 80              # paper\monthly_run.py refuses to pull if the update plans more Blockworks calls than this
PAPER_MODE = "PAPER"                       # value of the "mode" column for paper rows in results/trades.csv
PAPER_STATUS = "intended"                   # paper trades are intended, never filled (no orders are placed)
PAPER_DIR = RESULTS_DIR / "paper"           # paper portfolio state lives here, apart from the backtest files
PAPER_STARTING_CASH_USD = 100.0             # the paper portfolio starts as $100 of USD cash

# --- Dashboard (Task 10; app.py and the dashboard/ folder) ---
# Which portfolio the dashboard shows. One of "BACKTEST", "PAPER", "LIVE".
# To switch: change this line, save, and reload the page in the browser (or restart the app).
#   BACKTEST = the baseline backtest files in results/ (2020-07-01 to 2025-10-31)
#   PAPER    = the paper portfolio in results/paper/ plus PAPER rows in results/trades.csv
#   LIVE     = no data and no code exist for it; the app only shows the LIVE badge and empty states
DASHBOARD_MODE = "BACKTEST"
DASHBOARD_DRIFT_THRESHOLD_PP = 2.0                   # default drift threshold in percentage points (|current - target|)
DASHBOARD_DRIFT_THRESHOLD_OPTIONS = [1.0, 2.0, 3.0, 5.0]  # choices in the Holdings page's Drift threshold select
BLOCKWORKS_MONTHLY_REQUEST_LIMIT = 2500              # monthly request budget (spec 06 figure; the real plan limit is unconfirmed)
DASHBOARD_BUDGET_WARN_SHARE = 0.90                   # budget numbers turn red at 90% used
DASHBOARD_STALE_HOURS = 36                           # "Last refresh" turns amber "(stale)" after this many hours
DASHBOARD_DRY_RUN_TIMEOUT_SECONDS = 180              # give up on the refresh dry run after this long
DASHBOARD_REFRESH_STATUS_FILE = LOG_DIR / "dashboard_refresh_status.json"  # progress of a refresh started in the app
DASHBOARD_REFRESH_LOG_FILE = LOG_DIR / "dashboard_refresh.log"             # printed output of that refresh

# --- Data quality checks ---
QC_MCAP_TOLERANCE = 0.05     # flag days where market cap differs from price x circulating supply by more than 5%
QC_EXTREME_MOVE = 0.50       # flag one-day close-to-close moves larger than +/-50%
QC_COVERAGE_DATES = ["2019-07-01", "2020-06-30"]  # dates where we count coins with market-cap data
