"""Offline test for the dashboard's data loading (dashboard/data.py), the refresh plan parser and
blockers (dashboard/refresh.py) and number formatting (dashboard/fmt.py).

Builds tiny made-up CSV files in <system temp>/crypto_trader_tests/dashboard (never the real results/
or logs/), then checks each function with plain asserts. No API calls, no Streamlit server.

Run:
    .\\.venv\\Scripts\\python.exe tests\\test_dashboard_data.py
"""
import shutil
import sys
import tempfile
from datetime import date, datetime, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import config  # noqa: E402
from dashboard import data, fmt, refresh  # noqa: E402

TMP = Path(tempfile.gettempdir()) / "crypto_trader_tests" / "dashboard"
shutil.rmtree(TMP, ignore_errors=True)
RES, PAPER, LOGS = TMP / "results", TMP / "results" / "paper", TMP / "logs"
for d in (RES, PAPER, LOGS):
    d.mkdir(parents=True)

# ---------------------------------------------------------------- made-up files
# Values: 2025-09-30 base row ($100) to 2025-11-05; rows after PRE_HOLDOUT_END (2025-10-31) must be cut
days = pd.date_range("2025-09-30", "2025-11-05", freq="D")
pv = pd.DataFrame({"date": days.strftime("%Y-%m-%d"),
                   "portfolio_value_usd": [100 + i for i in range(len(days))],
                   "btc_value_usd": [100 + 2 * i for i in range(len(days))],
                   "sp500_value_usd": [100 + 0.5 * i for i in range(len(days))]})
pv.to_csv(RES / "portfolio_value.csv", index=False)

# Holdings: a rebalance block with targets, then a last-day block without targets (like the real file)
pd.DataFrame([
    ["2025-10-01", "AAA", 1.0, 60.0, 60.0, 0.60, 0.55],
    ["2025-10-01", "BBB", 2.0, 20.0, 40.0, 0.40, 0.45],
    ["2025-10-01", "USD", 0.0, 1.0, 0.0, 0.0, 0.0],
    ["2025-10-31", "AAA", 1.0, 70.0, 70.0, 0.70, None],
    ["2025-10-31", "BBB", 2.0, 15.0, 30.0, 0.30, None],
    ["2025-10-31", "USD", 0.0, 1.0, 0.0, 0.0, None],
], columns=["date", "coin", "units", "price_usd", "value_usd", "weight", "target_weight"]).to_csv(
    RES / "holdings.csv", index=False)

# Trades: two BACKTEST fills, one BACKTEST skip, one PAPER intended row
pd.DataFrame([
    ["2025-10-01", "AAA", "buy", 1.0, 60.0, 0.54, "filled", None, "BACKTEST"],
    ["2025-10-01", "BBB", "sell", 0.5, 20.0, 0.09, "filled", None, "BACKTEST"],
    ["2025-10-01", "CCC", "buy", 0.1, 10.0, 0.0, "skipped", "under $2", "BACKTEST"],
    ["2026-12-01", "AAA", "buy", 0.1, 70.0, 0.06, "intended", None, "PAPER"],
], columns=["timestamp", "coin", "side", "qty", "price_usd", "fee_usd", "status", "skip_reason", "mode"]).to_csv(
    RES / "trades.csv", index=False)

# Preview + the universe record whose name gives its date
pd.DataFrame([["AAA", "enter", 0.0, 0.6, 60.0], ["BBB", "hold", 0.2, 0.4, 20.0], ["CCC", "exit", 0.1, 0.0, -10.0],
              ["USD", "hold", 0.7, 0.0, 0.0]],
             columns=["coin", "action", "current_weight", "target_weight", "trade_usd"]).to_csv(
    RES / "rebalance_preview.csv", index=False)
(PAPER / "universe_2026-11-01.csv").write_text("x\n1\n")
(PAPER / "universe_2026-12-01.csv").write_text("x\n1\n")

