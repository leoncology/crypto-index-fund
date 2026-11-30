"""Task 5: monthly backtest engine for the crypto index fund.

Spec: .md/04_backtest_rules.md, .md/01_strategy_fund_spec.md, output columns from
.md/06_mvp_dashboard.md, plus the decisions in PLAN.md (these win over the spec).

What it does, once a month on the 1st (date D):
  1. DECIDE with data up to the close of D-1 only: take the coins that pass every universe
     screen on D (universe_monthly.csv), give each its market cap at D-1 and its average daily
     USD volume over D-30..D-1, score them (scoring/score.py) and pick + weight the top 10
     (weights/weights.py, buffer rule included).
  2. EXECUTE on D at D's close: sells first, then buys, with taker fee + slippage on traded
     notional only. Trades under $2 or under the Coinbase venue minimum are skipped; the
     money stays in USD cash.
  Every day the portfolio is valued at that day's close.

Benchmarks (same $100 start, same date range):
  - BTC buy-and-hold: buy BTC on the first day with the same fee + slippage, then hold.
  - Equal-weight top 10: on each rebalance, the 10 largest coins by market cap (at D-1) among the
    coins that pass all screens, equally weighted, rebalanced monthly with the same costs and $2 rule.
  - S&P 500: FRED series SP500 (index level, NOT total return: dividends are left out, so this
    benchmark is a little too low). No costs.

ASSUMPTIONS (read these before trusting a number):
  A1  Lookahead: decision inputs are cut at D-1 (a check raises an error if any row dated D or
      later is used). Execution is at D's CLOSE (config.EXECUTION_PRICE_FIELD), a full day after
      the data the decision used. Blockworks daily rows are stamped 00:00 UTC, so the row dated
      D-1 closes at midnight UTC between D-1 and D.
  A2  Universe membership on D is taken as-is from universe_monthly.csv (built by
      universe/build_universe.py from prior-day data). This file does not re-check the screens.
  A3  Survivorship: the candidate coins are today's top 400 plus LUNC and FTT, and Coinbase lists
      only current products. Coins that died AND left Coinbase before 2026 are missing, so results
      are likely somewhat too good.
  A4  Costs: fee = fee_rate x notional; slippage is built into the fill price
      (buy fills at close x (1 + s), sell at close x (1 - s)). Both are multiplied by the cost
      multiplier. s = 0.10% if the coin's market-cap rank among ALL coins in marketcap_daily at
      D-1 is <= 10, else 0.30% (Leon's rule). A coin with no market cap at D-1 counts as smaller.
      The fee and slippage figures are placeholders from the spec and are unverified.
  A5  Cash: target dollars = weight x portfolio value at D's close. Because fees come on top, the
      buys would need slightly more cash than exists, so all buys are scaled down by one common
      factor until they fit the cash on hand. Cash never goes negative; a little stays in USD.
  A6  Minimum trade: a trade is skipped if its dollar size is under config.MIN_TRADE_USD ($2,
      reason "under $2") or under the coin's quote_min_size (reason "below venue minimum").
      This also applies to sells: a coin that left the universe but is worth under $2 cannot be
      sold, so it stays held (as "dust") and the sale is retried every month.
  A7  A coin missing a close price on D cannot be bought that month (it is dropped before
      weighting). A HELD coin missing a price is valued, and if needed sold, at its last known
      close; the run prints a warning when that happens (stale price = possible fiction).
  A8  A coin that passes the screens but has no market cap at D-1 or no volume in D-30..D-1 is
      dropped before scoring (printed as a warning).
  A9  Equal-weight benchmark: with k < 10 eligible coins it holds k coins at 1/k each.
  A10 S&P 500: the S&P has no weekend or holiday values. Those days use the last known close
      (forward fill), so the line is flat over weekends. The S&P closes at 4 pm New York time,
      a few hours before the crypto UTC close; that gap is ignored.
  A11 holdings.csv has one block per rebalance date (after trades) plus one for the last day,
      including a "USD" row for cash. trades.csv timestamps are the trade date (YYYY-MM-DD, the
      close of that UTC day). Rows in an existing trades.csv with a mode other than BACKTEST
      (for example PAPER rows from Task 9) are kept; old BACKTEST rows are replaced.
  A12 The equal-weight benchmark has no column in the dashboard schema, so it goes to its own
      file: equal_weight_value.csv (date, eqw_top10_value_usd).
  A13 portfolio_value.csv and equal_weight_value.csv start with a row dated the day BEFORE the
      start (e.g. 2020-06-30) where every line is $100 (all cash, S&P rebased to that day's last
      close). The first day's fees and slippage are then a real return in the metrics. All other
      rows are the value at each day's close, after that day's trades.

Run (real data, default end 2025-10-31, base-case costs):
    .\\.venv\\Scripts\\python.exe backtest\\run_backtest.py
Sensitivity runs (later tasks), written to their own folder so the base case is not overwritten:
    .\\.venv\\Scripts\\python.exe backtest\\run_backtest.py --fee-rate 0.005 --results-dir results\\maker
    .\\.venv\\Scripts\\python.exe backtest\\run_backtest.py --cost-multiplier 2 --results-dir results\\costs_2x
Research modules (Task 7; all OFF in config.py; logic and assumptions in research/signals.py).
Each switches on for one run only, and must write to its own folder:
    .\\.venv\\Scripts\\python.exe backtest\\run_backtest.py --momentum factor --momentum-days 90 --results-dir results\\modules\\mom_factor_90
    .\\.venv\\Scripts\\python.exe backtest\\run_backtest.py --momentum filter --momentum-days 90 --results-dir results\\modules\\mom_filter_90
    .\\.venv\\Scripts\\python.exe backtest\\run_backtest.py --vol-weights --results-dir results\\modules\\vol_weight_60
    .\\.venv\\Scripts\\python.exe backtest\\run_backtest.py --corr-filter --corr-threshold 0.85 --results-dir results\\modules\\corr_085
  backtest\\run_modules.py runs every variant and writes results\\modules_report.md.
Download (once) and check the S&P 500 file only:
    .\\.venv\\Scripts\\python.exe backtest\\run_backtest.py --download-sp500-only
The holdout (2025-11-01 onward) is refused unless --holdout is passed (Task 8 only).
"""

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import requests

