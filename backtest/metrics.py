r"""Performance metrics for the backtest. Pure functions: no API calls, no file writes.

Inputs are the files the backtest engine writes (columns fixed by .md/06_mvp_dashboard.md):
    results/portfolio_value.csv : date, portfolio_value_usd, btc_value_usd, sp500_value_usd
    results/trades.csv          : timestamp, coin, side, qty, price_usd, fee_usd, status, skip_reason, mode

HOW EACH METRIC IS ANNUALIZED
- Returns are simple returns between consecutive rows: r_t = V_t / V_(t-1) - 1.
- Periods per year: crypto trades every calendar day, so a daily series uses 365.
  A monthly series (rows about a month apart) uses 12. The S&P 500 column on its own
  uses only real trading days and 252 per year (config SP500_TRADING_DAYS_PER_YEAR).
- CAGR = (V_end / V_start) ** (365 / calendar_days) - 1. Calendar days, not row count,
  so it is correct for any row spacing.
- Annualized volatility = sample std of r (ddof=1) * sqrt(periods_per_year).
- Sharpe = mean(r - rf_p) * periods_per_year / annualized volatility
         (= mean excess / std * sqrt(periods_per_year)).
- Sortino = mean(r - rf_p) * periods_per_year / annualized downside deviation, where
  downside deviation = sqrt(mean(min(r - rf_p, 0) ** 2)) * sqrt(periods_per_year).
  The mean of squares is over ALL periods (zero for up periods), the usual definition.
- Max drawdown, recovery time, turnover, % months beating BTC and betas are not annualized.

RISK-FREE RATE
- Assumed 0% a year unless config.RISK_FREE_RATE is set (it is not set today).
  Per-period rate rf_p = (1 + rf) ** (1 / periods_per_year) - 1.

ASSUMPTIONS AND BIAS FLAGS
- Metrics only describe what the engine wrote. Lookahead, survivorship (Coinbase lists
  current products only; candidates are today's top 400 plus LUNC/FTT) and fee handling
  are the engine's job; these numbers inherit any of those problems.
- A date range [start, end] also uses the last row BEFORE start as the starting value, so
  the return from the prior close into the first day of the period is counted.
- Max drawdown inside a date range only sees peaks inside that range.
- Turnover uses executed trades only: a row counts as executed when its status is not
  "SKIPPED" and skip_reason is empty. Notional = qty * price_usd. Portfolio value for a
  trade date is the value on that date (or the last row before it). The first executed
  trade month in the whole file is the initial $100 buy; it is reported separately and
  left out of the average.
- Beta to the S&P 500: see sp500_aligned() for how crypto days and stock days are lined up.
- The holdout (last HOLDOUT_MONTHS months up to BACKTEST_END) is refused unless
  allow_holdout=True is passed, so tuning cannot see it by accident.
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

# Make the project root importable so "import config" works when run from anywhere
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config  # noqa: E402

# Settings read with safe defaults (not in config.py yet; see report)
RISK_FREE_RATE = getattr(config, "RISK_FREE_RATE", 0.0)                       # annual, 0% by default
SP500_TRADING_DAYS_PER_YEAR = getattr(config, "SP500_TRADING_DAYS_PER_YEAR", 252)
SUB_PERIODS = getattr(config, "SUB_PERIODS", [                                 # (label, start, end) inclusive
    ("2020-21", "2020-07-01", "2021-12-31"),
    ("2022", "2022-01-01", "2022-12-31"),
    ("2023 to Oct 2025", "2023-01-01", "2025-10-31"),
])

VALUE_COLUMNS = ["date", "portfolio_value_usd", "btc_value_usd", "sp500_value_usd"]
TRADE_COLUMNS = ["timestamp", "coin", "side", "qty", "price_usd", "fee_usd", "status", "skip_reason", "mode"]

# First day of the holdout: BACKTEST_END minus HOLDOUT_MONTHS, plus one day (2025-11-01 today)
HOLDOUT_START = (pd.Timestamp(config.BACKTEST_END)
                 - pd.DateOffset(months=config.HOLDOUT_MONTHS) + pd.Timedelta(days=1))


# ---------------------------------------------------------------- loading

def load_portfolio_values(path=None):
    """Read portfolio_value.csv. Returns a DataFrame indexed by date (sorted), value columns as floats."""
    path = path if path is not None else config.RESULTS_DIR / "portfolio_value.csv"
    df = pd.read_csv(path)
    missing = [c for c in VALUE_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"portfolio_value.csv is missing columns: {missing}")
    df["date"] = pd.to_datetime(df["date"]).dt.normalize()   # drop any time part; one row per day
    df = df.set_index("date").sort_index()
    return df[VALUE_COLUMNS[1:]].astype(float)


def load_trades(path=None):
    """Read trades.csv. Adds a 'date' column (UTC calendar day of the timestamp) and 'notional_usd'."""
    path = path if path is not None else config.RESULTS_DIR / "trades.csv"
    df = pd.read_csv(path)
    missing = [c for c in TRADE_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"trades.csv is missing columns: {missing}")
    return _prepare_trades(df)


def _prepare_trades(df):
    """Add date and notional columns to a raw trades table (shared by load_trades and the tests)."""
    df = df.copy()
    # utc=True reads timestamps without a zone as UTC; then drop the zone so dates compare to the value index
    df["date"] = pd.to_datetime(df["timestamp"], utc=True).dt.tz_localize(None).dt.normalize()
    df["notional_usd"] = (df["qty"].astype(float) * df["price_usd"].astype(float)).abs()
    return df


def executed_trades(trades):
    """Keep only trades that actually happened: status not SKIPPED and no skip_reason."""
    status = trades["status"].fillna("").astype(str).str.strip().str.upper()
    reason = trades["skip_reason"].fillna("").astype(str).str.strip()
    return trades[(status != "SKIPPED") & (reason == "")]


# ---------------------------------------------------------------- helpers

def periods_per_year(index):
    """365 for daily rows, 12 for monthly rows, based on the median gap between dates."""
    if len(index) < 2:
        raise ValueError("need at least 2 dates")
    gap_days = pd.Series(index).diff().dt.days.median()
    if gap_days <= 3:          # daily rows (gaps of 1, maybe 2-3 if a day is missing)
        return 365
    if 25 <= gap_days <= 35:   # month-start or month-end rows
        return 12
    raise ValueError(f"cannot tell daily from monthly: median gap is {gap_days} days")


def simple_returns(values):
    """r_t = V_t / V_(t-1) - 1, first row dropped."""
    return values.pct_change().dropna()


def _per_period_rf(rf, ppy):
    """Convert an annual risk-free rate to one period: (1 + rf) ** (1 / ppy) - 1."""
    return (1 + rf) ** (1 / ppy) - 1


def sp500_aligned(df, col="sp500_value_usd"):
    """Rows of df on real S&P 500 trading days only.

    How crypto days and stock days are lined up: the value file has one row per calendar day,
    but the S&P 500 only closes on US trading days. We keep a row only if
      1) the S&P value is not empty,
      2) the date is a weekday (the S&P never trades Saturday or Sunday), and
      3) the S&P value differs from the previous kept row (an unchanged index level means the
         engine forward-filled a holiday; a real unchanged close is practically impossible).
    Returns are then taken between consecutive kept rows for BOTH series, so each pair of
    returns covers exactly the same calendar span (e.g. Friday close to Monday close, which
    includes the weekend's crypto moves). Nothing is interpolated.
    """
    d = df[df[col].notna()]                      # rule 1
    d = d[d.index.day_of_week < 5]               # rule 2: Monday=0 ... Friday=4
    changed = d[col].ne(d[col].shift(1))         # rule 3: True where the level moved (first row is True)
    return d[changed]


# ---------------------------------------------------------------- single metrics

def cagr(values):
    """Compound annual growth rate from first to last value, using calendar days / 365."""
    days = (values.index[-1] - values.index[0]).days
    if days <= 0:
        return np.nan
    return (values.iloc[-1] / values.iloc[0]) ** (365 / days) - 1


def annualized_volatility(returns, ppy):
    """Sample standard deviation of returns times sqrt(periods per year)."""
    return returns.std(ddof=1) * np.sqrt(ppy)


def sharpe_ratio(returns, ppy, rf=RISK_FREE_RATE):
    """Annualized mean excess return / annualized volatility. NaN if volatility is 0."""
    excess = returns - _per_period_rf(rf, ppy)
    vol = excess.std(ddof=1)
    if not vol > 0:
        return np.nan
    return excess.mean() / vol * np.sqrt(ppy)


def sortino_ratio(returns, ppy, rf=RISK_FREE_RATE):
    """Annualized mean excess return / annualized downside deviation. NaN if no down periods."""
    excess = returns - _per_period_rf(rf, ppy)
    downside = np.sqrt((np.minimum(excess, 0) ** 2).mean())   # mean over all periods, ups count as 0
    if not downside > 0:
        return np.nan
    return excess.mean() / downside * np.sqrt(ppy)


def max_drawdown(values):
    """Worst fall from a running peak, plus when it happened and how long it took to recover.

    Returns a dict:
      max_drawdown    : e.g. -0.25 for a 25% fall (0.0 if the series never fell)
      peak_date       : date of the peak before the worst fall
      trough_date     : date of the lowest point
      recovery_date   : first date at or above the old peak after the trough (None if never)
      recovery_days   : calendar days from trough to recovery (None if never recovered)
      drawdown_days   : calendar days from peak to recovery (None if never recovered)
    """
    running_peak = values.cummax()
    drawdown = values / running_peak - 1
    trough_date = drawdown.idxmin()
    mdd = float(drawdown.min())
    peak_value = running_peak.loc[trough_date]
    # The peak date is the last date up to the trough where the value hit that peak
    peak_date = values.loc[:trough_date][values.loc[:trough_date] == peak_value].index[-1]
    after = values.loc[trough_date:]
    recovered = after[after >= peak_value]
    if mdd == 0 or recovered.empty:
        recovery_date = None if mdd != 0 else trough_date
    else:
        recovery_date = recovered.index[0]
    rec_days = None if recovery_date is None else (recovery_date - trough_date).days
    dd_days = None if recovery_date is None else (recovery_date - peak_date).days
    return {"max_drawdown": mdd, "peak_date": peak_date, "trough_date": trough_date,
            "recovery_date": recovery_date, "recovery_days": rec_days, "drawdown_days": dd_days}


def monthly_returns(values):
    """Return per calendar month: last value of the month / last value of the previous month - 1.
    The first month is measured from the first row of the series."""
    month_end = values.groupby(values.index.to_period("M")).last()
    prev = month_end.shift(1)
    prev.iloc[0] = values.iloc[0]          # first month starts from the very first value
    return month_end / prev - 1


def pct_months_beating(values, benchmark, start=None):
    """Share of calendar months where values' monthly return is strictly above benchmark's.

    start: first day of the measured period. When given, months before start's month are left
    out. This matters because a date range carries a base row (the last row before start, e.g.
    2020-06-30 for a 2020-07-01 start); without `start` that row's month would count as an
    extra month with a 0% return for both lines, which can never "beat" (fixed 2026-11-14).
    """
    a = monthly_returns(values)
    b = monthly_returns(benchmark)
    if start is not None:
        first = pd.Timestamp(start).to_period("M")
        a, b = a[a.index >= first], b[b.index >= first]   # drop the base row's month
    a, b = a.align(b, join="inner")        # only months both series have
    if len(a) == 0:
        return np.nan
    return float((a > b).mean())


def beta(returns, benchmark_returns):
    """cov(r, r_bench) / var(r_bench) on dates both series share."""
    r, b = returns.align(benchmark_returns, join="inner")
    var = b.var(ddof=1)
    if len(r) < 2 or not var > 0:
        return np.nan
    return r.cov(b, ddof=1) / var


def beta_to_btc(values_df, col="portfolio_value_usd"):
    """Beta of a value column to BTC buy-and-hold, using daily returns on the same calendar days."""
    return beta(simple_returns(values_df[col]), simple_returns(values_df["btc_value_usd"]))


def beta_to_sp500(values_df, col="portfolio_value_usd"):
    """Beta of a value column to the S&P 500 on shared trading days only (see sp500_aligned)."""
    d = sp500_aligned(values_df)
    return beta(simple_returns(d[col]), simple_returns(d["sp500_value_usd"]))


def monthly_turnover(trades, values, start=None, end=None):
    """One-way turnover per calendar month: (buys + sells in USD) / 2 / portfolio value on the trade date.

    trades : output of load_trades() (whole file; used to find the initial-buy month)
    values : portfolio value Series indexed by date
    Months in [start, end] with no executed trades count as 0.
    Returns a dict:
      monthly         : Series of turnover per month (initial-buy month removed)
      average         : mean of 'monthly' (NaN if empty)
      initial_month   : the month of the first-ever executed trade (the starting buy), or None
      initial_turnover: that month's turnover if it falls in [start, end], else None
    """
    done = executed_trades(trades)
    initial_month = done["date"].min().to_period("M") if len(done) else None
    lo = pd.Timestamp(start) if start is not None else values.index[0]
    hi = pd.Timestamp(end) if end is not None else values.index[-1]
    in_range = done[(done["date"] >= lo) & (done["date"] <= hi)]
    turnover = {}
    for day, group in in_range.groupby("date"):
        v = values.loc[:day]                                # value on that day or the last row before it
        if v.empty:
            raise ValueError(f"no portfolio value on or before trade date {day.date()}")
        month = day.to_period("M")
        turnover[month] = turnover.get(month, 0.0) + group["notional_usd"].sum() / 2 / v.iloc[-1]
    months = pd.period_range(lo.to_period("M"), hi.to_period("M"), freq="M")
    monthly = pd.Series([turnover.get(m, 0.0) for m in months], index=months, dtype=float)
    initial = None
    if initial_month is not None and initial_month in monthly.index:
        initial = float(monthly.loc[initial_month])
        monthly = monthly.drop(initial_month)               # the starting buy is not a rebalance
    avg = float(monthly.mean()) if len(monthly) else np.nan
    return {"monthly": monthly, "average": avg, "initial_month": initial_month, "initial_turnover": initial}


# ---------------------------------------------------------------- all metrics for a range

def slice_period(values_df, start=None, end=None):
    """Rows from start to end (inclusive), plus the last row before start as the base value."""
    if start is None:
        lo_pos = 0
    else:
        # searchsorted gives the first row on/after start; step back one row for the base (if any)
        lo_pos = max(values_df.index.searchsorted(pd.Timestamp(start)) - 1, 0)
    out = values_df.iloc[lo_pos:]
    if end is not None:
        out = out.loc[:pd.Timestamp(end)]
    return out


def compute_all_metrics(values_df, trades=None, start=None, end=None,
                        col="portfolio_value_usd", rf=RISK_FREE_RATE, allow_holdout=False):
    """Every metric for one value column over [start, end].

    values_df : output of load_portfolio_values()
    trades    : output of load_trades(), or None to skip turnover
    col       : which value column to measure (portfolio, btc or sp500)
    Returns a flat dict (one row of a results table).
    """
    last_date = pd.Timestamp(end) if end is not None else values_df.index[-1]
    if not allow_holdout and last_date >= HOLDOUT_START:
        raise ValueError(f"range reaches the holdout (from {HOLDOUT_START.date()}); "
                         "pass an earlier end, or allow_holdout=True only for the final holdout run")
    d = slice_period(values_df, start, end)
    if col == "sp500_value_usd":
        d = sp500_aligned(d)                 # S&P on its own: real trading days only
        ppy = SP500_TRADING_DAYS_PER_YEAR
    else:
        ppy = periods_per_year(d.index)
    v = d[col]
    r = simple_returns(v)
    dd = max_drawdown(v)
    out = {
        "column": col,
        "start": d.index[0].date(), "end": d.index[-1].date(),   # start is the base row (prior close)
        "periods_per_year": ppy,
        "total_return": v.iloc[-1] / v.iloc[0] - 1,
        "cagr": cagr(v),
        "ann_volatility": annualized_volatility(r, ppy),
        "sharpe": sharpe_ratio(r, ppy, rf),
        "sortino": sortino_ratio(r, ppy, rf),
        **dd,
        "pct_months_beating_btc": pct_months_beating(v, d["btc_value_usd"], start=start),
        "beta_btc": beta_to_btc(d, col),
        "beta_sp500": beta_to_sp500(d, col),
    }
    if trades is not None:
        t = monthly_turnover(trades, values_df[col], start=start, end=end)
        out["avg_monthly_turnover"] = t["average"]
        out["initial_buy_turnover"] = t["initial_turnover"]
    return out


def compute_sub_periods(values_df, trades=None, periods=SUB_PERIODS, col="portfolio_value_usd"):
    """compute_all_metrics for each (label, start, end) in periods. Returns a DataFrame, one row per period."""
    rows = []
    for label, start, end in periods:
        row = compute_all_metrics(values_df, trades, start=start, end=end, col=col)
        rows.append({"period": label, **row})
    return pd.DataFrame(rows)
