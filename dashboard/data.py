"""Data loading for the dashboard. Plain pandas, no Streamlit, so tests can call every function.

Everything here only READS files the pipeline already wrote. Nothing here calls an API.
The app wraps load_mode_data() in st.cache_data, so the CSVs are read once and again only
after a refresh clears the cache.

ASSUMPTIONS (Task 10)
  D1  BACKTEST values, holdings and trades are cut at config.PRE_HOLDOUT_END (2025-10-31), so a
      holdout run can never show up here by accident. results/holdout/ is never read.
  D2  The last holdings block (2025-10-31) has no target weights, because targets are only set on
      a rebalance day. The Holdings page uses the targets of the most recent block that has them
      (the 2025-10-01 rebalance). Drift = current weight - that target.
  D3  "Fees paid" = sum of fee_usd over executed trades (metrics.executed_trades), mode rows only.
  D4  PAPER has no value file. Its value per logged rebalance is the sum of value_usd in
      results/paper/holdings.csv for that date. There are no BTC or S&P 500 lines for paper.
  D5  The rebalance preview file has no date column. Its date is taken from the newest
      results/paper/universe_<date>.csv, which paper/run_rebalance.py writes on every preview.
  D6  Estimated fee per planned trade = |trade_usd| x TAKER_FEE x COST_MULTIPLIER (the same base-case
      fee the paper script uses; slippage is in the price, not the fee).
  D7  API budget = Blockworks rows in logs/api_calls.csv whose status is an HTTP code (3 digits),
      in the current UTC calendar month. dry_run and cached rows do not count.
  D8  "Last refresh" = time of the newest Blockworks row with HTTP status 200 (the last real pull).
"""

import importlib
import re
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np
import pandas as pd

# Make the project root importable so "import config" and "backtest.metrics" work from anywhere
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import config  # noqa: E402
from backtest import metrics  # noqa: E402  (the one place metrics are computed)

MODES = ("BACKTEST", "PAPER", "LIVE")
CASH = "USD"  # coin name of the cash row in holdings files


# ------------------------------------------------------------------ small helpers
def _read(path):
    """Read a CSV, or return None when the file is missing or has no rows."""
    path = Path(path)
    if not path.exists():
        return None
    try:
        df = pd.read_csv(path)
    except pd.errors.EmptyDataError:  # a file with not even a header line
        return None
    return df if len(df) else None


def current_mode():
    """The mode from config, upper case. Anything unknown is refused loudly rather than guessed.
    config.py is re-read first, so an edited mode shows up on the next page load without a restart."""
    importlib.reload(config)   # Streamlit does not re-import config.py by itself when only it changes
    mode = str(getattr(config, "DASHBOARD_MODE", "BACKTEST")).upper()
    if mode not in MODES:
        raise ValueError(f"config.DASHBOARD_MODE must be one of {MODES}, not {mode!r}")
    return mode


def next_rebalance_date(today=None):
    """The next rebalance day (the REBALANCE_DAY of next month, or this month if not yet reached)."""
    today = today or datetime.now(timezone.utc).date()
    this_month = today.replace(day=config.REBALANCE_DAY)
    if this_month > today:
        return this_month
    # first day of next month: jump past the end of this month, then set the day
    return (this_month.replace(day=28) + timedelta(days=4)).replace(day=config.REBALANCE_DAY)


# ------------------------------------------------------------------ values
def load_values(path, cut=None):
    """portfolio_value.csv through metrics.load_portfolio_values, optionally cut at a last date."""
    if not Path(path).exists():
        return None
    v = metrics.load_portfolio_values(path)
    if cut is not None:
        v = v.loc[:pd.Timestamp(cut)]   # D1: never past the pre-holdout end
    return v if len(v) >= 2 else None


def paper_values(paper_holdings):
    """D4: one value per logged paper rebalance date (sum of value_usd). None if nothing is logged."""
    if paper_holdings is None:
        return None
    s = paper_holdings.groupby("date")["value_usd"].sum()
    s.index = pd.to_datetime(s.index)
    df = pd.DataFrame({"portfolio_value_usd": s.astype(float)})
    df["btc_value_usd"] = np.nan    # no benchmark lines for paper
    df["sp500_value_usd"] = np.nan
    return df.sort_index()


def month_end(values):
    """Month-end rows (the last row of each calendar month), keeping the very first row as the $100 base."""
    me = values.groupby(values.index.to_period("M")).tail(1)   # last row of each month
    if values.index[0] not in me.index:
        me = pd.concat([values.iloc[[0]], me])                   # keep the starting base row
    return me.sort_index()


