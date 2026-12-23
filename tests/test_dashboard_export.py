"""Offline test for dashboard/export.py, the JSON file the React dashboard reads.

Importing test_dashboard_data builds its made-up CSV files in the system temp folder (and runs its
checks); this test reuses those files. It never reads the real results/ or logs/. No API calls.

Run:
    .\\.venv\\Scripts\\python.exe tests\\test_dashboard_export.py
"""
import json
import math
import sys
from datetime import datetime, timezone

import pandas as pd

# Also puts the project root on sys.path, so "config" and "dashboard" import below
from test_dashboard_data import LOGS, PAPER, RES, TMP

import config
from dashboard import data, export

config.BACKTEST_START = "2025-10-01"   # in memory only: the made-up values start in late 2025
LOG = LOGS / "api_calls.csv"
NOW = datetime(2026, 11, 14, 12, 0, tzinfo=timezone.utc)   # fixed "today" for the API budget
PAPER_H = PAPER / "holdings.csv"
H_COLS = ["date", "coin", "units", "price_usd", "value_usd", "weight", "target_weight"]


def build(mode, log=LOG):
    """One export from the made-up files, checked to be strict JSON (no NaN, no numpy types)."""
    out = export.build_export(mode, RES, PAPER, log, now=NOW)
    json.dumps(out, allow_nan=False)   # raises on NaN, infinity or a numpy/pandas type
    return out


# ---------------------------------------------------------------- BACKTEST
out = build("BACKTEST")
d = data.load_mode_data("BACKTEST", RES, PAPER)
assert list(out) == ["mode", "dataTo", "config", "status", "values", "firstValue", "lastValue", "metrics",
                     "paperDrawdown", "paperTotalReturn",
                     "feesPaid", "monthly", "holdings", "trades", "preview"], list(out)
assert out["mode"] == "BACKTEST" and out["dataTo"] == "2025-10-31"   # holdout rows are cut
assert [r[0] for r in out["values"]] == ["2025-09-30", "2025-10-31"], "month-end rows only"
assert out["values"][-1][1] == d["values"]["portfolio_value_usd"].iloc[-1]
assert out["firstValue"] == {"portfolio": 100.0, "btc": 100.0, "sp500": 100.0}
assert out["lastValue"] == {"portfolio": 131.0, "btc": 162.0, "sp500": 115.5}
assert out["feesPaid"] == data.fees_paid(d["trades"])
assert math.isclose(sum(t["fee"] for t in out["trades"] if t["executed"]), out["feesPaid"])
m = data.overview_metrics(d["values"], d["trades"], "2025-10-01")
for name in ("portfolio", "btc", "sp500"):
    assert out["metrics"][name] == {"totalReturn": m[name]["total_return"], "cagr": m[name]["cagr"],
                                    "maxDrawdown": m[name]["max_drawdown"]}, name
assert out["paperDrawdown"] is None and out["paperTotalReturn"] is None
year = out["monthly"][0]
assert year["year"] == 2025 and len(year["months"]) == 12 and year["months"][8] is None
assert math.isclose(year["months"][9], 0.31) and math.isclose(year["total"], 0.31)
assert out["holdings"]["asOf"] == "2025-10-31" and out["holdings"]["targetDate"] == "2025-10-01"
aaa, usd = out["holdings"]["rows"][0], out["holdings"]["rows"][2]
assert list(aaa) == ["coin", "units", "valueUsd", "weight", "targetWeight", "driftPp", "isCash"]
assert aaa["coin"] == "AAA" and math.isclose(aaa["driftPp"], 15.0) and aaa["isCash"] is False
assert usd["coin"] == "USD" and usd["isCash"] is True
assert [t["coin"] for t in out["trades"]] == ["AAA", "BBB", "CCC"], "file order"
assert out["trades"][0] == {"date": "2025-10-01", "coin": "AAA", "side": "buy", "qty": 1.0, "price": 60.0,
                            "fee": 0.54, "status": "filled", "skipReason": None, "skipped": False,
                            "executed": True}
assert out["trades"][2]["skipReason"] == "under $2"
assert out["trades"][2]["skipped"] is True and out["trades"][2]["executed"] is False
assert out["preview"]["date"] == "2026-12-01" and out["preview"]["startValue"] == 100.0
assert list(out["preview"]["rows"][0]) == ["coin", "action", "currentWeight", "targetWeight", "tradeUsd",
                                          "estFeeUsd"]
assert out["config"] == {
    "backtestStart": "2025-10-01", "paperStartCash": config.PAPER_STARTING_CASH_USD,
    "portfolioSize": config.PORTFOLIO_SIZE, "driftDefault": config.DASHBOARD_DRIFT_THRESHOLD_PP,
    "driftOptions": config.DASHBOARD_DRIFT_THRESHOLD_OPTIONS, "rebalanceDay": config.REBALANCE_DAY,
    "budgetLimit": config.BLOCKWORKS_MONTHLY_REQUEST_LIMIT,
    "budgetWarnShare": config.DASHBOARD_BUDGET_WARN_SHARE, "staleHours": config.DASHBOARD_STALE_HOURS}
