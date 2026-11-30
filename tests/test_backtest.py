"""Tests for backtest/run_backtest.py on made-up data.
Writes only inside <system temp>/crypto_trader_tests/bt_test, never to the real data/ or results/.

Run:
    .\\.venv\\Scripts\\python.exe tests\\test_backtest.py
"""
import shutil
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, r"C:\Crypto_Trader")
import config  # noqa: E402
from backtest import run_backtest as bt  # noqa: E402

HERE = Path(tempfile.gettempdir()) / "crypto_trader_tests" / "bt_test"  # outside the project
COINS = [f"A{i:02d}" for i in range(1, 13)]   # A01 = largest market cap ... A12 = smallest
SYMBOL = {c: c for c in COINS}
SYMBOL["A01"] = "BTC"                          # A01 plays BTC for the buy-and-hold benchmark
VOLUME = dict(zip(COINS, [x * 1e7 for x in [5, 1, 8, 2, 9, 3, 7, 4, 6, 10, 12, 11]]))
PRICE = {c: (10.0 if c == "A01" else 1.0) for c in COINS}  # constant prices: only costs move value


def close(a, b, tol=1e-9):
    return abs(a - b) <= tol


def make_data(folder, spike_day=None):
    """Write fake clean tables. spike_day: give A12 a huge market cap and volume on that day only."""
    if folder.exists():
        shutil.rmtree(folder)
    folder.mkdir(parents=True)
    days = pd.date_range("2019-12-01", "2020-10-31", freq="D")
    mc, px = [], []
    for i, c in enumerate(COINS, start=1):
        for d in days:
            m = (13 - i) * 1e9           # A01 12e9, A02 11e9, ... A12 1e9
            v = VOLUME[c]                # mixed turnover so composite scores differ
            if spike_day is not None and c == "A12" and d == pd.Timestamp(spike_day):
                m, v = 1e15, 1e15
            mc.append({"date": d.date(), "asset_id": c, "symbol": SYMBOL[c],
                       "circulating_marketcap": m, "fully_diluted_marketcap": m})
            px.append({"date": d.date(), "asset_id": c, "symbol": SYMBOL[c], "open": PRICE[c],
                       "high": PRICE[c], "low": PRICE[c], "close": PRICE[c], "volume": v})
    pd.DataFrame(mc).to_csv(folder / "marketcap_daily.csv", index=False)
    pd.DataFrame(px).to_csv(folder / "prices_daily.csv", index=False)
    pd.DataFrame({"asset_id": COINS, "symbol": [SYMBOL[c] for c in COINS],
                  "coinbase_product": [f"{SYMBOL[c]}-USD" for c in COINS]}).to_csv(
        folder / "assets.csv", index=False)
    pd.DataFrame({"product_id": [f"{SYMBOL[c]}-USD" for c in COINS],
                  "quote_min_size": [1] * len(COINS)}).to_csv(folder / "coinbase_listings.csv", index=False)
    # Universe: Jul all 12; Aug A03 leaves (11 coins); Sep only 4 coins (fewer than 10)
    uni = []
    for d, members in [("2020-07-01", COINS),
                       ("2020-08-01", [c for c in COINS if c != "A03"]),
                       ("2020-09-01", ["A01", "A02", "A04", "A05"])]:
        for c in COINS:
            uni.append({"rebalance_date": d, "asset_id": c, "in_universe": c in members})
    pd.DataFrame(uni).to_csv(folder / "universe_monthly.csv", index=False)
    # Fake S&P 500: weekdays only, one "." gap like FRED has on holidays
    sp_days = pd.bdate_range("2020-06-01", "2020-10-30")
    lv = [f"{3000 + k:.2f}" for k in range(len(sp_days))]
    lv[sp_days.get_loc(pd.Timestamp("2020-07-03"))] = "."   # US holiday style gap
    pd.DataFrame({"observation_date": sp_days.date, "SP500": lv}).to_csv(folder / "sp500.csv", index=False)


def run(folder, out):
    return bt.main(["--start", "2020-07-01", "--end", "2020-09-30", "--clean-dir", str(folder),
                    "--results-dir", str(out), "--sp500-file", str(folder / "sp500.csv"),
                    "--no-download"])


