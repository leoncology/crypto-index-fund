"""Write the dashboard's figures to web/public/data.json for the React site.

Every metric is computed here (through dashboard/data.py and backtest/metrics.py); the browser only
formats, filters, sorts and draws. Everything is read from files the pipeline already wrote: no API
calls, no Streamlit, no Plotly. Dates are "YYYY-MM-DD" text and every missing value is null.

Run (writes the file for config.DASHBOARD_MODE):
    .\\.venv\\Scripts\\python.exe -m dashboard.export
"""
import json
import math
from datetime import date, datetime, timezone
from pathlib import Path

import pandas as pd

from dashboard import data   # also puts the project root on sys.path, so "config" imports below

import config
from backtest import metrics

OUT_PATH = Path(__file__).resolve().parent.parent / "web" / "public" / "data.json"
# Short name used in the JSON -> column in the values table
SERIES = {"portfolio": "portfolio_value_usd", "btc": "btc_value_usd", "sp500": "sp500_value_usd"}


# ------------------------------------------------------------------ plain-Python conversions
def _num(x):
    """A plain float, or None for a missing value (NaN and infinity are not valid JSON)."""
    if x is None or pd.isna(x):
        return None
    x = float(x)   # also turns numpy numbers into plain Python ones
    return x if math.isfinite(x) else None


def _text(x):
    """A plain string, or None for a missing or blank cell."""
    if x is None or pd.isna(x) or not str(x).strip():
        return None
    return str(x)


def _day(x):
    """Any date-like value as "YYYY-MM-DD", or None."""
    if x is None or pd.isna(x):
        return None
    return pd.Timestamp(x).strftime("%Y-%m-%d")


# ------------------------------------------------------------------ one function per JSON section
def _config():
    """The settings the browser needs to label and colour things."""
    return {"backtestStart": config.BACKTEST_START,
            "paperStartCash": float(config.PAPER_STARTING_CASH_USD),
            "portfolioSize": config.PORTFOLIO_SIZE,
            "driftDefault": config.DASHBOARD_DRIFT_THRESHOLD_PP,
            "driftOptions": list(config.DASHBOARD_DRIFT_THRESHOLD_OPTIONS),
            "rebalanceDay": config.REBALANCE_DAY,
            "budgetLimit": config.BLOCKWORKS_MONTHLY_REQUEST_LIMIT,
            "budgetWarnShare": config.DASHBOARD_BUDGET_WARN_SHARE,
            "staleHours": config.DASHBOARD_STALE_HOURS}


def _status(log_path, now):
    """Last successful data pull and this month's request count, from the API log."""
    last = data.last_refresh(log_path)
    return {"lastRefresh": None if last is None or pd.isna(last) else last.isoformat(),
            "budgetUsed": data.api_budget_used(log_path, now=now),
            "budgetMonth": f"{now:%Y-%m}"}   # the month that count belongs to


def _row_values(row):
    """One row of the values table as {portfolio, btc, sp500}."""
    return {name: _num(row[col]) for name, col in SERIES.items()}


def _metrics(values, trades):
    """Total return, CAGR and max drawdown for the portfolio and both benchmarks (BACKTEST only)."""
    all_metrics = data.overview_metrics(values, trades, config.BACKTEST_START)
    return {name: {"totalReturn": _num(m["total_return"]), "cagr": _num(m["cagr"]),
                   "maxDrawdown": _num(m["max_drawdown"])}
            for name, m in all_metrics.items()}


def _monthly(values):
    """Calendar-month returns of the portfolio, one entry per year."""
    wide = data.monthly_return_table(values, config.BACKTEST_START)
    return [{"year": int(year),
             "months": [_num(row[month]) for month in range(1, 13)],   # None = month not covered
             "total": _num(row["Year"])}
            for year, row in wide.iterrows()]


def _holdings(holdings):
    """The newest holdings block, with targets filled from the last rebalance."""
    as_of, block, target_date = data.latest_holdings(holdings)
    rows = [{"coin": str(r["coin"]), "units": _num(r["units"]), "valueUsd": _num(r["value_usd"]),
             "weight": _num(r["weight"]), "targetWeight": _num(r["target_weight"]),
             "driftPp": _num(r["drift_pp"]), "isCash": bool(r["is_cash"])}
            for _, r in block.iterrows()]
    return {"asOf": _day(as_of), "targetDate": _day(target_date), "rows": rows}


