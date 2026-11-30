"""Offline test for universe/build_universe.py on made-up clean tables.

Writes fake tables to <system temp>/crypto_trader_tests/universe/fake_clean, runs the script twice
into out_* folders there (volume screen off, then on at 1,000,000 USD) and checks planted cases.
It never reads or writes the real data/ or results/ folders. No API calls.

Run:
    .\\.venv\\Scripts\\python.exe tests\\test_build_universe.py
"""

import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd

# Fake data lives in the system temp folder, outside the project
HERE = Path(tempfile.gettempdir()) / "crypto_trader_tests" / "universe"
HERE.mkdir(parents=True, exist_ok=True)
PROJECT = Path(r"C:\Crypto_Trader")
PY = PROJECT / ".venv" / "Scripts" / "python.exe"
SCRIPT = PROJECT / "universe" / "build_universe.py"
FAKE = HERE / "fake_clean"
OUT_OFF, OUT_ON = HERE / "out_volume_off", HERE / "out_volume_on"

DAYS = pd.date_range("2019-07-01", "2021-08-31", freq="D")
rng = np.random.default_rng(0)

# ---- Planted assets: (asset_id, symbol, mcap, stable, wrapped, coinbase_usd, first_candle, data_start, volume) ----
A = []
A.append(("id-btc", "BTC", 1e12, False, False, True, "2015-01-01", "2019-07-01", 1e9))
A.append(("id-eth", "ETH", 5e11, False, False, True, "2016-05-18", "2019-07-01", 5e8))
A.append(("id-btcfake", "BTC", 2e10, False, True, False, None, "2019-07-01", None))  # wrapped look-alike, lost ticker match
A.append(("id-usdx", "USDX", 6e10, True, False, True, "2018-01-01", "2019-07-01", None))   # stablecoin
A.append(("id-wbtcx", "WBTCX", 5e10, False, True, True, "2018-01-01", "2019-07-01", None))  # wrapped
A.append(("id-newcb", "NEWCB", 9e10, False, False, True, "2021-03-15", "2019-07-01", 1e8))  # Coinbase from 2021-03-15
A.append(("id-young", "YOUNG", 8e10, False, False, True, "2018-01-01", "2020-03-10", 1e8))  # data from 2020-03-10
A.append(("id-lowvol", "LOWVOL", 7e10, False, False, True, "2018-01-01", "2019-07-01", 1e4))  # tiny volume
A.append(("id-dup-b", "DUP", 6.5e10, False, False, False, None, "2019-07-01", None))      # same ticker, no pair
A.append(("id-dup-a", "DUP", 3e9, False, False, True, "2018-01-01", "2019-07-01", 1e8))   # same ticker, has pair
A.append(("id-spike", "SPIKE", 1e3, False, False, True, "2018-01-01", "2019-07-01", 1e8))  # huge only from 2021-07-01
for i in range(1, 36):  # 35 ordinary coins, more than 30 survivors
    A.append((f"id-c{i:02d}", f"C{i:02d}", 1e10 - i * 1e8, False, False, True, "2018-01-01", "2019-07-01", "random"))
for i in range(1, 71):  # 70 tiny fillers so more than 100 coins exist
    A.append((f"id-f{i:03d}", f"F{i:03d}", 1e6 + i, False, False, True, "2018-01-01", "2019-07-01", 1e5))