# Let this file find config.py, scoring/ and weights/ in the project root when run from anywhere
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import config  # noqa: E402
from scoring.score import score_universe  # noqa: E402
from weights.weights import target_weights  # noqa: E402

# =====================================================================================
# INPUT COLUMN NAMES. Every column this script reads is named here and nowhere else.
# If a table comes out with different names, fix them in this block only.
# =====================================================================================
# data/clean/universe_monthly.csv (written by universe/build_universe.py; names checked 2026-11-14).
# Only these three columns are read; its market_cap and avg_volume_30d are recomputed here
# from the clean tables with the same prior-day rule.
UNIVERSE_COLS = {
    "date": "rebalance_date",  # rebalance date, YYYY-MM-DD (the 1st of the month)
    "asset_id": "asset_id",    # Blockworks asset ID
    "passes": "in_universe",   # True = passes ALL screens incl. the top-30 cut (Decision B)
}
# The three tables below are written by data/build_clean_tables.py (names checked 2026-11-14:
# Blockworks field names with "-" turned into "_", e.g. circulating-marketcap -> circulating_marketcap)
# data/clean/marketcap_daily.csv
MCAP_COLS = {"date": "date", "asset_id": "asset_id", "mcap": "circulating_marketcap"}
# data/clean/prices_daily.csv (volume is USD volume)
PRICE_COLS = {"date": "date", "asset_id": "asset_id", "close": "close", "volume": "volume"}
# data/clean/assets.csv (coinbase_product is filled only for the asset that won the ticker match)
ASSET_COLS = {"asset_id": "asset_id", "symbol": "symbol", "product": "coinbase_product"}
# data/clean/coinbase_listings.csv
LISTING_COLS = {"product": "product_id", "min_size": "quote_min_size"}
# =====================================================================================

MODE = "BACKTEST"   # value of the "mode" column in trades.csv
DUST = 1e-12        # unit amounts below this count as zero (float leftovers)
DUST_USD = 1e-9     # dollar changes below this are float rounding, never a trade
TRADE_COLUMNS = ["timestamp", "coin", "side", "qty", "price_usd", "fee_usd",
                 "status", "skip_reason", "mode"]
HOLDING_COLUMNS = ["date", "coin", "units", "price_usd", "value_usd", "weight", "target_weight"]


# ------------------------------------------------------------------ S&P 500
def load_sp500(path: Path, allow_download: bool = True) -> pd.Series:
    """Return the S&P 500 level as a Series indexed by date (trading days only).

    The FRED file is downloaded ONCE to `path`; if the file exists it is always read from disk
    and no network call is made. (ApiClient is not used because it expects JSON responses.)
    """
    path = Path(path)
    if not path.exists():
        if not allow_download:
            raise FileNotFoundError(f"S&P 500 file missing and downloads are off: {path}")
        print(f"Downloading S&P 500 from FRED (one time) -> {path}")
        resp = requests.get(config.SP500_FRED_URL, timeout=30)  # public CSV, no key, no headers
        resp.raise_for_status()  # stop on an HTTP error instead of saving an error page
        if not resp.text.lstrip().lower().startswith(("observation_date", "date")):
            raise RuntimeError("FRED reply does not look like the SP500 CSV; not saved.")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(resp.text, encoding="utf-8")
    raw = pd.read_csv(path)
    date_col = raw.columns[0]  # FRED calls it "observation_date" (older files: "DATE")
    # Missing days come as "." or blank; to_numeric turns them into NaN, which we drop
    level = pd.to_numeric(raw["SP500"], errors="coerce")
    sp = pd.Series(level.values, index=pd.to_datetime(raw[date_col])).dropna().sort_index()
    return sp