# API log: only Blockworks rows with an HTTP status in the current month count
now = datetime(2026, 11, 14, 12, 0, tzinfo=timezone.utc)
pd.DataFrame([
    ["2026-11-10T10:00:00+00:00", "blockworks", "/q", False, "200"],
    ["2026-11-10T11:00:00+00:00", "blockworks", "/q", False, "429"],
    ["2026-11-10T12:00:00+00:00", "blockworks", "/q", False, "dry_run"],
    ["2026-11-10T13:00:00+00:00", "blockworks", "/q", True, "cached"],
    ["2026-11-11T09:30:00+00:00", "coinbase", "/p", False, "200"],
    ["2026-10-31T23:00:00+00:00", "blockworks", "/q", False, "200"],
], columns=["time_utc", "source", "endpoint", "cached", "status"]).to_csv(LOGS / "api_calls.csv", index=False)

# ---------------------------------------------------------------- values
v = data.load_values(RES / "portfolio_value.csv", cut=config.PRE_HOLDOUT_END)
assert v.index[-1] == pd.Timestamp("2025-10-31"), "values must be cut at the pre-holdout end"
me = data.month_end(v)
assert list(me.index) == [pd.Timestamp("2025-09-30"), pd.Timestamp("2025-10-31")], me.index
w = data.window(me)
assert (w.iloc[0] == 100).all(), "every line starts at $100"
mt = data.monthly_return_table(v, "2025-10-01")
assert list(mt.index) == [2025] and abs(mt.loc[2025, 10] - (131 / 100 - 1)) < 1e-12, mt
assert abs(mt.loc[2025, "Year"] - 0.31) < 1e-12 and pd.isna(mt.loc[2025, 9])
print("values: cut, month-end, rebase and monthly table OK")

# ---------------------------------------------------------------- holdings
h = data.load_holdings(RES / "holdings.csv", cut=config.PRE_HOLDOUT_END)
as_of, block, tdate = data.latest_holdings(h)
assert as_of == "2025-10-31" and tdate == "2025-10-01", (as_of, tdate)
aaa = block.set_index("coin").loc["AAA"]
assert abs(aaa["target_weight"] - 0.55) < 1e-12 and abs(aaa["drift_pp"] - 15.0) < 1e-9, aaa
assert block.set_index("coin").loc["USD", "is_cash"]
print("holdings: targets taken from the last rebalance, drift in pp OK")

# ---------------------------------------------------------------- trades
t = data.load_trades(RES / "trades.csv", "BACKTEST", cut=config.PRE_HOLDOUT_END)
assert len(t) == 3 and set(t["mode"]) == {"BACKTEST"}
assert abs(data.fees_paid(t) - 0.63) < 1e-12, "fees count executed trades only"
assert len(data.filter_trades(t, status="Skipped")) == 1 and len(data.filter_trades(t, status="Filled")) == 2
assert len(data.filter_trades(t, coins=["ZZZ"])) == 0, "a filter can return nothing"
assert len(data.filter_trades(t, start=date(2025, 10, 2))) == 0
paper_t = data.load_trades(RES / "trades.csv", "PAPER")
assert len(paper_t) == 1 and data.fees_paid(paper_t) == 0.06
print("trades: mode filter, fees, Filled/Skipped/coin/date filters OK")

# ---------------------------------------------------------------- preview
p, pdate = data.load_preview(RES, PAPER)
assert pdate == date(2026, 12, 1), "preview date = newest universe_<date>.csv"
assert abs(p.set_index("coin").loc["AAA", "est_fee_usd"] - 60 * config.TAKER_FEE * config.COST_MULTIPLIER) < 1e-12
assert p.set_index("coin").loc["USD", "est_fee_usd"] == 0.0
print("preview: date and estimated fees OK")

# ---------------------------------------------------------------- API log
assert data.api_budget_used(LOGS / "api_calls.csv", now=now) == 2, "200 + 429 this month; not dry_run/cached/coinbase"
assert data.last_refresh(LOGS / "api_calls.csv") == datetime(2026, 11, 10, 10, 0, tzinfo=timezone.utc)
assert data.api_budget_used(TMP / "missing.csv") == 0 and data.last_refresh(TMP / "missing.csv") is None
print("API budget and last refresh OK")

# ---------------------------------------------------------------- dates
assert data.next_rebalance_date(date(2026, 11, 14)) == date(2026, 12, 1)
assert data.next_rebalance_date(date(2026, 12, 31)) == date(2027, 1, 1)
assert data.next_rebalance_date(date(2026, 12, 1)) == date(2027, 1, 1), "on the 1st the next one is next month"
print("next rebalance date OK")

