"""Offline test for paper/run_rebalance.py on made-up data.

Uses the fake clean tables of tests/test_end_to_end.py (2019-07-01 to 2020-12-31), written to
<system temp>/crypto_trader_tests/paper, never to the real data/ or results/. No API calls.

Checks:
  - the paper universe for a date equals universe/build_universe.py's in_universe rows;
  - from all cash, the paper target weights equal the backtest's first-rebalance targets;
  - intended prices are the D-1 close plus slippage; status "intended", mode PAPER;
  - a preview (no --log) changes neither trades.csv nor the paper portfolio;
  - --log appends PAPER rows, keeps BACKTEST rows, never touches the backtest's holdings.csv;
  - logging the same date twice, or an earlier date, is refused;
  - the next month uses the paper holdings as incumbents (buffer);
  - a date whose prior-day close is not in the data is refused;
  - rerunning the backtest keeps the PAPER rows and replaces only its BACKTEST rows.

Run:
    .\\.venv\\Scripts\\python.exe tests\\test_paper_rebalance.py
"""
import subprocess
import sys
import tempfile
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
PY = ROOT / ".venv" / "Scripts" / "python.exe"
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "tests"))
import config  # noqa: E402
import test_end_to_end as te  # noqa: E402  (reuse its fake-data maker; its main part does not run)

HERE = Path(tempfile.gettempdir()) / "crypto_trader_tests" / "paper"  # outside the project
te.HERE, te.CLEAN = HERE, HERE / "clean"  # make_clean() writes here instead of .../e2e
CLEAN, UNI, RES, RES_X, PAPER = HERE / "clean", HERE / "uni", HERE / "results", HERE / "res_x", HERE / "paper"


def run(args, ok=True):
    r = subprocess.run([str(PY), *map(str, args)], capture_output=True, text=True, cwd=ROOT)
    if ok and r.returncode != 0:
        print(r.stdout, r.stderr)
        raise SystemExit(f"step failed: {args}")
    return r


def backtest(start, res):
    run(["backtest/run_backtest.py", "--start", start, "--end", "2020-12-31", "--clean-dir", CLEAN,
         "--universe-file", UNI / "universe_monthly.csv", "--results-dir", res,
         "--sp500-file", CLEAN / "sp500.csv", "--no-download"])


def paper(date, log=False, ok=True):
    args = ["paper/run_rebalance.py", "--date", date, "--clean-dir", CLEAN,
            "--results-dir", RES, "--paper-dir", PAPER] + (["--log"] if log else [])
    return run(args, ok)


te.make_clean()
run(["universe/build_universe.py", "--clean-dir", CLEAN, "--out-dir", UNI,
     "--start", "2020-07-01", "--end", "2020-12-01"])
backtest("2020-07-01", RES)                         # BACKTEST rows in RES/trades.csv
trades0 = pd.read_csv(RES / "trades.csv")
holdings_bt = (RES / "holdings.csv").read_bytes()  # must never change because of paper runs
n_bt = (trades0["mode"] == "BACKTEST").sum()
assert n_bt > 0 and set(trades0["mode"]) == {"BACKTEST"}

# ---- preview only ----
r = paper("2020-12-01")
assert "NO ORDERS PLACED" in r.stdout
assert pd.read_csv(RES / "trades.csv").equals(trades0), "preview changed trades.csv"
assert not (PAPER / "portfolio.csv").exists(), "preview wrote the paper portfolio"
prev = pd.read_csv(RES / "rebalance_preview.csv")
assert list(prev.columns) == ["coin", "action", "current_weight", "target_weight", "trade_usd"]
assert set(prev["action"]) <= {"enter", "exit", "hold"}
assert abs(prev["target_weight"].sum() - 1) < 1e-9 and (prev["target_weight"] <= config.WEIGHT_CAP + 1e-12).all()
assert prev.loc[prev["coin"] == "USD", "current_weight"].item() == 1.0  # starts as $100 cash
print("preview: columns exact, weights sum to 1, nothing logged")

# Universe matches build_universe.py for the same date
paper_uni = pd.read_csv(PAPER / "universe_2020-12-01.csv")
bu_uni = pd.read_csv(UNI / "universe_monthly.csv")
bu_set = set(bu_uni[(bu_uni["rebalance_date"] == "2020-12-01") & bu_uni["in_universe"]]["asset_id"])
assert set(paper_uni.loc[paper_uni["in_universe"], "asset_id"]) == bu_set
# Target weights match the backtest's first rebalance from all cash on the same date
backtest("2020-12-01", RES_X)
bt_h = pd.read_csv(RES_X / "holdings.csv")
bt_t = bt_h[(bt_h["date"] == "2020-12-01") & (bt_h["coin"] != "USD")].set_index("coin")["target_weight"]
pv_t = prev[prev["coin"] != "USD"].set_index("coin")["target_weight"]
assert set(bt_t[bt_t > 0].index) == set(pv_t[pv_t > 0].index)
assert (bt_t[bt_t > 0] - pv_t[bt_t[bt_t > 0].index]).abs().max() < 1e-12
print(f"universe and target weights match the backtest for 2020-12-01 ({len(pv_t)} coins)")