# ------------------------------------------------------------------ loading
def read_inputs(clean_dir: Path, universe_file: Path, listings_file: Path):
    """Read the clean tables and turn them into date x coin grids (one column per asset_id)."""
    mcap = pd.read_csv(clean_dir / "marketcap_daily.csv")
    px = pd.read_csv(clean_dir / "prices_daily.csv")
    assets = pd.read_csv(clean_dir / "assets.csv")
    listings = pd.read_csv(listings_file)
    uni = pd.read_csv(universe_file)

    def grid(df, cols, value_key):
        # Long table -> wide grid: rows = dates, columns = asset IDs
        g = df.pivot_table(index=cols["date"], columns=cols["asset_id"],
                           values=cols[value_key], aggfunc="last")
        g.index = pd.to_datetime(g.index)
        # Fill in every calendar day so "the day before" always exists as a row (missing = NaN)
        return g.reindex(pd.date_range(g.index.min(), g.index.max(), freq="D"))

    panels = {
        "mcap": grid(mcap, MCAP_COLS, "mcap"),
        "close": grid(px, PRICE_COLS, "close"),
        "volume": grid(px, PRICE_COLS, "volume"),
    }
    # Same grid with gaps filled by the last known close: used ONLY to value or sell held coins
    panels["close_ffill"] = panels["close"].ffill()

    # Symbol per asset (for readable output); fall back to the asset ID when missing
    symbols = dict(zip(assets[ASSET_COLS["asset_id"]], assets[ASSET_COLS["symbol"]]))
    # Venue minimum per asset: assets.csv gives the Coinbase product, listings give its minimum
    min_by_product = dict(zip(listings[LISTING_COLS["product"]], listings[LISTING_COLS["min_size"]]))
    venue_min = {a: min_by_product.get(p) for a, p in
                 zip(assets[ASSET_COLS["asset_id"]], assets[ASSET_COLS["product"]])}
    # Assets that have a Coinbase USD product (used to pick the real BTC among look-alike tickers)
    on_coinbase = set(assets.loc[assets[ASSET_COLS["product"]].notna(), ASSET_COLS["asset_id"]])

    # Universe: keep only rows that pass every screen. The flag may be written as True/1/"yes".
    passes = uni[UNIVERSE_COLS["passes"]].astype(str).str.strip().str.lower().isin(["true", "1", "yes"])
    # Every date in the file gets an entry, even one where no coin passes (empty list = all cash)
    eligible = {pd.Timestamp(d): [] for d in uni[UNIVERSE_COLS["date"]].unique()}
    for d, g in uni[passes].groupby(UNIVERSE_COLS["date"]):
        eligible[pd.Timestamp(d)] = list(g[UNIVERSE_COLS["asset_id"]])
    return panels, symbols, venue_min, eligible, on_coinbase


# ------------------------------------------------------------------ point-in-time inputs
def as_of_prior_day(panel: pd.DataFrame, day: pd.Timestamp, days_back: int = 1) -> pd.DataFrame:
    """Rows from day-days_back to day-1 (inclusive). Nothing dated `day` or later can leak in."""
    window = panel.loc[day - pd.Timedelta(days=days_back): day - pd.Timedelta(days=1)]
    # Lookahead guard: if this ever fails, a decision would see same-day data
    assert window.empty or window.index.max() < day, "lookahead: data from the decision day used"
    return window


def decision_table(panels, day, coins):
    """Market cap at D-1 and average daily USD volume over D-30..D-1 for `coins`."""
    mcap_prev = as_of_prior_day(panels["mcap"], day)
    vol_win = as_of_prior_day(panels["volume"], day, config.VOLUME_WINDOW_DAYS)
    rows = []
    for c in coins:
        m = mcap_prev[c].iloc[-1] if (c in mcap_prev and len(mcap_prev)) else float("nan")
        v = vol_win[c].mean() if c in vol_win else float("nan")  # mean skips missing days
        rows.append({"asset_id": c, "market_cap": m, "avg_volume_30d": v})
    return pd.DataFrame(rows, columns=["asset_id", "market_cap", "avg_volume_30d"])


def slippage_rates(panels, day, coins, mult):
    """Slippage per coin: large (rank <= 10 among all coins at D-1) or smaller. Times the multiplier."""
    prev = as_of_prior_day(panels["mcap"], day)
    if prev.empty:
        ranks = pd.Series(dtype=float)
    else:
        row = prev.iloc[-1]
        ranks = row[row > 0].rank(ascending=False, method="first")  # 1 = largest market cap
    out = {}
    for c in coins:
        large = c in ranks.index and ranks[c] <= config.SLIPPAGE_LARGE_MAX_RANK
        out[c] = (config.SLIPPAGE_LARGE if large else config.SLIPPAGE_SMALL) * mult
    return out