# ---------------------------------------------------------------- whole modes
bt = data.load_mode_data("BACKTEST", RES, PAPER)
assert bt["data_to"] == date(2025, 10, 31) and bt["holdings"] is not None and len(bt["trades"]) == 3
pp_ = data.load_mode_data("PAPER", RES, PAPER)
assert pp_["values"] is None and pp_["holdings"] is None, "no paper month logged -> empty states"
assert pp_["start_value"] == config.PAPER_STARTING_CASH_USD and len(pp_["trades"]) == 1
live = data.load_mode_data("LIVE", RES, PAPER)
assert all(live[k] is None for k in ("values", "holdings", "trades", "preview")), "LIVE never shows data"
# A logged paper month: value = sum of value_usd on that date, no benchmark lines
pd.DataFrame([["2026-12-01", "AAA", 1.0, 60.0, 60.0, 0.6, 0.6], ["2026-12-01", "USD", 40.0, 1.0, 40.0, 0.4, 0.4]],
             columns=["date", "coin", "units", "price_usd", "value_usd", "weight", "target_weight"]).to_csv(
    PAPER / "holdings.csv", index=False)
pp_ = data.load_mode_data("PAPER", RES, PAPER)
assert pp_["values"]["portfolio_value_usd"].iloc[-1] == 100.0 and pp_["values"]["btc_value_usd"].isna().all()
assert pp_["start_value"] == 100.0 and pp_["data_to"] == date(2026, 12, 1)
print("BACKTEST / PAPER / LIVE bundles OK")

# ---------------------------------------------------------------- refresh plan parsing and blockers
sample = ("asset-marketcap: 400 coins, 300 alive, 100 skipped as dead feeds | 40 requests\n"
          "asset-price: 145 coins, 140 alive, 5 skipped as dead feeds | 15 requests\n"
          "Window: day after each coin's last cached day through 2026-11-13 (inclusive)\n"
          "Planned Blockworks calls: 55 | at 25/hour about 2.2 hours (3 hourly blocks) | mode: DRY RUN\n")
plan = refresh.parse_dry_run(sample)
assert plan["total"] == 55 and [n for _, n in plan["groups"]] == [40, 15] and plan["through"] == "2026-11-13"
try:
    refresh.parse_dry_run("Traceback: something broke")
    raise AssertionError("a failed dry run must raise")
except ValueError:
    pass
assert abs(refresh.hours_needed(55) - 55 / config.BLOCKWORKS_CALLS_PER_HOUR) < 1e-12 and refresh.hourly_blocks(55) == 3
saved = (config.DRY_RUN, config.MAX_API_CALLS)
try:
    config.DRY_RUN, config.MAX_API_CALLS = False, 100
    assert refresh.blockers(55, 0) == []
    assert any("left this month" in b for b in refresh.blockers(55, config.BLOCKWORKS_MONTHLY_REQUEST_LIMIT - 10))
    assert any("MAX_API_CALLS" in b for b in refresh.blockers(150, 0))
    assert any("Nothing to pull" in b for b in refresh.blockers(0, 0))
    config.DRY_RUN = True
    assert any("DRY_RUN" in b for b in refresh.blockers(5, 0)), "DRY_RUN on must block a real pull"
finally:
    config.DRY_RUN, config.MAX_API_CALLS = saved
print("refresh plan parser and blockers OK")

# ---------------------------------------------------------------- formatting
assert fmt.money(1174.6751) == "$1,174.68" and fmt.money(-3) == "−$3.00" and fmt.money(None) == "—"
assert fmt.pct(1.4505, 2, signed=True) == "+145.05%" and fmt.pct(-0.93, 1) == "−93.0%"
assert fmt.pp(-929.63, 2) == "−929.63 pp" and fmt.pp(0.0) == "+0.0 pp"
assert fmt.price(0.00000894) == "$0.00000894" and fmt.price(209.4) == "$209.40" and fmt.price(0.2421) == "$0.2421"
assert fmt.units(1201812.4) == "1,201,812" and fmt.units(0.0129) == "0.0129"
assert fmt.signed_money(19.1) == "+$19.10" and fmt.signed_money(-4.02) == "−$4.02"
print("formatting OK")
print("ALL DASHBOARD DATA TESTS PASSED")