# ---------------------------------------------------------------- 1. hand-checked trade maths
def test_execute_by_hand():
    names = {}
    # Buy from all cash. Wanted: A $60, B $38.50, C $1.50. All three need 100 x 1.009 = $100.90 > $100,
    # so scale 0.99108; C becomes $1.4866 < $2 -> skipped. Then A + B need 98.5 x 1.009 = 99.3865 <= 100.
    units = {}
    cash, log = bt.execute_rebalance(units, 100.0, {"A": 0.60, "B": 0.385, "C": 0.015},
                                     {"A": 10.0, "B": 2.0, "C": 1.0},
                                     {"A": 0.001, "B": 0.003, "C": 0.003},
                                     {"A": 1, "B": 1, "C": 1}, 0.009, "2020-07-01", names)
    t = pd.DataFrame(log).set_index("coin")
    assert t.loc["C", "status"] == "skipped" and t.loc["C", "skip_reason"] == "under $2"
    assert "C" not in units and t.loc["C", "fee_usd"] == 0
    assert close(t.loc["A", "price_usd"], 10.01) and close(units["A"], 60 / 10.01)   # 5.994006
    assert close(t.loc["B", "price_usd"], 2.006) and close(units["B"], 38.5 / 2.006)  # 19.192423
    assert close(t.loc["A", "fee_usd"], 0.54) and close(t.loc["B", "fee_usd"], 0.3465)
    assert close(cash, 100 - 60.54 - 38.8465)   # 0.6135: C's $1.50 stayed in cash
    print(f"hand buy: cash left {cash:.4f} (expected 0.6135), C skipped under $2")

    # Sell: A (target 0, left the universe) sold in full; B trimmed from $20 to 20% of $70 = $14.
    units = {"A": 5.0, "B": 10.0}
    cash, log = bt.execute_rebalance(units, 0.0, {"B": 0.2}, {"A": 10.0, "B": 2.0},
                                     {"A": 0.001, "B": 0.003}, {"A": 1, "B": 1}, 0.009, "d", names)
    t = pd.DataFrame(log).set_index("coin")
    assert "A" not in units and close(t.loc["A", "qty"], 5.0)
    assert close(t.loc["A", "fee_usd"], 0.009 * 49.95)              # 5 x 9.99 = 49.95 notional
    assert close(units["B"], 7.0) and close(t.loc["B", "fee_usd"], 0.009 * 5.982)  # 3 x 1.994
    assert close(cash, 49.95 * 0.991 + 5.982 * 0.991)               # 55.428612
    print(f"hand sell: cash {cash:.6f} (expected 55.428612), A fully sold")

    # Venue minimum: a $3 buy of a coin whose minimum is $5 is skipped with its own reason
    units = {"D": 97.0}
    cash, log = bt.execute_rebalance(units, 3.0, {"D": 1.0}, {"D": 1.0}, {"D": 0.003}, {"D": 5},
                                     0.009, "d", names)
    assert log[0]["skip_reason"] == "below venue minimum" and close(cash, 3.0)
    print("hand venue minimum: $2.97 buy with $5 minimum skipped")


