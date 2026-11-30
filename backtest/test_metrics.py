r"""Plain-assert tests for backtest/metrics.py. Run:
    .\.venv\Scripts\python.exe backtest\test_metrics.py
Tiny made-up series only, with answers worked out by hand. No data files, no API calls,
nothing written to disk (CSV loading is tested from in-memory text).
"""

import io
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

# Make the project root importable so "import config" and "backtest.metrics" work
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import backtest.metrics as m  # noqa: E402


def close(a, b, tol=1e-9):
    return abs(a - b) < tol


def daily(values, start="2021-01-01"):
    """A Series of values on consecutive calendar days."""
    return pd.Series(values, index=pd.date_range(start, periods=len(values), freq="D"), dtype=float)


# ---- CAGR: 100 -> 121 over 2021-01-01..2023-01-01 = 730 days = exactly 2 years of 365 -> 10% a year
s = pd.Series([100.0, 121.0], index=pd.to_datetime(["2021-01-01", "2023-01-01"]))
assert close(m.cagr(s), 0.10), m.cagr(s)
print("ok  cagr")

# ---- volatility, Sharpe, Sortino on returns +10%, -10%, +10%
v = daily([100, 110, 99, 108.9])
r = m.simple_returns(v)
assert np.allclose(r.values, [0.1, -0.1, 0.1])
assert m.periods_per_year(v.index) == 365
# mean = 0.1/3; deviations 2/30, -4/30, 2/30; sample variance = (4+16+4)/900/2 = 24/1800
std = math.sqrt(24 / 1800)
assert close(m.annualized_volatility(r, 365), std * math.sqrt(365))
assert close(m.sharpe_ratio(r, 365, rf=0.0), (0.1 / 3) / std * math.sqrt(365))
# downside: only -0.1 counts; mean of squares over 3 periods = 0.01/3
assert close(m.sortino_ratio(r, 365, rf=0.0), (0.1 / 3) / math.sqrt(0.01 / 3) * math.sqrt(365))
# with a 5% annual risk-free rate the per-day rate is 1.05**(1/365)-1, subtracted from every return
rfp = 1.05 ** (1 / 365) - 1
assert close(m.sharpe_ratio(r, 365, rf=0.05), ((0.1 / 3) - rfp) / std * math.sqrt(365))
# constant series: zero volatility -> Sharpe is NaN; no down days -> Sortino is NaN
flat = m.simple_returns(daily([100, 100, 100]))
assert math.isnan(m.sharpe_ratio(flat, 365, 0.0)) and math.isnan(m.sortino_ratio(flat, 365, 0.0))
print("ok  volatility, sharpe, sortino")

# ---- periods_per_year on month-start rows
monthly_idx = pd.date_range("2021-01-01", periods=6, freq="MS")
assert m.periods_per_year(monthly_idx) == 12
print("ok  periods_per_year")

# ---- max drawdown: 100,120,90,100,130,125 from 2021-01-01
# peak 120 on 01-02, trough 90 on 01-03 -> -25%; first value >= 120 after that is 130 on 01-05
dd = m.max_drawdown(daily([100, 120, 90, 100, 130, 125]))
assert close(dd["max_drawdown"], -0.25)
assert dd["peak_date"] == pd.Timestamp("2021-01-02")
assert dd["trough_date"] == pd.Timestamp("2021-01-03")
assert dd["recovery_date"] == pd.Timestamp("2021-01-05")
assert dd["recovery_days"] == 2 and dd["drawdown_days"] == 3
# never recovered: 100, 80, 90 -> -20%, no recovery
dd2 = m.max_drawdown(daily([100, 80, 90]))
assert close(dd2["max_drawdown"], -0.20) and dd2["recovery_date"] is None and dd2["recovery_days"] is None
print("ok  max drawdown and recovery")