def window(values, months=None):
    """Last `months` months of a month-end table (None = all), rebased so every line starts at $100."""
    if months is not None:
        first = values.index[-1] - pd.DateOffset(months=months)
        values = values.loc[values.index >= first]
    base = values.iloc[0]
    return values / base * 100.0   # each column divided by its own first value


def monthly_return_table(values, start):
    """Years x months table of portfolio returns from metrics.monthly_returns, plus a Year column.
    Months before `start` (the base row's month) are left out."""
    r = metrics.monthly_returns(values["portfolio_value_usd"])
    r = r[r.index >= pd.Timestamp(start).to_period("M")]
    table = pd.DataFrame({"year": r.index.year, "month": r.index.month, "ret": r.values})
    wide = table.pivot(index="year", columns="month", values="ret").reindex(columns=range(1, 13))
    # Year = the months of that year compounded (only the months the backtest covers)
    wide["Year"] = table.groupby("year")["ret"].apply(lambda x: float(np.prod(1 + x) - 1))
    return wide


def overview_metrics(values, trades, start):
    """Headline numbers for BACKTEST, all from backtest/metrics.py compute_all_metrics."""
    end = values.index[-1]
    out = {}
    for name, col in (("portfolio", "portfolio_value_usd"), ("btc", "btc_value_usd"),
                      ("sp500", "sp500_value_usd")):
        out[name] = metrics.compute_all_metrics(values, trades if name == "portfolio" else None,
                                                start=start, end=end, col=col)
    return out


# ------------------------------------------------------------------ holdings
def load_holdings(path, cut=None):
    """holdings.csv (date, coin, units, price_usd, value_usd, weight, target_weight), optionally cut."""
    h = _read(path)
    if h is None:
        return None
    if cut is not None:
        h = h[pd.to_datetime(h["date"]) <= pd.Timestamp(cut)]
    return h if len(h) else None


def latest_holdings(holdings):
    """The newest holdings block with targets filled per D2.

    Returns (as_of_date, table, target_date) where table has coin, units, price_usd, value_usd,
    weight, target_weight, drift_pp, plus is_cash. target_date is the block the targets came from.
    """
    dates = sorted(holdings["date"].unique())
    as_of = dates[-1]
    block = holdings[holdings["date"] == as_of].copy()
    with_targets = holdings[holdings["target_weight"].notna()]
    target_date = None
    if block["target_weight"].isna().all() and len(with_targets):
        target_date = with_targets["date"].max()                       # D2: last rebalance block
        targets = with_targets[with_targets["date"] == target_date].set_index("coin")["target_weight"]
        block["target_weight"] = block["coin"].map(targets).fillna(0.0)  # coin not targeted = 0%
    elif len(block):
        target_date = as_of
    block["target_weight"] = block["target_weight"].fillna(0.0)
    block["drift_pp"] = (block["weight"] - block["target_weight"]) * 100   # percentage points
    block["is_cash"] = block["coin"] == CASH
    return as_of, block.reset_index(drop=True), target_date


# ------------------------------------------------------------------ trades
def load_trades(path, mode, cut=None):
    """Rows of trades.csv for one mode, through metrics.load_trades (adds date and notional)."""
    if not Path(path).exists():
        return None
    t = metrics.load_trades(path)
    t = t[t["mode"].astype(str).str.upper() == mode]
    if cut is not None:
        t = t[t["date"] <= pd.Timestamp(cut)]
    return t.reset_index(drop=True) if len(t) else None


def fees_paid(trades):
    """D3: total fees on executed trades."""
    if trades is None:
        return 0.0
    return float(metrics.executed_trades(trades)["fee_usd"].astype(float).sum())


def is_skipped(trades):
    """True for rows that were skipped (status SKIPPED or a skip reason given)."""
    status = trades["status"].fillna("").astype(str).str.upper()
    reason = trades["skip_reason"].fillna("").astype(str).str.strip()
    return (status == "SKIPPED") | (reason != "")


def filter_trades(trades, start=None, end=None, coins=None, status="All"):
    """Trade log filters: date range (inclusive), coin list (empty = all), status All/Filled/Skipped."""
    t = trades
    if start is not None:
        t = t[t["date"] >= pd.Timestamp(start)]
    if end is not None:
        t = t[t["date"] <= pd.Timestamp(end)]
    if coins:
        t = t[t["coin"].isin(coins)]
    if status == "Skipped":
        t = t[is_skipped(t)]
    elif status == "Filled":
        t = t[~is_skipped(t)]
    return t