# ---------------------------------------------------------------- 2. full run on fake tables
def test_full_run():
    folder, out = HERE / "clean", HERE / "results"
    make_data(folder)
    r = run(folder, out)
    tr, hd = r["trades"], r["holdings"]
    pv = pd.read_csv(out / "portfolio_value.csv")
    assert list(pv.columns) == ["date", "portfolio_value_usd", "btc_value_usd", "sp500_value_usd"]
    assert list(pd.read_csv(out / "trades.csv").columns) == bt.TRADE_COLUMNS
    assert list(pd.read_csv(out / "holdings.csv").columns) == bt.HOLDING_COLUMNS

    # First month: all cash -> 10 coins, buys only
    jul = tr[tr["timestamp"] == "2020-07-01"]
    assert set(jul["side"]) == {"buy"} and jul["coin"].nunique() == 10
    # Fees only on filled notional; zero on skipped
    f = tr[tr["status"] == "filled"]
    assert np.allclose(f["fee_usd"], 0.009 * f["qty"] * f["price_usd"])
    assert (tr.loc[tr["status"] == "skipped", "fee_usd"] == 0).all()
    # Slippage: fill vs close is 0.10% for market-cap rank <= 10, 0.30% for A11/A12
    for _, t in f.iterrows():
        base = 10.0 if t["coin"] == "BTC" else 1.0
        s = 0.003 if t["coin"] in ("A11", "A12") else 0.001
        expect = base * (1 + s) if t["side"] == "buy" else base * (1 - s)
        assert close(t["price_usd"], expect), (t["coin"], t["price_usd"])
    # Day-1 value = $100 minus fees minus slippage cost (prices are constant, so nothing else moves)
    slip_cost = (abs(jul["price_usd"] - jul["coin"].map(lambda c: 10.0 if c == "BTC" else 1.0))
                 * jul["qty"])[jul["status"] == "filled"].sum()
    fees = jul.loc[jul["status"] == "filled", "fee_usd"].sum()
    v1 = pv.loc[pv["date"] == "2020-07-01", "portfolio_value_usd"].iloc[0]
    assert close(v1, 100 - fees - slip_cost, 1e-9)
    print(f"month 1: 10 coins, value ${v1:.4f} = 100 - fees {fees:.4f} - slippage {slip_cost:.4f}")

    # Cash bookkeeping on every rebalance: only FILLED trades move cash (skipped money stays in cash)
    cash = config.STARTING_CAPITAL_USD
    for d in ["2020-07-01", "2020-08-01", "2020-09-01"]:
        t = tr[(tr["timestamp"] == d) & (tr["status"] == "filled")]
        n = t["qty"] * t["price_usd"]
        cash += (n - t["fee_usd"])[t["side"] == "sell"].sum() - (n + t["fee_usd"])[t["side"] == "buy"].sum()
        usd = hd[(hd["date"] == d) & (hd["coin"] == "USD")]["units"].iloc[0]
        assert close(usd, cash, 1e-9), (d, usd, cash)
    sk = tr[tr["status"] == "skipped"]
    assert len(sk) > 0 and (sk["skip_reason"] == "under $2").all()
    print(f"skipped trades: {len(sk)} (all 'under $2'), cash ledger matches holdings.csv each month")
    # A skipped buy leaves the coin with 0 units (it stays in cash)
    for _, t in sk[sk["side"] == "buy"].iterrows():
        before = hd[(hd["date"] < t["timestamp"]) & (hd["coin"] == t["coin"])]
        prev_units = before["units"].iloc[-1] if len(before) else 0.0
        now = hd[(hd["date"] == t["timestamp"]) & (hd["coin"] == t["coin"])]["units"].iloc[0]
        assert close(now, prev_units)

    # Month 2: A03 left the universe -> sold in full at the August rebalance
    if "A03" in set(hd[hd["date"] == "2020-07-01"]["coin"]):
        held = hd[(hd["date"] == "2020-07-01") & (hd["coin"] == "A03")]["units"].iloc[0]
        s = tr[(tr["timestamp"] == "2020-08-01") & (tr["coin"] == "A03")]
        if held > 0:
            assert s["side"].iloc[0] == "sell" and s["status"].iloc[0] == "filled"
            assert close(s["qty"].iloc[0], held)
            assert "A03" not in set(hd[(hd["date"] == "2020-08-01") & (hd["units"] > 0)]["coin"])
            print(f"month 2: A03 left the universe, all {held:.4f} units sold")
        else:
            raise AssertionError("A03 target was skipped in month 1; pick another coin for this test")

    # Month 3: only 4 eligible coins -> 4 coins at 20% each, 20% target cash
    sep = hd[hd["date"] == "2020-09-01"]
    tgt = sep[(sep["coin"] != "USD") & (sep["target_weight"] > 0)]
    assert set(tgt["coin"]) == {"BTC", "A02", "A04", "A05"} and np.allclose(tgt["target_weight"], 0.2)
    assert close(sep[sep["coin"] == "USD"]["target_weight"].iloc[0], 0.2)
    print(f"month 3: 4 eligible coins at 20% each, cash weight {sep[sep['coin']=='USD']['weight'].iloc[0]:.4f}")

    # BTC buy-and-hold by hand: 100 / 1.009 spent at fill 10.01, valued at 10
    # The first row is the "before trading" row dated the day before the start: all lines at $100
    assert pv["date"].iloc[0] == "2020-06-30"
    assert np.allclose(pv.iloc[0, 1:].astype(float), 100.0)
    assert close(pv["btc_value_usd"].iloc[1], 100 / 1.009 * 10 / 10.01)
    assert close(pv["btc_value_usd"].iloc[-1], pv["btc_value_usd"].iloc[1])  # constant price
    print(f"BTC buy-and-hold: ${pv['btc_value_usd'].iloc[1]:.6f} (hand: {100/1.009*10/10.01:.6f})")

    # S&P 500: $100 on the base day; Fri 2020-07-03 gap and the weekend carry Thursday's level
    sp = pv.set_index("date")["sp500_value_usd"]
    assert close(sp["2020-06-30"], 100.0) and sp["2020-07-01"] > 100.0  # fake level rises daily
    assert close(sp["2020-07-02"], sp["2020-07-03"]) and close(sp["2020-07-03"], sp["2020-07-05"])
    assert sp["2020-07-06"] > sp["2020-07-05"]
    print("S&P 500: rebased to 100, holiday and weekend forward-filled")

    # Equal-weight: September holds the 4 eligible coins at about 25% each (costs aside)
    eqw = pd.read_csv(out / "equal_weight_value.csv")
    assert list(eqw.columns) == ["date", "eqw_top10_value_usd"] and eqw["eqw_top10_value_usd"].iloc[-1] < 100
    panels, _names, _vm, eligible, _cb = bt.read_inputs(folder, folder / "universe_monthly.csv",
                                                   folder / "coinbase_listings.csv")
    sel = bt.equal_weight_targets(panels, eligible, pd.Timestamp("2020-07-01"), set(), [])
    assert set(sel) == set(COINS[:10]) and np.allclose(list(sel.values()), 0.1)
    sel = bt.equal_weight_targets(panels, eligible, pd.Timestamp("2020-09-01"), set(), [])
    assert set(sel) == {"A01", "A02", "A04", "A05"} and np.allclose(list(sel.values()), 0.25)
    print("equal-weight: July = 10 largest of 12 at 10% each; September = 4 coins at 25%")
    return tr