assert out["status"] == {"lastRefresh": "2026-11-10T10:00:00+00:00", "budgetUsed": 2, "budgetMonth": "2026-11"}
print("BACKTEST export OK")

# ---------------------------------------------------------------- PAPER, one logged month
# The imported test leaves one made-up paper month behind; the made-up trades hold one PAPER row
p = build("PAPER")
assert p["values"] == [["2026-12-01", 100.0, None, None]], "must not be empty, and no benchmark lines"
assert p["metrics"] is None and p["monthly"] is None
assert p["firstValue"] == p["lastValue"] == {"portfolio": 100.0, "btc": None, "sp500": None}
assert p["paperDrawdown"] == 0.0 and p["dataTo"] == "2026-12-01"
assert p["paperTotalReturn"] == 100.0 / config.PAPER_STARTING_CASH_USD - 1
assert len(p["trades"]) == 1 and p["feesPaid"] == 0.06 and p["holdings"]["asOf"] == "2026-12-01"
print("PAPER export with one month OK")

# ---------------------------------------------------------------- PAPER, two logged months
pd.DataFrame([["2026-11-01", "AAA", 1.0, 125.0, 125.0, 1.0, 1.0],
              ["2026-12-01", "AAA", 1.0, 100.0, 100.0, 1.0, 1.0]], columns=H_COLS).to_csv(PAPER_H, index=False)
cash = config.PAPER_STARTING_CASH_USD
config.PAPER_STARTING_CASH_USD = 80.0   # in memory only, so the expected return is not zero
p = build("PAPER")
config.PAPER_STARTING_CASH_USD = cash
assert math.isclose(p["paperTotalReturn"], 0.25)   # last value 100 against 80 starting cash
assert [r[1] for r in p["values"]] == [125.0, 100.0] and all(r[2] is None and r[3] is None for r in p["values"])
assert math.isclose(p["paperDrawdown"], -0.2)
print("PAPER export with two months OK")

# ---------------------------------------------------------------- PAPER, nothing logged
PAPER_H.unlink()
p = build("PAPER")
assert all(p[k] is None for k in ("values", "firstValue", "lastValue", "metrics", "paperDrawdown",
                                  "paperTotalReturn", "monthly", "holdings", "dataTo"))
assert p["preview"]["startValue"] == config.PAPER_STARTING_CASH_USD
print("PAPER export with no month OK")

# ---------------------------------------------------------------- LIVE and missing files
live = build("LIVE", log=LOGS / "missing.csv")
assert all(live[k] is None for k in ("values", "firstValue", "lastValue", "metrics", "paperDrawdown",
                                     "monthly", "holdings", "trades", "preview", "dataTo"))
assert live["feesPaid"] == 0.0 and live["paperTotalReturn"] is None
assert live["status"] == {"lastRefresh": None, "budgetUsed": 0, "budgetMonth": "2026-11"}
empty = export.build_export("BACKTEST", TMP / "nothing", TMP / "nothing", TMP / "missing.csv", now=NOW)
json.dumps(empty, allow_nan=False)
assert all(empty[k] is None for k in ("values", "metrics", "monthly", "holdings", "trades", "preview"))
print("LIVE and missing-file exports OK")

# ---------------------------------------------------------------- preview date on a build from git
# universe_*.csv is not in git, so the hosted build only has the small preview_date.txt
BARE = TMP / "bare_paper"
BARE.mkdir(parents=True, exist_ok=True)
(BARE / "preview_date.txt").write_text("2026-12-01\n", encoding="utf-8")
assert export.build_export("BACKTEST", RES, BARE, LOG, now=NOW)["preview"]["date"] == "2026-12-01"
(BARE / "preview_date.txt").write_text("not a date", encoding="utf-8")
assert export.build_export("BACKTEST", RES, BARE, LOG, now=NOW)["preview"]["date"] is None
(BARE / "preview_date.txt").unlink()
print("preview date file OK")

# ---------------------------------------------------------------- first preview: all cash
# A preview that is all cash is the fund's first buy, so it starts from the starting cash,
# whatever the paper fund is worth by now
assert export._start_value(pd.DataFrame({"coin": ["BTC", "USD"], "current_weight": [0.0, 1.0]}), 98.87) == 100.0
assert export._start_value(pd.DataFrame({"coin": ["BTC", "USD"], "current_weight": [0.8, 0.2]}), 98.87) == 98.87
print("starting cash OK")

# The export must stay free of the Streamlit and Plotly libraries
assert "streamlit" not in sys.modules and "plotly" not in sys.modules
print("ALL DASHBOARD EXPORT TESTS PASSED")