assets_rows, mc_rows, px_rows, sup_rows = [], [], [], []
for rank, (aid, sym, cap, st, wr, cb, fcd, start, vol) in enumerate(A, 1):
    in_px = cb and not st and not wr
    assets_rows.append({"asset_id": aid, "mcap_today": cap, "rank_today": rank, "is_stablecoin": st,
                        "is_wrapped": wr, "name": sym.title(), "slug": sym.lower(), "symbol": sym,
                        "source": "top_list", "coinbase_usd": cb, "in_price_pull": in_px,
                        "coinbase_product": f"{sym}-USD" if cb else None, "first_candle_date": fcd,
                        "quote_min_size": 1 if cb else None, "coinbase_status": "online" if cb else None})
    d = DAYS[DAYS >= start]
    caps = np.full(len(d), cap)
    if aid == "id-spike":
        caps = np.where(d >= "2021-07-01", 2e12, cap)  # jumps ON a rebalance day: must not count that day
    mc_rows.append(pd.DataFrame({"date": d.strftime("%Y-%m-%d"), "asset_id": aid, "symbol": sym,
                                 "circulating_marketcap": caps, "circulating_marketcap_dominance": 0.01,
                                 "fully_diluted_marketcap": caps * 1.2}))
    if in_px:
        v = rng.uniform(5e7, 2e8, len(d)) if vol == "random" else np.full(len(d), vol)
        if aid == "id-lowvol":
            v = np.where(d == "2021-04-01", 1e12, v)  # spike on the rebalance day itself: must be ignored
        px_rows.append(pd.DataFrame({"date": d.strftime("%Y-%m-%d"), "asset_id": aid, "symbol": sym,
                                     "open": 1.0, "high": 1.1, "low": 0.9, "close": 1.0, "volume": v}))
        sup_rows.append(pd.DataFrame({"date": d.strftime("%Y-%m-%d"), "asset_id": aid, "symbol": sym,
                                      "circulating_supply": caps, "total_supply": caps * 1.2}))

FAKE.mkdir(parents=True, exist_ok=True)
pd.DataFrame(assets_rows).to_csv(FAKE / "assets.csv", index=False)
pd.concat(mc_rows).to_csv(FAKE / "marketcap_daily.csv", index=False)
px = pd.concat(px_rows)
px.to_csv(FAKE / "prices_daily.csv", index=False)
pd.concat(sup_rows).to_csv(FAKE / "supply_daily.csv", index=False)


def run(out, extra, volume_off=False):
    args = ["--clean-dir", str(FAKE), "--out-dir", str(out),
            "--start", "2020-07-01", "--end", "2021-08-01"] + extra
    if volume_off:
        # config.py now sets a real threshold ($10M), and the script has no "off" switch. To test the
        # screen-off path we start Python, set the config value to None in memory (the file is not
        # changed), then run the script exactly as from the command line.
        code = ("import sys, runpy; sys.path.insert(0, sys.argv[1]); import config; "
                "config.MIN_AVG_DAILY_VOLUME_USD = None; script = sys.argv[2]; "
                "sys.argv = [script] + sys.argv[3:]; runpy.run_path(script, run_name='__main__')")
        cmd = [str(PY), "-c", code, str(SCRIPT.parent.parent), str(SCRIPT)] + args
    else:
        cmd = [str(PY), str(SCRIPT)] + args
    r = subprocess.run(cmd, capture_output=True, text=True)
    print(r.stdout, r.stderr)
    assert r.returncode == 0
    return (pd.read_csv(out / "universe_monthly.csv", keep_default_na=False, na_values=[""]),
            pd.read_csv(out / "universe_volume_distribution.csv"))


def row(u, date, aid):
    r = u[(u["rebalance_date"] == date) & (u["asset_id"] == aid)]
    assert len(r) == 1, (date, aid, len(r))
    return r.iloc[0]


# ================= Run 1: volume screen OFF =================
u, dist = run(OUT_OFF, [], volume_off=True)
assert u["rebalance_date"].nunique() == 14                                    # 2020-07 .. 2021-08
assert (u["data_date"] == (pd.to_datetime(u["rebalance_date"]) - pd.Timedelta(days=1))
        .dt.strftime("%Y-%m-%d")).all()                                       # always the prior day
assert (u.groupby("rebalance_date")["in_universe"].sum() == 30).all()         # top-30 cut every month
assert u.duplicated(["rebalance_date", "asset_id"]).sum() == 0                # asset ID is the key