def _trades(trades):
    """Every trade row of this mode, in file order, flagged as skipped and/or executed."""
    skipped = data.is_skipped(trades)
    executed = trades.index.isin(metrics.executed_trades(trades).index)   # the rows that count toward fees
    return [{"date": _day(r["date"]), "coin": str(r["coin"]), "side": _text(r["side"]),
             "qty": _num(r["qty"]), "price": _num(r["price_usd"]), "fee": _num(r["fee_usd"]),
             "status": _text(r["status"]), "skipReason": _text(r["skip_reason"]),
             "skipped": bool(skip), "executed": bool(done)}
            for (_, r), skip, done in zip(trades.iterrows(), skipped, executed)]


def _saved_date(paper_dir):
    """The date paper/publish_results.py saved, for builds that lack the universe files (git skips them)."""
    path = Path(paper_dir or config.PAPER_DIR) / "preview_date.txt"
    if not path.exists():
        return None
    try:
        return date.fromisoformat(path.read_text(encoding="utf-8").strip())
    except ValueError:   # a damaged file means "date unknown", not a failed build
        return None


def _start_value(preview, start_value):
    """An all-cash preview is the first buy, so it starts from the paper starting cash. The value
    passed in comes from the newest logged month, which can be later than that preview."""
    if preview.loc[preview["coin"] == data.CASH, "current_weight"].sum() >= 0.999:
        return config.PAPER_STARTING_CASH_USD
    return start_value


def _preview(preview, preview_date, start_value):
    """The planned orders of the next rebalance."""
    rows = [{"coin": str(r["coin"]), "action": _text(r["action"]),
             "currentWeight": _num(r["current_weight"]), "targetWeight": _num(r["target_weight"]),
             "tradeUsd": _num(r["trade_usd"]), "estFeeUsd": _num(r["est_fee_usd"])}
            for _, r in preview.iterrows()]
    return {"date": _day(preview_date), "startValue": _num(start_value), "rows": rows}


# ------------------------------------------------------------------ the whole file
def build_export(mode, results_dir=None, paper_dir=None, log_path=None, now=None):
    """Everything the site shows for one mode, as plain Python types ready for json.dumps."""
    now = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    log_path = log_path or config.LOG_DIR / "api_calls.csv"
    d = data.load_mode_data(mode, results_dir, paper_dir)
    values, trades = d["values"], d["trades"]
    backtest = mode == "BACKTEST" and values is not None

    out = {"mode": mode, "dataTo": _day(d["data_to"]), "config": _config(), "status": _status(log_path, now),
           "values": None, "firstValue": None, "lastValue": None,
           "metrics": _metrics(values, trades) if backtest else None,
           "paperDrawdown": None,
           "paperTotalReturn": None,
           "feesPaid": data.fees_paid(trades),
           "monthly": _monthly(values) if backtest else None,
           "holdings": None if d["holdings"] is None else _holdings(d["holdings"]),
           "trades": None if trades is None else _trades(trades),
           "preview": None if d["preview"] is None else
                      _preview(d["preview"], d["preview_date"] or _saved_date(paper_dir),
                               _start_value(d["preview"], d["start_value"]))}
    if values is not None:
        # The chart gets month-end rows; first and last value come from the full table
        out["values"] = [[_day(day), *_row_values(row).values()]
                         for day, row in data.month_end(values).iterrows()]
        out["firstValue"] = _row_values(values.iloc[0])
        out["lastValue"] = _row_values(values.iloc[-1])
        if mode == "PAPER":   # paper has no metrics block, only its own drawdown (0 with one month)
            out["paperDrawdown"] = _num(metrics.max_drawdown(values["portfolio_value_usd"])["max_drawdown"])
            # Paper return is measured from the starting cash, not from the first logged month
            out["paperTotalReturn"] = _num(values["portfolio_value_usd"].iloc[-1]
                                           / config.PAPER_STARTING_CASH_USD - 1)
    return out


def main():
    """Write web/public/data.json for the mode set in config.py."""
    out = build_export(data.current_mode())
    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)   # the web project may not exist yet
    # allow_nan=False makes a stray NaN fail here instead of producing a file the browser cannot read
    OUT_PATH.write_text(json.dumps(out, allow_nan=False), encoding="utf-8")
    last = out["lastValue"]["portfolio"] if out["lastValue"] else None
    print(f"Wrote {OUT_PATH} ({out['mode']}, data to {out['dataTo']}, last portfolio value {last})")


if __name__ == "__main__":
    main()