# ---- % months beating BTC
idx = pd.to_datetime(["2021-01-01", "2021-01-31", "2021-02-28", "2021-03-31"])
port = pd.Series([100, 110, 99, 108.9], index=idx)
btc = pd.Series([100, 105, 105, 94.5], index=idx)
# Jan: +10% vs +5% beat; Feb: -10% vs 0% no; Mar: +10% vs -10% beat -> 2 of 3
assert np.allclose(m.monthly_returns(port).values, [0.10, -0.10, 0.10])
assert close(m.pct_months_beating(port, btc), 2 / 3)
# a tie does not count as beating
assert m.pct_months_beating(btc, btc) == 0.0
# A range with a base row: the 2020-12-31 row is only the starting value, so December must not
# count as a month (it would be a 0% vs 0% month that can never "beat"). 2 of 3, not 2 of 4.
idx_b = pd.to_datetime(["2020-12-31", "2021-01-31", "2021-02-28", "2021-03-31"])
port_b = pd.Series([100, 110, 99, 108.9], index=idx_b)
btc_b = pd.Series([100, 105, 105, 94.5], index=idx_b)
assert close(m.pct_months_beating(port_b, btc_b), 2 / 4)                       # old behaviour, no start
assert close(m.pct_months_beating(port_b, btc_b, start="2021-01-01"), 2 / 3)   # base month dropped
vals_b = pd.DataFrame({"portfolio_value_usd": port_b, "btc_value_usd": btc_b,
                       "sp500_value_usd": [100.0, 101, 102, 103]}, index=idx_b)
res_b = m.compute_all_metrics(vals_b, start="2021-01-01", end="2021-03-31")
assert close(res_b["pct_months_beating_btc"], 2 / 3), res_b["pct_months_beating_btc"]
print("ok  pct months beating btc")

# ---- beta to BTC: portfolio daily returns are exactly 2x BTC's -> beta 2
btc_r = [0.01, -0.02, 0.03, 0.01]
btc_v = daily(np.cumprod([100] + [1 + x for x in btc_r]))
port_v = daily(np.cumprod([100] + [1 + 2 * x for x in btc_r]))
df = pd.DataFrame({"portfolio_value_usd": port_v, "btc_value_usd": btc_v})
assert close(m.beta_to_btc(df), 2.0)
print("ok  beta to btc")

# ---- beta to S&P 500 with weekends, a NaN and a forward-filled holiday
# Calendar 2021-01-08 (Fri) .. 2021-01-19 (Tue). 2021-01-18 is MLK Day (market closed).
dates = pd.date_range("2021-01-08", "2021-01-19", freq="D")
trading = pd.to_datetime(["2021-01-08", "2021-01-11", "2021-01-12", "2021-01-13",
                          "2021-01-14", "2021-01-15", "2021-01-19"])
spx_r = [0.02, -0.01, 0.01, -0.02, 0.005, 0.01]     # S&P return into each trading day after the first
spx_levels = pd.Series(np.cumprod([100] + [1 + x for x in spx_r]), index=trading)
spx = spx_levels.reindex(dates).ffill()             # engine-style: forward-fill non-trading days
spx.loc["2021-01-10"] = np.nan                       # one empty Sunday as well
# Portfolio: on trading days it equals 100 * prod(1 + 1.5 * spx_r); on other days it wanders
port_trade = pd.Series(np.cumprod([100] + [1 + 1.5 * x for x in spx_r]), index=trading)
port = port_trade.reindex(dates)
for day, factor in [("2021-01-09", 1.05), ("2021-01-10", 0.97), ("2021-01-16", 1.04),
                    ("2021-01-17", 0.95), ("2021-01-18", 1.02)]:
    port.loc[day] = port_trade.loc[:day].iloc[-1] * factor    # noise off the last trading-day value
df = pd.DataFrame({"portfolio_value_usd": port, "btc_value_usd": port, "sp500_value_usd": spx})
aligned = m.sp500_aligned(df)
assert list(aligned.index) == list(trading), aligned.index      # weekends, NaN and holiday all dropped
# Over each shared span the portfolio moved exactly 1.5x the S&P -> beta 1.5
assert close(m.beta_to_sp500(df), 1.5)
# Naive calendar-day beta (forward-fill, every day) would be wrong, which is why we align
naive = m.beta(m.simple_returns(df["portfolio_value_usd"]), m.simple_returns(df["sp500_value_usd"].ffill()))
assert not close(naive, 1.5, tol=1e-3)
print("ok  beta to sp500 on shared trading days")