# ------------------------------------------------------------------ rebalance preview
def load_preview(results_dir, paper_dir):
    """rebalance_preview.csv with an estimated fee column, its date (D5) and the scores date.
    Returns (table or None, preview_date or None)."""
    p = _read(Path(results_dir) / "rebalance_preview.csv")
    if p is None:
        return None, None
    p["est_fee_usd"] = p["trade_usd"].abs() * config.TAKER_FEE * config.COST_MULTIPLIER   # D6
    p.loc[p["coin"] == CASH, "est_fee_usd"] = 0.0     # cash is not traded
    dates = []
    for f in Path(paper_dir).glob("universe_*.csv"):
        m = re.fullmatch(r"universe_(\d{4}-\d{2}-\d{2})\.csv", f.name)
        if m:
            dates.append(date.fromisoformat(m.group(1)))
    return p, (max(dates) if dates else None)


def paper_start_value(paper_holdings):
    """Value of the paper portfolio before the next rebalance: the last logged block, or the
    starting cash when nothing is logged yet."""
    if paper_holdings is None:
        return float(config.PAPER_STARTING_CASH_USD)
    last = paper_holdings[paper_holdings["date"] == paper_holdings["date"].max()]
    return float(last["value_usd"].sum())


# ------------------------------------------------------------------ API log
def _load_api_log(path):
    log = _read(path)
    if log is None:
        return None
    log["time"] = pd.to_datetime(log["time_utc"], utc=True, errors="coerce")
    log["status"] = log["status"].astype(str)
    return log


def api_budget_used(path, now=None):
    """D7: Blockworks requests with an HTTP status in the current UTC month."""
    log = _load_api_log(path)
    if log is None:
        return 0
    now = now or datetime.now(timezone.utc)
    http = log["status"].str.fullmatch(r"\d{3}")             # 200, 401, 429 ... not dry_run / cached
    bw = log["source"].astype(str).str.lower() == "blockworks"
    month = (log["time"].dt.year == now.year) & (log["time"].dt.month == now.month)
    return int((http & bw & month).sum())


def last_refresh(path):
    """D8: time (UTC) of the newest successful real Blockworks call, or None if there was none."""
    log = _load_api_log(path)
    if log is None:
        return None
    ok = log[(log["source"].astype(str).str.lower() == "blockworks") & (log["status"] == "200")]
    return None if ok.empty else ok["time"].max().to_pydatetime()


# ------------------------------------------------------------------ everything for one mode
def load_mode_data(mode, results_dir=None, paper_dir=None):
    """One dict with every table a page needs for the given mode. Missing data = None.
    LIVE always returns empty data: there is no live code or data, and none is invented."""
    results_dir = Path(results_dir or config.RESULTS_DIR)
    paper_dir = Path(paper_dir or config.PAPER_DIR)
    preview, preview_date = load_preview(results_dir, paper_dir)
    paper_h = load_holdings(paper_dir / "holdings.csv")
    out = {"mode": mode, "values": None, "eqw": None, "holdings": None, "trades": None,
           "preview": preview, "preview_date": preview_date,
           "start_value": paper_start_value(paper_h), "data_to": None}
    if mode == "BACKTEST":
        cut = config.PRE_HOLDOUT_END   # D1
        out["values"] = load_values(results_dir / "portfolio_value.csv", cut=cut)
        eqw = _read(results_dir / "equal_weight_value.csv")
        if eqw is not None:
            eqw["date"] = pd.to_datetime(eqw["date"])
            out["eqw"] = eqw[eqw["date"] <= pd.Timestamp(cut)].set_index("date")
        out["holdings"] = load_holdings(results_dir / "holdings.csv", cut=cut)
        out["trades"] = load_trades(results_dir / "trades.csv", "BACKTEST", cut=cut)
    elif mode == "PAPER":
        out["holdings"] = paper_h
        out["values"] = paper_values(paper_h)
        out["trades"] = load_trades(results_dir / "trades.csv", config.PAPER_MODE)
    else:   # LIVE: nothing exists; the paper preview must not appear under a LIVE badge
        out["preview"], out["preview_date"] = None, None
    if out["values"] is not None:
        out["data_to"] = out["values"].index[-1].date()
    elif out["holdings"] is not None:
        out["data_to"] = pd.Timestamp(out["holdings"]["date"].max()).date()
    return out