# ------------------------------------------------------------------ target rules
def strategy_targets(panels, eligible, day, incumbents, warnings):
    """Strategy: score the eligible coins, pick 10 with the buffer, score-weight with the cap."""
    scored = scored_table(panels, eligible, day, warnings)
    weights_table, _cash = target_weights(scored, incumbents)
    return dict(zip(weights_table["asset_id"], weights_table["weight"]))


def scored_table(panels, eligible, day, warnings):
    """The scored universe on `day` (decision inputs at D-1, A7/A8 drops applied).
    Shared by the baseline strategy and the research modules (Task 7)."""
    coins = eligible.get(day)
    if coins is None:
        raise ValueError(f"universe file has no rows for rebalance date {day.date()}")
    table = decision_table(panels, day, coins)
    # A8: drop coins we cannot score
    bad = table[(~(table["market_cap"] > 0)) | table["avg_volume_30d"].isna()]
    for c in bad["asset_id"]:
        warnings.append(f"{day.date()} {c}: no market cap at D-1 or no volume in window, not scored")
    table = table.drop(bad.index)
    # A7: a coin with no close on D cannot be bought, so it is not offered to the selection
    close_today = panels["close"].loc[day] if day in panels["close"].index else pd.Series(dtype=float)
    no_px = [c for c in table["asset_id"] if pd.isna(close_today.get(c))]
    for c in no_px:
        warnings.append(f"{day.date()} {c}: no close price on the trade day, not bought")
    table = table[~table["asset_id"].isin(no_px)]
    return score_universe(table)


# ------------------------------------------------------------------ research modules (Task 7)
def module_settings(momentum="off", momentum_days=None, vol_weights=False, corr_filter=False,
                    corr_threshold=None):
    """One dict holding which research modules are on and their parameters (defaults: config)."""
    return {
        "momentum": momentum,  # "off", "factor" or "filter"
        "momentum_days": momentum_days or config.MOMENTUM_LOOKBACK_DAYS,
        "momentum_weights": config.MOMENTUM_SCORE_WEIGHTS,
        "vol_weights": bool(vol_weights),
        "vol_days": config.VOL_LOOKBACK_DAYS,
        "vol_min_returns": config.VOL_MIN_RETURNS,
        "corr_filter": bool(corr_filter),
        "corr_days": config.CORR_LOOKBACK_DAYS,
        "corr_threshold": corr_threshold if corr_threshold is not None else config.CORR_THRESHOLD,
        "corr_min_returns": config.CORR_MIN_RETURNS,
    }


def modules_on(mods):
    """True if any research module is switched on."""
    return mods is not None and (mods["momentum"] != "off" or mods["vol_weights"] or mods["corr_filter"])


# Extra days of closes fetched before each signal window, so a short gap of missing days at the
# start of a window can be bridged with the last known close (momentum only, see research M1)
SIGNAL_PAD_DAYS = 10


def make_module_targets(mods, names, module_log):
    """Return a target rule with the same inputs as strategy_targets, with the modules in `mods`.

    Order of steps on each rebalance date (only the switched-on steps run):
      score (baseline) -> momentum (third factor, or drop momentum < 0) -> selection with buffer
      -> correlation filter (swap picks) -> weights (inverse volatility, or baseline score-weights)
    Every signal reads closes up to D-1 only (as_of_prior_day checks this).
    One row per date goes into module_log (what each module did), for the report.
    """
    # Imported here so the baseline path does not depend on the research code
    from research import signals as sig
    from weights.weights import score_weights, select_holdings

    longest = max(mods["momentum_days"], mods["vol_days"], mods["corr_days"]) + 1 + SIGNAL_PAD_DAYS

    def choose(panels, eligible, day, incumbents, warnings):
        scored = scored_table(panels, eligible, day, warnings)
        closes = as_of_prior_day(panels["close"], day, longest)  # rows D-longest .. D-1 only
        entry = {"date": str(day.date())}
        if mods["momentum"] != "off" and len(scored):
            mom = sig.trailing_return(closes, mods["momentum_days"])
            entry["momentum_missing"] = int(scored["asset_id"].map(mom).isna().sum())
            if mods["momentum"] == "factor":
                w = mods["momentum_weights"]
                scored = sig.add_momentum_score(scored, mom, w["turnover"], w["mcap"], w["momentum"])
            else:
                before = set(scored["asset_id"])
                scored = sig.drop_negative_momentum(scored, mom)
                dropped = sorted(names.get(a, a) for a in before - set(scored["asset_id"]))
                entry["momentum_dropped"] = " ".join(dropped)
                entry["coins_left"] = len(scored)
        selected = select_holdings(scored, incumbents)
        if mods["corr_filter"] and len(selected) > 1:
            rets = sig.daily_returns(closes, mods["corr_days"])
            selected, swaps = sig.apply_correlation_filter(
                selected, scored, rets, mods["corr_threshold"], mods["corr_min_returns"])
            entry["corr_swaps"] = "; ".join(
                f"{names.get(s['out'], s['out'])} ({s['out_corr']:.2f}) -> "
                f"{names.get(s['in'], s['in'])} ({s['in_corr']:.2f})" for s in swaps)
            entry["n_swaps"] = len(swaps)
            # Highest remaining correlation among the final picks, to show what the filter left
            final_corr = sig.corr_to_others(rets, list(selected["asset_id"]), mods["corr_min_returns"])
            entry["max_corr_after"] = float(final_corr.max()) if final_corr.notna().any() else np.nan
        if mods["vol_weights"]:
            vol = sig.annualized_volatility(closes, mods["vol_days"], mods["vol_min_returns"])
            wt = sig.inverse_vol_weights(selected["asset_id"], vol, config.WEIGHT_CAP)
            entry["vol_missing"] = int(wt["volatility"].isna().sum())
        else:
            wt, _cash = score_weights(selected)
        entry["n_held"] = len(wt)
        entry["cash_weight"] = max(0.0, 1.0 - float(wt["weight"].sum())) if len(wt) else 1.0
        module_log.append(entry)
        return dict(zip(wt["asset_id"], wt["weight"]))

    return choose