# ---- monthly turnover from a trades table (loaded from CSV text, as load_trades would)
values = pd.Series([100.0, 200.0, 100.0], index=pd.to_datetime(["2021-01-01", "2021-02-01", "2021-03-01"]))
trades_csv = """timestamp,coin,side,qty,price_usd,fee_usd,status,skip_reason,mode
2021-01-01T00:00:00Z,A,BUY,5,10,0.45,FILLED,,BACKTEST
2021-01-01T00:00:00Z,B,BUY,2,25,0.45,FILLED,,BACKTEST
2021-02-01T00:00:00Z,A,SELL,2,10,0.18,FILLED,,BACKTEST
2021-02-01T00:00:00Z,B,BUY,0.8,25,0.18,FILLED,,BACKTEST
2021-03-01T00:00:00Z,A,SELL,3,10,0.27,FILLED,,BACKTEST
2021-03-01T00:00:00Z,B,BUY,1.2,25,0.27,FILLED,,BACKTEST
2021-03-01T00:00:00Z,C,BUY,0.15,10,0,SKIPPED,under $2,BACKTEST
"""
trades = m.load_trades(io.StringIO(trades_csv))
assert len(m.executed_trades(trades)) == 6                       # the $1.50 skipped trade is ignored
t = m.monthly_turnover(trades, values)
# Jan: initial buy (50+50)/2/100 = 0.50, reported apart. Feb: (20+20)/2/200 = 0.10. Mar: (30+30)/2/100 = 0.30
assert t["initial_month"] == pd.Period("2021-01", "M") and close(t["initial_turnover"], 0.50)
assert np.allclose(t["monthly"].values, [0.10, 0.30]) and close(t["average"], 0.20)
# A month with no executed trades counts as 0: extend the range to April
t2 = m.monthly_turnover(trades, values, end="2021-04-30")
assert np.allclose(t2["monthly"].values, [0.10, 0.30, 0.0])
print("ok  monthly turnover")

# ---- loading portfolio_value.csv from text, and column checks
pv_csv = "date,portfolio_value_usd,btc_value_usd,sp500_value_usd\n2021-01-02,101,99,\n2021-01-01,100,100,3700\n"
pv = m.load_portfolio_values(io.StringIO(pv_csv))
assert list(pv.index) == list(pd.to_datetime(["2021-01-01", "2021-01-02"]))   # sorted by date
try:
    m.load_portfolio_values(io.StringIO("date,portfolio_value_usd\n2021-01-01,100\n"))
    raise AssertionError("missing columns should raise")
except ValueError:
    pass
print("ok  loaders")

# ---- compute_all_metrics on a date range uses the prior close as base
vals = pd.DataFrame({
    "portfolio_value_usd": daily([100, 110, 121, 133.1]),
    "btc_value_usd": daily([100, 105, 110.25, 115.7625]),
    "sp500_value_usd": daily([100, 101, 102, 103]),   # 2021-01-01 is a Friday; weekend rows get dropped
})
res = m.compute_all_metrics(vals, start="2021-01-02", end="2021-01-03")
assert res["start"] == pd.Timestamp("2021-01-01").date()       # base row = prior close
assert close(res["total_return"], 0.21)                         # 121 / 100 - 1 (both days of +10%)
assert close(res["cagr"], 1.21 ** (365 / 2) - 1)
assert res["max_drawdown"] == 0.0
# The holdout is refused by default
try:
    m.compute_all_metrics(vals, end="2025-11-01")
    raise AssertionError("holdout should be refused")
except ValueError:
    pass
print("ok  compute_all_metrics range and holdout guard")

# ---- sub-periods on a synthetic daily series 2020-06-30 .. 2025-10-31 (seeded random walk)
rng = np.random.default_rng(0)
days = pd.date_range("2020-06-30", "2025-10-31", freq="D")
port = 100 * np.cumprod(1 + rng.normal(0.001, 0.04, len(days)))
btcv = 100 * np.cumprod(1 + rng.normal(0.001, 0.035, len(days)))
spxv = pd.Series(100 * np.cumprod(1 + rng.normal(0.0003, 0.01, len(days))), index=days)
spxv[spxv.index.day_of_week >= 5] = np.nan              # S&P empty on weekends
big = pd.DataFrame({"portfolio_value_usd": port, "btc_value_usd": btcv, "sp500_value_usd": spxv}, index=days)
sub = m.compute_sub_periods(big)
assert list(sub["period"]) == ["2020-21", "2022", "2023 to Oct 2025"]
assert str(sub["start"].iloc[1]) == "2021-12-31" and str(sub["end"].iloc[1]) == "2022-12-31"
for c in ["cagr", "ann_volatility", "sharpe", "sortino", "max_drawdown", "beta_btc", "beta_sp500",
          "pct_months_beating_btc"]:
    assert sub[c].notna().all(), c
# S&P column on its own uses trading days and 252 a year
spx_res = m.compute_all_metrics(big, start="2022-01-01", end="2022-12-31", col="sp500_value_usd")
assert spx_res["periods_per_year"] == 252
print("ok  sub-periods")

print("\nALL METRICS TESTS PASSED")