D = "2021-03-01"
assert row(u, D, "id-usdx")["first_failed_screen"] == "2_stable_or_wrapped"
assert row(u, D, "id-wbtcx")["first_failed_screen"] == "2_stable_or_wrapped"
assert row(u, D, "id-btcfake")["first_failed_screen"] == "2_stable_or_wrapped"  # look-alike BTC not protected
assert row(u, D, "id-newcb")["first_failed_screen"] == "3_no_coinbase_pair_yet"
assert row(u, D, "id-dup-b")["first_failed_screen"] == "3_no_coinbase_pair_yet"  # same ticker, other asset
assert row(u, D, "id-young")["first_failed_screen"] == "4_under_12_months"     # seasoned from 2021-03-10
assert row(u, D, "id-young")["seasoned_from"] == "2021-03-10"
assert row(u, D, "id-lowvol")["in_universe"]                                   # screen 5 off
assert row(u, D, "id-btc")["in_universe"] and row(u, D, "id-eth")["in_universe"]
assert row(u, D, "id-f001")["first_failed_screen"] == "1_top100"   # smallest filler, rank > 100
assert row(u, D, "id-f070")["first_failed_screen"] == "6_outside_top30"  # largest filler is inside the top 100
assert row(u, D, "id-c35")["first_failed_screen"] == "6_outside_top30"
assert (u["s5_volume"]).all()

# Listing / seasoning flip the next month
D2 = "2021-04-01"
assert row(u, D2, "id-newcb")["in_universe"] and row(u, D2, "id-young")["in_universe"]
# First seasoned date: a coin from 2019-07-01 is seasoned on 2020-07-01
assert row(u, "2020-07-01", "id-c01")["s4_seasoned"]
assert row(u, "2020-07-01", "id-c01")["seasoned_from"] == "2020-07-01"
assert not row(u, "2020-07-01", "id-young")["s4_seasoned"]
# Prior-day close: SPIKE jumps on 2021-07-01, so it is still tiny for the 2021-07-01 rebalance
assert row(u, "2021-07-01", "id-spike")["first_failed_screen"] == "1_top100"
assert row(u, "2021-08-01", "id-spike")["universe_rank"] == 1

# 30-day average volume = the 30 days ending on the prior day, computed by hand
pxd = px.assign(date=pd.to_datetime(px["date"]))
# Window for the 2021-03-01 rebalance: 2021-01-30 to 2021-02-28 (30 days)
win = pxd[(pxd["asset_id"] == "id-c01") & (pxd["date"] >= "2021-01-30") & (pxd["date"] <= "2021-02-28")]
assert len(win) == 30
assert np.isclose(row(u, D, "id-c01")["avg_volume_30d"], win["volume"].mean())
assert row(u, D, "id-c01")["volume_days"] == 30
# Universe rank follows market cap among survivors
g = u[(u["rebalance_date"] == D) & u["in_universe"]].sort_values("universe_rank")
assert g["market_cap"].is_monotonic_decreasing

# Volume distribution table: one row per date plus ALL; counts match screens 1-4
assert len(dist) == 15 and dist.iloc[-1]["rebalance_date"] == "ALL"
p14 = u[u[["s1_top100", "s2_not_stable_wrapped", "s3_coinbase_listed", "s4_seasoned"]].all(axis=1)]
assert dist.iloc[-1]["n_coins"] == len(p14)
assert dist.set_index("rebalance_date").loc[D, "n_coins"] == len(p14[p14["rebalance_date"] == D])

# ================= Run 2: volume screen ON at 1,000,000 USD =================
u2, _ = run(OUT_ON, ["--min-volume", "1000000"])
assert row(u2, D, "id-lowvol")["first_failed_screen"] == "5_low_volume"
# Its 1e12 volume on 2021-04-01 is same-day data and must not rescue it on that rebalance
assert row(u2, D2, "id-lowvol")["first_failed_screen"] == "5_low_volume"
assert row(u2, "2021-05-01", "id-lowvol")["s5_volume"]   # the spike is inside the May window
assert (u2.groupby("rebalance_date")["in_universe"].sum() == 30).all()
print("ALL UNIVERSE TESTS PASSED")