def equal_weight_targets(panels, eligible, day, incumbents, warnings):
    """Benchmark: the 10 largest eligible coins by market cap at D-1, 1/k each (A9)."""
    coins = eligible.get(day)
    if coins is None:
        raise ValueError(f"universe file has no rows for rebalance date {day.date()}")
    table = decision_table(panels, day, coins)
    table = table[table["market_cap"] > 0]
    close_today = panels["close"].loc[day] if day in panels["close"].index else pd.Series(dtype=float)
    table = table[[not pd.isna(close_today.get(c)) for c in table["asset_id"]]]
    # Largest first; ties (rare) keep file order thanks to the stable sort
    top = table.sort_values("market_cap", ascending=False, kind="mergesort").head(config.EQUAL_WEIGHT_SIZE)
    k = len(top)
    return {c: 1.0 / k for c in top["asset_id"]} if k else {}


# ------------------------------------------------------------------ one rebalance
def min_trade_reason(dollars, venue_min):
    """Return why a trade of `dollars` must be skipped, or "" if it may go ahead (A6)."""
    if dollars < config.MIN_TRADE_USD:
        return "under $2"
    if venue_min is not None and not pd.isna(venue_min) and dollars < float(venue_min):
        return "below venue minimum"
    return ""


def execute_rebalance(units, cash, targets, prices, slip, venue_min, fee_rate, date_str, names):
    """Trade from the current holdings to the target weights at `prices`.

    units      dict asset -> units held (changed in place)
    cash       USD cash before trading
    targets    dict asset -> target weight (fraction of portfolio value); missing = 0
    prices     dict asset -> execution price (the close on the trade day)
    slip       dict asset -> slippage rate (already times the cost multiplier)
    venue_min  dict asset -> Coinbase quote_min_size in USD (or None)
    fee_rate   fee as a fraction of notional (already times the cost multiplier)
    Returns (cash after trading, list of trade rows).
    """
    log = []
    value = cash + sum(u * prices[c] for c, u in units.items())  # portfolio value at the close
    coins = sorted(set(units) | set(targets))
    # Dollar change wanted per coin: positive = buy, negative = sell
    wanted = {c: targets.get(c, 0.0) * value - units.get(c, 0.0) * prices[c] for c in coins}
    # A change of less than a billionth of a dollar is float rounding, not a trade: don't log it
    wanted = {c: w for c, w in wanted.items() if abs(w) >= DUST_USD}

    def row(c, side, qty, fill, fee, status, reason):
        return {"timestamp": date_str, "coin": names.get(c, c), "side": side, "qty": qty,
                "price_usd": fill, "fee_usd": fee, "status": status, "skip_reason": reason,
                "mode": MODE}

    # ---- sells first, so their cash can pay for the buys ----
    for c in coins:
        if wanted.get(c, 0.0) >= 0 or units.get(c, 0.0) <= DUST:
            continue
        fill = prices[c] * (1 - slip[c])  # slippage: we receive a bit less than the close
        # Target 0 (left the portfolio or the universe) -> sell every unit; else just the excess
        qty = units[c] if targets.get(c, 0.0) == 0 else min(units[c], -wanted[c] / prices[c])
        notional = qty * fill
        reason = min_trade_reason(notional, venue_min.get(c))
        if reason:
            log.append(row(c, "sell", qty, fill, 0.0, "skipped", reason))
            continue
        fee = fee_rate * notional
        cash += notional - fee
        units[c] -= qty
        if units[c] <= DUST:
            del units[c]  # fully sold
        log.append(row(c, "sell", qty, fill, fee, "filled", ""))

    # ---- buys: drop the ones under the minimum, then scale the rest to fit the cash (A5) ----
    buys = {c: w for c, w in wanted.items() if w > 0}
    skipped = {}
    while True:
        need = sum(buys.values()) * (1 + fee_rate)  # cash needed including fees
        scale = min(1.0, cash / need) if need > 0 else 1.0
        # Any buy that falls under a minimum after scaling is skipped; its money stays in cash
        newly = {c: min_trade_reason(n * scale, venue_min.get(c)) for c, n in buys.items()}
        newly = {c: r for c, r in newly.items() if r}
        if not newly:
            break
        for c, r in newly.items():
            skipped[c] = (buys.pop(c) * scale, r)
    for c, (dollars, reason) in sorted(skipped.items()):
        fill = prices[c] * (1 + slip[c])
        log.append(row(c, "buy", dollars / fill, fill, 0.0, "skipped", reason))
    for c in sorted(buys):
        notional = buys[c] * scale
        fill = prices[c] * (1 + slip[c])  # slippage: we pay a bit more than the close
        qty = notional / fill
        fee = fee_rate * notional
        cash -= notional + fee
        units[c] = units.get(c, 0.0) + qty
        log.append(row(c, "buy", qty, fill, fee, "filled", ""))
    if cash < 0:
        # Only float dust can get here (the scale factor makes buys fit the cash exactly)
        assert cash > -1e-9, f"cash went negative: {cash}"
        cash = 0.0
    return cash, log