# ---------------------------------------------------------------- 3. no lookahead
def test_lookahead(base_trades):
    # A spike dated ON the rebalance day (2020-08-01) must not change anything
    folder, out = HERE / "clean_spike_d", HERE / "results_spike_d"
    make_data(folder, spike_day="2020-08-01")
    t = run(folder, out)["trades"]
    pd.testing.assert_frame_equal(t.reset_index(drop=True), base_trades.reset_index(drop=True))
    # The same spike one day earlier (2020-07-31, the prior-day close) MUST change the decision
    folder, out = HERE / "clean_spike_prev", HERE / "results_spike_prev"
    make_data(folder, spike_day="2020-07-31")
    t2 = run(folder, out)["trades"]
    aug_a = t2[t2["timestamp"] == "2020-08-01"].reset_index(drop=True)
    aug_b = base_trades[base_trades["timestamp"] == "2020-08-01"].reset_index(drop=True)
    assert not aug_a.equals(aug_b)
    print("lookahead: a spike on the 1st changes nothing; the same spike on the 31st does")


# ---------------------------------------------------------------- 4. holdout guard
def test_holdout_guard():
    try:
        bt.main(["--end", "2025-11-01"])
    except SystemExit as e:
        assert "holdout" in str(e)
        print("holdout guard: --end 2025-11-01 refused without --holdout")
        return
    raise AssertionError("holdout guard did not stop the run")


if __name__ == "__main__":
    test_execute_by_hand()
    base = test_full_run()
    test_lookahead(base)
    test_holdout_guard()
    print("ALL BACKTEST TESTS PASSED")