# ---- log it ----
paper("2020-12-01", log=True)
t1 = pd.read_csv(RES / "trades.csv")
pp = t1[t1["mode"] == "PAPER"]
assert len(pp) > 0 and set(pp["status"]) <= {"intended", "skipped"} and "filled" not in set(pp["status"])
assert set(pp["timestamp"]) == {"2020-12-01"}
assert t1[t1["mode"] == "BACKTEST"].reset_index(drop=True).equals(trades0), "BACKTEST rows changed"
assert (RES / "holdings.csv").read_bytes() == holdings_bt, "backtest holdings.csv was touched"
# Intended price = close of 2020-11-30 times (1 + slippage) for buys
px = pd.read_csv(CLEAN / "prices_daily.csv")
close_prior = px[px["date"] == "2020-11-30"].set_index("symbol")["close"]
ratios = (pp["price_usd"].values / close_prior[pp["coin"]].values).round(6)
assert set(ratios) <= {1 + config.SLIPPAGE_LARGE, 1 + config.SLIPPAGE_SMALL}, set(ratios)
port = pd.read_csv(PAPER / "portfolio.csv")
cash = port.loc[port["asset_id"] == "USD", "units"].item()
assert 0 <= cash < 1 and len(port) - 1 == (pp["status"] == "intended").sum()
go = pp[pp["status"] == "intended"]  # skipped rows spend nothing
spent = (go["qty"] * go["price_usd"] + go["fee_usd"]).sum()
assert abs(spent + cash - config.PAPER_STARTING_CASH_USD) < 1e-9  # every dollar accounted for
print(f"logged {len(pp)} PAPER rows; BACKTEST rows and holdings.csv untouched; cash left ${cash:.4f}")

# ---- the same date twice, or an earlier date: refused, nothing written ----
r = paper("2020-12-01", log=True, ok=False)
assert r.returncode != 0 and "already logged" in (r.stdout + r.stderr)
r = paper("2020-11-01", log=True, ok=False)
assert r.returncode != 0 and "before the last logged" in (r.stdout + r.stderr)
assert pd.read_csv(RES / "trades.csv").equals(t1)
print("double logging and out-of-order logging refused")

# ---- next month: paper holdings are the incumbents ----
held = set(port.loc[port["asset_id"] != "USD", "coin"])
paper("2021-01-01", log=True)
prev2 = pd.read_csv(RES / "rebalance_preview.csv")
uni2 = pd.read_csv(PAPER / "universe_2021-01-01.csv")
in_uni = set(uni2.loc[uni2["in_universe"], "symbol"])
assert len(in_uni) <= config.BUFFER_RANK  # so every incumbent still in the universe ranks <= 15
hold = set(prev2.loc[prev2["action"] == "hold", "coin"]) - {"USD"}
assert hold == held & in_uni, (hold, held & in_uni)  # buffer: all of them are kept
assert set(prev2.loc[prev2["action"] == "exit", "coin"]) == held - in_uni
log = pd.read_csv(PAPER / "rebalance_log.csv")
assert list(log["rebalance_date"]) == ["2020-12-01", "2021-01-01"]
ph = pd.read_csv(PAPER / "holdings.csv")
assert list(ph.columns) == ["date", "coin", "units", "price_usd", "value_usd", "weight", "target_weight"]
assert set(ph["date"]) == {"2020-12-01", "2021-01-01"}
print(f"2021-01-01: {len(hold)} incumbents held, {len(held - in_uni)} exits; log has 2 dates")

# ---- data does not reach the prior day: refused ----
r = paper("2021-02-01", ok=False)
assert r.returncode != 0 and "Data ends" in (r.stdout + r.stderr)
r = paper("2021-01-15", ok=False)
assert r.returncode != 0
print("dates past the data and non-rebalance days refused")

# ---- the backtest rewrites only its own rows ----
t2 = pd.read_csv(RES / "trades.csv")
backtest("2020-07-01", RES)
t3 = pd.read_csv(RES / "trades.csv")
assert t3[t3["mode"] == "PAPER"].reset_index(drop=True).equals(t2[t2["mode"] == "PAPER"].reset_index(drop=True))
assert (t3["mode"] == "BACKTEST").sum() == n_bt
print("backtest rerun kept the PAPER rows and replaced only BACKTEST rows")
print("PAPER REBALANCE TEST PASSED")