# ------------------------------------------------------------------ the monthly loop
def simulate(panels, rebalance_dates, days, choose_targets, fee_rate, mult, names, venue_min,
             warnings, eligible):
    """Run one portfolio day by day. choose_targets(panels, eligible, day, incumbents, warnings)
    gives the target weights on each rebalance date. Returns (daily values, trades, holdings)."""
    units, cash = {}, config.STARTING_CAPITAL_USD
    values, trades, holdings = [], [], []
    rebal = set(rebalance_dates)
    for day in days:
        close_today = panels["close"].loc[day]
        close_ff = panels["close_ffill"].loc[day]
        if day in rebal:
            targets = choose_targets(panels, eligible, day, set(units), warnings)
            coins = set(units) | set(targets)
            prices = {}
            for c in coins:
                if pd.isna(close_today.get(c)):
                    warnings.append(f"{day.date()} {names.get(c, c)}: held, no close today, "
                                    f"last known close used (stale)")
                    prices[c] = close_ff[c]
                else:
                    prices[c] = close_today[c]
            slip = slippage_rates(panels, day, coins, mult)
            cash, log = execute_rebalance(units, cash, targets, prices, slip, venue_min,
                                          fee_rate * mult, str(day.date()), names)
            trades += log
            holdings += holdings_rows(day, units, cash, prices, targets, names)
        # Value at the close; a coin with no close today keeps its last known close
        value = cash + sum(u * close_ff[c] for c, u in units.items())
        values.append(value)
    last = days[-1]
    if last not in rebal:  # final snapshot of what is held on the last day
        prices = {c: panels["close_ffill"].loc[last][c] for c in units}
        holdings += holdings_rows(last, units, cash, prices, {}, names, final=True)
    return pd.Series(values, index=days), trades, holdings


def holdings_rows(day, units, cash, prices, targets, names, final=False):
    """One row per coin held or targeted, plus a USD cash row (A11)."""
    total = cash + sum(u * prices[c] for c, u in units.items())
    rows = []
    for c in sorted(set(units) | set(targets)):
        u = units.get(c, 0.0)
        v = u * prices[c]
        rows.append({"date": str(day.date()), "coin": names.get(c, c), "units": u,
                     "price_usd": prices[c], "value_usd": v, "weight": v / total,
                     # On the last day there is no new target; NaN = "no target set today"
                     "target_weight": float("nan") if final else targets.get(c, 0.0)})
    cash_target = float("nan") if final else max(0.0, 1.0 - sum(targets.values()))
    rows.append({"date": str(day.date()), "coin": "USD", "units": cash, "price_usd": 1.0,
                 "value_usd": cash, "weight": cash / total, "target_weight": cash_target})
    return rows


# ------------------------------------------------------------------ main
def month_starts(start, end):
    """Every REBALANCE_DAY (the 1st) from start to end."""
    first = pd.Timestamp(start)
    dates = pd.date_range(first, pd.Timestamp(end), freq="MS")  # "MS" = month start (the 1st)
    return [d + pd.Timedelta(days=config.REBALANCE_DAY - 1) for d in dates]


