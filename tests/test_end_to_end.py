"""End-to-end test on made-up data: fake clean tables (exact build_clean_tables.py format)
-> universe/build_universe.py -> backtest/run_backtest.py -> backtest/metrics.py.
No manual edits between steps.
Writes only inside <system temp>/crypto_trader_tests/e2e, never to the real data/ or results/.

Run:
    .\\.venv\\Scripts\\python.exe tests\\test_end_to_end.py
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(r"C:\Crypto_Trader")
PY = ROOT / ".venv" / "Scripts" / "python.exe"
sys.path.insert(0, str(ROOT))
from backtest import metrics  # noqa: E402

HERE = Path(tempfile.gettempdir()) / "crypto_trader_tests" / "e2e"  # outside the project
CLEAN, UNI_OUT, RES = HERE / "clean", HERE / "universe_out", HERE / "results"

# (asset_id, symbol, stable, wrapped, coinbase product or None, first candle, first data day)
COINS = [("bitcoin", "BTC", False, False, "BTC-USD", "2015-01-01", "2019-07-01"),
         ("ethereum", "ETH", False, False, "ETH-USD", "2016-05-18", "2019-07-01"),
         ("tether", "USDT", True, False, "USDT-USD", "2021-05-04", "2019-07-01"),    # stablecoin
         ("wrapped-btc", "WBTC", False, True, "WBTC-USD", "2019-07-01", "2019-07-01"),  # wrapped
         ("fake-btc", "BTC", False, False, None, None, "2019-07-01"),               # look-alike ticker
         ("late-listed", "LATE", False, False, "LATE-USD", "2020-09-15", "2019-07-01"),  # Coinbase from Sep 15
         ("young", "YNG", False, False, "YNG-USD", "2019-01-01", "2019-10-01")]      # seasoned from 2020-10-01
COINS += [(f"coin{i:02d}", f"C{i:02d}", False, False, f"C{i:02d}-USD", "2019-01-01", "2019-07-01")
          for i in range(1, 11)]


def make_clean():
    if HERE.exists():
        shutil.rmtree(HERE)
    CLEAN.mkdir(parents=True)
    rng = np.random.default_rng(7)
    days = pd.date_range("2019-07-01", "2020-12-31", freq="D")
    mc, px, assets, listings = [], [], [], []
    for k, (aid, sym, stable, wrapped, prod, first_candle, first_day) in enumerate(COINS):
        supply = 1e6 * (len(COINS) - k)                    # bigger supply for earlier rows
        price = 1.0 if stable else 10.0 + k
        for d in days:
            if d < pd.Timestamp(first_day):
                continue
            if not stable:
                price *= float(np.exp(rng.normal(0, 0.03)))  # random walk, 3% daily moves
            m = price * supply
            vol = m * float(rng.uniform(0.01, 0.2))         # turnover 1% to 20% a day
            mc.append({"date": d.date().isoformat(), "asset_id": aid, "symbol": sym,
                       "circulating_marketcap": m, "circulating_marketcap_dominance": 0.1,
                       "fully_diluted_marketcap": m * 1.2})
            if prod is not None and not stable and not wrapped:   # price pull = in_price_pull coins
                px.append({"date": d.date().isoformat(), "asset_id": aid, "symbol": sym,
                           "open": price, "high": price * 1.01, "low": price * 0.99,
                           "close": price, "volume": vol})
        cb = prod is not None
        assets.append({"asset_id": aid, "name": sym.title(), "slug": aid, "symbol": sym,
                       "is_stablecoin": stable, "is_wrapped": wrapped, "mcap_today": supply,
                       "rank_today": k + 1, "source": "top_list", "coinbase_usd": cb,
                       "in_price_pull": cb and not stable and not wrapped,
                       "coinbase_product": prod, "first_candle_date": first_candle,
                       "quote_min_size": (5 if sym == "C10" else 1) if cb else None,
                       "coinbase_status": "online" if cb else None})
        if cb:
            listings.append({"product_id": prod, "base_currency_id": sym, "status": "online",
                             "trading_disabled": False, "quote_min_size": 5 if sym == "C10" else 1,
                             "base_min_size": 0.01, "first_candle_date": first_candle,
                             "windows_checked": 9, "new_at": "2023-01-01T00:00:00Z"})
    pd.DataFrame(assets).to_csv(CLEAN / "assets.csv", index=False)
    pd.DataFrame(mc).to_csv(CLEAN / "marketcap_daily.csv", index=False)
    pd.DataFrame(px).to_csv(CLEAN / "prices_daily.csv", index=False)
    pd.DataFrame(listings).to_csv(CLEAN / "coinbase_listings.csv", index=False)
    bd = pd.bdate_range("2020-06-01", "2020-12-31")
    pd.DataFrame({"observation_date": bd.date,
                  "SP500": 3000 * np.exp(np.cumsum(rng.normal(0, 0.01, len(bd))))}).to_csv(
        CLEAN / "sp500.csv", index=False)


def run(args):
    r = subprocess.run([str(PY), *args], capture_output=True, text=True, cwd=ROOT)
    print(r.stdout.strip())
    if r.returncode != 0:
        print(r.stderr)
        raise SystemExit(f"step failed: {args[0]}")


if __name__ == "__main__":
    make_clean()
    print("== 1. universe/build_universe.py ==")
    run(["universe/build_universe.py", "--clean-dir", str(CLEAN), "--out-dir", str(UNI_OUT),
         "--start", "2020-07-01", "--end", "2020-12-01"])
    uni = pd.read_csv(UNI_OUT / "universe_monthly.csv")
    kept = uni[uni["in_universe"]]
    by_date = kept.groupby("rebalance_date")["asset_id"].apply(set)
    assert not ({"tether", "wrapped-btc", "fake-btc"} & set(kept["asset_id"]))
    assert "late-listed" not in by_date["2020-09-01"] and "late-listed" in by_date["2020-10-01"]
    assert "young" not in by_date["2020-09-01"] and "young" in by_date["2020-10-01"]
    print("universe checks: stable/wrapped/look-alike out; LATE joins Oct; YNG seasoned Oct")

    print("== 2. backtest/run_backtest.py ==")
    run(["backtest/run_backtest.py", "--start", "2020-07-01", "--end", "2020-12-31",
         "--clean-dir", str(CLEAN), "--universe-file", str(UNI_OUT / "universe_monthly.csv"),
         "--results-dir", str(RES), "--sp500-file", str(CLEAN / "sp500.csv"), "--no-download"])
    trades = metrics.load_trades(RES / "trades.csv")
    done = metrics.executed_trades(trades)
    assert len(done) == (trades["status"] == "filled").sum()  # metrics sees exactly the filled rows
    assert set(trades.loc[~trades.index.isin(done.index), "status"]) <= {"skipped"}
    bought = set(trades["coin"])
    assert not ({"USDT", "WBTC"} & bought)
    print(f"trades: {len(trades)} rows, {len(done)} executed per metrics.executed_trades")

    print("== 3. backtest/metrics.py compute_all_metrics ==")
    values = metrics.load_portfolio_values(RES / "portfolio_value.csv")
    # The engine's first row is a $100 "before trading" row dated 2020-06-30. Passing the real start
    # keeps that row as the base value but stops June counting as a zero-turnover month.
    assert values.index[0] == pd.Timestamp("2020-06-30") and (values.iloc[0] == 100).all()
    for col in ["portfolio_value_usd", "btc_value_usd", "sp500_value_usd"]:
        m = metrics.compute_all_metrics(values, trades if col == "portfolio_value_usd" else None,
                                        start="2020-07-01", col=col)
        assert str(m["start"]) == "2020-06-30"   # base row used as the starting value
        if col == "portfolio_value_usd":
            final = values[col].iloc[-1]
            assert abs(m["total_return"] - (final / 100 - 1)) < 1e-12  # day-1 costs are counted
        assert np.isfinite(m["cagr"]) and np.isfinite(m["sharpe"])
        extra = (f" | avg monthly turnover {m['avg_monthly_turnover']:.3f}"
                 if "avg_monthly_turnover" in m else "")
        print(f"{col}: total return {m['total_return']:+.2%} | CAGR {m['cagr']:+.2%} | "
              f"vol {m['ann_volatility']:.2%} | Sharpe {m['sharpe']:.2f} | "
              f"max DD {m['max_drawdown']:.2%} | beta BTC {m['beta_btc']:.2f}{extra}")
    print("END-TO-END TEST PASSED")