def parse_args(argv):
    p = argparse.ArgumentParser(description="Monthly backtest (Task 5).")
    p.add_argument("--start", default=config.BACKTEST_START, help="first rebalance, YYYY-MM-DD")
    p.add_argument("--end", default=config.PRE_HOLDOUT_END, help="last day, YYYY-MM-DD")
    p.add_argument("--holdout", action="store_true",
                   help="allow an end date after PRE_HOLDOUT_END (Task 8 only)")
    p.add_argument("--fee-rate", type=float, default=config.TAKER_FEE,
                   help="fee per trade as a fraction (base 0.009 taker, sensitivity 0.005 maker)")
    p.add_argument("--cost-multiplier", type=float, default=config.COST_MULTIPLIER,
                   help="multiplies fee and slippage (2 = 2x costs)")
    p.add_argument("--clean-dir", type=Path, default=config.CLEAN_DATA_DIR)
    p.add_argument("--universe-file", type=Path, default=None,
                   help="default: <clean-dir>/universe_monthly.csv")
    p.add_argument("--listings-file", type=Path, default=None,
                   help="default: <clean-dir>/coinbase_listings.csv")
    p.add_argument("--results-dir", type=Path, default=config.RESULTS_DIR)
    p.add_argument("--sp500-file", type=Path, default=config.SP500_FILE)
    p.add_argument("--no-download", action="store_true", help="never download the S&P 500 file")
    p.add_argument("--download-sp500-only", action="store_true",
                   help="download the S&P 500 file if missing, print its date range, and stop")
    # ---- research modules (Task 7). Defaults come from config.py, where all are OFF. ----
    p.add_argument("--momentum", choices=["off", "factor", "filter"],
                   default=config.MOMENTUM_MODE if config.USE_MOMENTUM else "off",
                   help="momentum module: third scored factor, or drop coins with momentum < 0")
    p.add_argument("--momentum-days", type=int, default=config.MOMENTUM_LOOKBACK_DAYS,
                   help="momentum lookback in days (spec: 90; also 30 and 180)")
    p.add_argument("--vol-weights", action="store_true", default=config.USE_VOL_ADJUSTED_WEIGHTS,
                   help="weight by 1 / 60-day volatility instead of by score (same 20%% cap)")
    p.add_argument("--corr-filter", action="store_true", default=config.USE_CORRELATION_FILTER,
                   help="swap picks whose correlation to the other picks is above the threshold")
    p.add_argument("--corr-threshold", type=float, default=config.CORR_THRESHOLD,
                   help="correlation filter threshold (spec: 0.85 or 0.90)")
    return p.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)

    if args.download_sp500_only:
        sp = load_sp500(args.sp500_file, allow_download=not args.no_download)
        print(f"S&P 500: {len(sp)} trading days, {sp.index.min().date()} to {sp.index.max().date()}, "
              f"first {sp.iloc[0]:.2f}, last {sp.iloc[-1]:.2f}")
        return None

    start, end = pd.Timestamp(args.start), pd.Timestamp(args.end)
    # Holdout guard: the last 12 months stay untouched unless --holdout is given on purpose
    if end > pd.Timestamp(config.PRE_HOLDOUT_END) and not args.holdout:
        sys.exit(f"Refusing to run: end {end.date()} is after {config.PRE_HOLDOUT_END} (the holdout). "
                 f"Pass --holdout only for the one final holdout run (Task 8).")
    if end > pd.Timestamp(config.BACKTEST_END):
        sys.exit(f"Refusing to run: end {end.date()} is after the data end {config.BACKTEST_END}.")
    if start.day != config.REBALANCE_DAY:
        sys.exit(f"--start must be a rebalance day (day {config.REBALANCE_DAY} of a month)")

    universe_file = args.universe_file or args.clean_dir / "universe_monthly.csv"
    listings_file = args.listings_file or args.clean_dir / "coinbase_listings.csv"
    panels, names, venue_min, eligible, on_coinbase = read_inputs(args.clean_dir, universe_file,
                                                                  listings_file)

    # The daily grids must cover the whole run, otherwise .loc[day] below would fail
    data_end = panels["close"].index.max()
    if data_end < end:
        sys.exit(f"Price data ends {data_end.date()}, before the requested end {end.date()}.")
    days = pd.date_range(start, end, freq="D")
    rebalance_dates = month_starts(start, end)
    warnings = []

    print(f"Backtest {start.date()} to {end.date()} | {len(rebalance_dates)} rebalances | "
          f"fee {args.fee_rate:.4%} x{args.cost_multiplier} | slippage "
          f"{config.SLIPPAGE_LARGE:.2%}/{config.SLIPPAGE_SMALL:.2%} x{args.cost_multiplier}")

    # ---- research modules (Task 7): with all OFF the baseline rule is used unchanged ----
    mods = module_settings(args.momentum, args.momentum_days, args.vol_weights, args.corr_filter,
                           args.corr_threshold)
    module_log = []
    if modules_on(mods):
        rule = make_module_targets(mods, names, module_log)
        print("Research modules ON: "
              + ", ".join(x for x in [
                  f"momentum {mods['momentum']} {mods['momentum_days']}d" if mods["momentum"] != "off" else "",
                  f"inverse-vol weights {mods['vol_days']}d" if mods["vol_weights"] else "",
                  f"correlation filter > {mods['corr_threshold']:.2f} over {mods['corr_days']}d"
                  if mods["corr_filter"] else ""] if x))
    else:
        rule = strategy_targets

    # ---- strategy ----
    port, trades, holdings = simulate(panels, rebalance_dates, days, rule,
                                      args.fee_rate, args.cost_multiplier, names, venue_min,
                                      warnings, eligible)
    # ---- equal-weight top 10 benchmark (same costs, same $2 rule) ----
    eqw, _, _ = simulate(panels, rebalance_dates, days, equal_weight_targets,
                         args.fee_rate, args.cost_multiplier, names, venue_min, [], eligible)
    # ---- BTC buy-and-hold: 100% BTC on the first day, never rebalanced ----
    # Several assets can share the ticker "BTC"; the real one is the one matched to Coinbase
    btc_ids = [a for a, s in names.items()
               if str(s).upper() == config.BTC_SYMBOL and a in on_coinbase]
    if len(btc_ids) != 1:
        sys.exit(f"Expected exactly one {config.BTC_SYMBOL} in assets.csv, found {btc_ids}")
    btc_id = btc_ids[0]

    def btc_targets(panels_, eligible_, day, incumbents, warnings_):
        return {btc_id: 1.0}
    btc, _, _ = simulate(panels, [start], days, btc_targets, args.fee_rate, args.cost_multiplier,
                         names, venue_min, [], eligible)
    # ---- S&P 500: level rebased to $100 on the start date, weekends/holidays forward-filled ----
    # A13: the files start with a "before trading" row dated the day before the start, where every
    # line is exactly $100 (all cash). That way the first day's fees and slippage show up as a
    # return in the metrics instead of being hidden in the starting value.
    base_day = start - pd.Timedelta(days=1)
    out_days = pd.DatetimeIndex([base_day]).append(days)
    start_cash = config.STARTING_CAPITAL_USD

    def with_base(series):
        return pd.concat([pd.Series([start_cash], index=[base_day]), series])
    port_o, btc_o, eqw_o = with_base(port), with_base(btc), with_base(eqw)

    sp = load_sp500(args.sp500_file, allow_download=not args.no_download)
    sp_daily = sp.reindex(pd.date_range(min(sp.index.min(), base_day), end, freq="D")).ffill()
    # Rebased to $100 at the base day (the last S&P close on or before the day before the start)
    sp_value = start_cash * sp_daily.loc[out_days] / sp_daily.loc[base_day]

    # ---- write outputs ----
    out = args.results_dir
    out.mkdir(parents=True, exist_ok=True)
    pv = pd.DataFrame({"date": [str(d.date()) for d in out_days],
                       "portfolio_value_usd": port_o.values, "btc_value_usd": btc_o.values,
                       "sp500_value_usd": sp_value.values})
    pv.to_csv(out / "portfolio_value.csv", index=False)
    pd.DataFrame({"date": pv["date"], "eqw_top10_value_usd": eqw_o.values}).to_csv(
        out / "equal_weight_value.csv", index=False)
    pd.DataFrame(holdings, columns=HOLDING_COLUMNS).to_csv(out / "holdings.csv", index=False)
    new_trades = pd.DataFrame(trades, columns=TRADE_COLUMNS)
    trades_file = out / "trades.csv"
    if trades_file.exists():
        # A11: keep PAPER (or other non-backtest) rows, replace the old BACKTEST rows
        old = pd.read_csv(trades_file)
        new_trades = pd.concat([old[old["mode"] != MODE], new_trades], ignore_index=True)
    new_trades.to_csv(trades_file, index=False)
    if module_log:
        # What each research module did on each rebalance date (only written when one is on)
        pd.DataFrame(module_log).to_csv(out / "module_log.csv", index=False)

    # ---- short summary ----
    filled = (new_trades["mode"] == MODE) & (new_trades["status"] == "filled")
    print(f"Final value: strategy ${port.iloc[-1]:.2f} | BTC ${btc.iloc[-1]:.2f} | "
          f"equal-weight ${eqw.iloc[-1]:.2f} | S&P 500 ${sp_value.iloc[-1]:.2f}")
    print(f"Trades filled: {int(filled.sum())} | skipped: "
          f"{int(((new_trades['mode'] == MODE) & (new_trades['status'] == 'skipped')).sum())} | "
          f"fees paid ${new_trades.loc[filled, 'fee_usd'].sum():.2f}")
    if warnings:
        print(f"{len(warnings)} warnings (first 10):")
        for w in warnings[:10]:
            print("  " + w)
    print(f"Wrote portfolio_value.csv, equal_weight_value.csv, holdings.csv, trades.csv to {out}")
    return {"portfolio": port, "btc": btc, "eqw": eqw, "sp500": sp_value,
            "trades": pd.DataFrame(trades, columns=TRADE_COLUMNS),
            "holdings": pd.DataFrame(holdings, columns=HOLDING_COLUMNS), "warnings": warnings,
            "module_log": pd.DataFrame(module_log)}


if __name__ == "__main__":
    main()
