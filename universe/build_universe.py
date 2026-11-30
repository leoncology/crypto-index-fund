"""Task 3: build the monthly universe (which coins are eligible on each rebalance date).

For the 1st of each month from config.BACKTEST_START to config.BACKTEST_END, using only data
dated the PRIOR day (the last day of the month before), the screens from
.md/01_strategy_fund_spec.md are applied in this order:
    1. top 100 by circulating market cap                  (config.UNIVERSE_POOL_SIZE)
    2. drop stablecoins and wrapped/staked tokens; BTC and ETH always stay
    3. keep coins whose Coinbase USD first candle date is on or before the rebalance date
    4. keep coins with 12+ months since their first day in the Blockworks data (config.SEASONING_MONTHS)
    5. keep coins whose 30-day average daily USD volume is at least config.MIN_AVG_DAILY_VOLUME_USD
       (screen is OFF, everyone passes, while that setting is None)
    6. keep the top 30 survivors by market cap             (config.SCORING_POOL_SIZE, Decision B)

INPUTS (in the clean folder; written by data/build_clean_tables.py; asset_id is the key,
because several assets can share a ticker):
    assets.csv           asset_id, symbol, name, is_stablecoin, is_wrapped, coinbase_usd,
                         first_candle_date (Coinbase, filled only for the asset that won the ticker match)
    marketcap_daily.csv  date, asset_id, symbol, circulating_marketcap, ...
    prices_daily.csv     date, asset_id, symbol, open, high, low, close, volume (USD)

OUTPUTS (in the output folder):
    universe_monthly.csv             one row per rebalance date and coin that had a market cap
                                     on the prior day; one True/False column per screen
    universe_volume_distribution.csv how 30-day average volume is spread across coins passing
                                     screens 1-4, per date plus one pooled "ALL" row

ASSUMPTIONS (also listed in the Task 3 report):
    - "Prior day" = rebalance date minus 1 calendar day (UTC). A coin with no market-cap row on
      exactly that day is treated as having no market cap that month (not in the top 100).
    - Market cap <= 0 is treated as missing.
    - Screen 1 ranks ALL assets in marketcap_daily.csv, stablecoins included (screen 2 comes after).
    - Screen 2 uses TODAY's Blockworks flags (isStablecoin, isWrappedAsset). Blockworks has no
      separate "staked" flag, so staked tokens are caught only if flagged as wrapped, or if their
      symbol is listed in config.UNIVERSE_EXCLUDE_SYMBOLS (optional, default empty).
    - Screen 3 trusts the ticker match already made in assets.csv (coinbase_usd and
      first_candle_date). A first candle ON the rebalance date passes.
    - Screen 4: first day = first date with a positive market cap in marketcap_daily.csv.
      Seasoned when first day + 12 months <= rebalance date. Data starts 2019-07-01, so a coin
      present from the start is seasoned from 2020-07-01.
    - Screen 5: average of the USD volume rows that exist in the 30 calendar days ending on the
      prior day (missing days are skipped, not counted as zero); volume_days says how many existed.
      A coin with no volume data fails screen 5 when the threshold is set.
    - Ties in market cap are broken by asset_id so results are repeatable.

BIAS FLAGS:
    - Survivorship: the candidate list is today's top 400 (+ LUNC, FTT), and Coinbase pairs are
      today's pairs only. Coins that died and were delisted are missing from every month.
    - Lookahead: the stablecoin/wrapped flags are today's values applied to the past. All prices,
      market caps and volumes are prior-day only. Coinbase first candle dates are historical facts.
    - Fees: not relevant here (no trading in this step).

Run (real data, after data/build_clean_tables.py has written the clean tables):
    .\\.venv\\Scripts\\python.exe universe\\build_universe.py
Optional arguments (used by the offline test so it never touches the real folders):
    --clean-dir DIR   folder holding the input tables (default: config.CLEAN_DATA_DIR)
    --out-dir DIR     folder for the two output files (default: same as config.CLEAN_DATA_DIR)
    --start / --end   first and last rebalance month (default: BACKTEST_START, BACKTEST_END)
    --min-volume X    override config.MIN_AVG_DAILY_VOLUME_USD for this run (testing only)
"""

import argparse
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # so config.py can be imported
import config  # noqa: E402

# Optional settings, read with safe defaults so this script works before they are added to config.py
ALWAYS_KEEP_SYMBOLS = getattr(config, "UNIVERSE_ALWAYS_KEEP_SYMBOLS", ["BTC", "ETH"])  # never dropped by screen 2
EXCLUDE_SYMBOLS = getattr(config, "UNIVERSE_EXCLUDE_SYMBOLS", [])  # extra staked/wrapped tickers to drop in screen 2
VOLUME_THRESHOLDS = getattr(config, "VOLUME_DIST_THRESHOLDS",       # sample thresholds for the distribution table
                            [1e6, 5e6, 1e7, 2.5e7, 5e7, 1e8])

# Names of the screen columns, in order; the text is what "first_failed_screen" reports
SCREENS = [("s1_top100", "1_top100"),
           ("s2_not_stable_wrapped", "2_stable_or_wrapped"),
           ("s3_coinbase_listed", "3_no_coinbase_pair_yet"),
           ("s4_seasoned", "4_under_12_months"),
           ("s5_volume", "5_low_volume"),
           ("s6_top30", "6_outside_top30")]


def to_bool(series):
    """CSV booleans can come back as True/False, 'True'/'False' or blank. Blank counts as False."""
    return series.astype(str).str.strip().str.lower().isin(["true", "1", "1.0"])


def load_inputs(clean_dir):
    """Read the three clean tables and return them ready to use."""
    assets = pd.read_csv(clean_dir / "assets.csv")
    mcap = pd.read_csv(clean_dir / "marketcap_daily.csv",
                       usecols=["date", "asset_id", "circulating_marketcap"])
    prices = pd.read_csv(clean_dir / "prices_daily.csv", usecols=["date", "asset_id", "volume"])

    assets = assets.drop_duplicates("asset_id").set_index("asset_id")
    for col in ["is_stablecoin", "is_wrapped", "coinbase_usd"]:
        assets[col] = to_bool(assets[col])
    # Coinbase listing date as a real date; blank (no pair, or lost the ticker match) becomes NaT
    assets["first_candle_date"] = pd.to_datetime(assets["first_candle_date"], errors="coerce")

    mcap["date"] = pd.to_datetime(mcap["date"])
    prices["date"] = pd.to_datetime(prices["date"])
    # Zero or negative market caps are bad data: treat them as missing
    mcap.loc[mcap["circulating_marketcap"] <= 0, "circulating_marketcap"] = None
    return assets, mcap, prices


def wide_daily(df, value_col, days):
    """Long table -> one row per calendar day, one column per asset. Missing days become NaN."""
    wide = df.pivot_table(index="date", columns="asset_id", values=value_col, aggfunc="last")
    return wide.reindex(days)  # every calendar day present, so a 30-row window = 30 days


def screen_one_date(rebal, mcap_w, vol_avg, vol_n, first_day, assets, min_volume):
    """Apply screens 1-6 for one rebalance date. Returns one row per coin with a prior-day market cap."""
    prior = rebal - pd.Timedelta(days=1)  # the prior-day close: last day of the month before
    caps = mcap_w.loc[prior].dropna()     # coins that have a market cap on that day
    df = pd.DataFrame({"asset_id": caps.index, "market_cap": caps.values})
    # Rank 1 = largest market cap; asset_id breaks exact ties so the order is repeatable
    df = df.sort_values(["market_cap", "asset_id"], ascending=[False, True]).reset_index(drop=True)
    df["mcap_rank_all"] = df.index + 1

    a = assets.reindex(df["asset_id"])  # asset info lined up with the rows (missing asset -> NaN)
    df["symbol"] = a["symbol"].values
    df["name"] = a["name"].values if "name" in a else None
    df["is_stablecoin"] = a["is_stablecoin"].fillna(False).astype(bool).values
    df["is_wrapped"] = a["is_wrapped"].fillna(False).astype(bool).values
    df["coinbase_first_candle_date"] = a["first_candle_date"].values
    df["first_data_date"] = first_day.reindex(df["asset_id"]).values
    # Seasoned from = first day + 12 months (2019-07-01 -> 2020-07-01)
    df["seasoned_from"] = df["first_data_date"] + pd.DateOffset(months=config.SEASONING_MONTHS)
    df["avg_volume_30d"] = vol_avg.loc[prior].reindex(df["asset_id"]).values
    df["volume_days"] = vol_n.loc[prior].reindex(df["asset_id"]).fillna(0).astype(int).values

    # ---- Each screen as its own True/False test ----
    df["s1_top100"] = df["mcap_rank_all"] <= config.UNIVERSE_POOL_SIZE
    sym = df["symbol"].astype(str).str.upper()
    flagged = df["is_stablecoin"] | df["is_wrapped"] | sym.isin([s.upper() for s in EXCLUDE_SYMBOLS])
    # BTC and ETH stay, but only the asset that won the Coinbase ticker match (not a look-alike)
    keep = sym.isin(ALWAYS_KEEP_SYMBOLS) & a["coinbase_usd"].fillna(False).astype(bool).values
    df["s2_not_stable_wrapped"] = ~flagged | keep
    # NaT (no Coinbase pair) compares as False, so those coins fail
    df["s3_coinbase_listed"] = df["coinbase_first_candle_date"] <= rebal
    df["s4_seasoned"] = df["seasoned_from"] <= rebal
    if min_volume is None:
        df["s5_volume"] = True  # screen off until Leon picks a threshold
    else:
        df["s5_volume"] = df["avg_volume_30d"] >= min_volume  # NaN volume -> False

    # ---- Screen 6: top 30 by market cap among coins that passed 1-5 ----
    passed_1_5 = df[[c for c, _ in SCREENS[:5]]].all(axis=1)
    df["universe_rank"] = pd.NA
    # Rows are already sorted by market cap, so a running count gives the rank among survivors
    df.loc[passed_1_5, "universe_rank"] = range(1, int(passed_1_5.sum()) + 1)
    df["s6_top30"] = passed_1_5 & (df["universe_rank"].fillna(10**9) <= config.SCORING_POOL_SIZE)
    df["in_universe"] = df["s6_top30"]

    # First screen (in spec order) that the coin failed; blank if it is in the universe
    df["first_failed_screen"] = ""
    for col, label in reversed(SCREENS):  # reversed so the earliest failure is written last and wins
        df.loc[~df[col], "first_failed_screen"] = label

    df.insert(0, "rebalance_date", rebal.date().isoformat())
    df.insert(1, "data_date", prior.date().isoformat())
    return df


def volume_distribution(univ):
    """Spread of 30-day average volume across coins passing screens 1-4, per date and pooled."""
    pool = univ[univ[[c for c, _ in SCREENS[:4]]].all(axis=1)]
    rows = []
    for date, g in list(pool.groupby("rebalance_date")) + [("ALL", pool)]:
        v = g["avg_volume_30d"]
        row = {"rebalance_date": date, "n_coins": len(g), "n_missing_volume": int(v.isna().sum())}
        q = v.quantile([0, 0.10, 0.25, 0.50, 0.75, 0.90, 1.0])  # NaN volumes are ignored here
        for name, p in zip(["min", "p10", "p25", "median", "p75", "p90", "max"], q.index):
            row[name] = q[p]
        # How many coins would survive screen 5 at each sample threshold (NaN counts as failing)
        for t in VOLUME_THRESHOLDS:
            row[f"n_at_least_{int(t):d}"] = int((v >= t).sum())
        rows.append(row)
    return pd.DataFrame(rows)


def main():
    ap = argparse.ArgumentParser(description="Build the monthly universe (Task 3).")
    ap.add_argument("--clean-dir", type=Path, default=config.CLEAN_DATA_DIR)
    ap.add_argument("--out-dir", type=Path, default=config.CLEAN_DATA_DIR)
    ap.add_argument("--start", default=config.BACKTEST_START)
    ap.add_argument("--end", default=config.BACKTEST_END)
    ap.add_argument("--min-volume", type=float, default=None,
                    help="testing only: override config.MIN_AVG_DAILY_VOLUME_USD")
    args = ap.parse_args()
    min_volume = args.min_volume if args.min_volume is not None else config.MIN_AVG_DAILY_VOLUME_USD

    assets, mcap, prices = load_inputs(args.clean_dir)
    # Rebalance dates: the 1st of every month from start to end ("MS" = month start)
    rebal_dates = pd.date_range(args.start, args.end, freq="MS")
    # Calendar of every day in the data, so rolling windows count real days
    days = pd.date_range(min(mcap["date"].min(), prices["date"].min()),
                         max(mcap["date"].max(), prices["date"].max()), freq="D")

    mcap_w = wide_daily(mcap, "circulating_marketcap", days)
    vol_w = wide_daily(prices, "volume", days)
    # 30-day window ending on (and including) each day; min_periods=1 averages the days that exist
    vol_avg = vol_w.rolling(config.VOLUME_WINDOW_DAYS, min_periods=1).mean()
    vol_n = vol_w.rolling(config.VOLUME_WINDOW_DAYS, min_periods=1).count()  # days with data
    # First day each coin has a positive market cap in the Blockworks data
    first_day = mcap.dropna(subset=["circulating_marketcap"]).groupby("asset_id")["date"].min()

    # Stop if any rebalance date has no market caps at all on its prior day (data does not reach it)
    missing = [d for d in rebal_dates if d - pd.Timedelta(days=1) not in mcap_w.index
               or mcap_w.loc[d - pd.Timedelta(days=1)].isna().all()]
    if missing:
        raise SystemExit(f"No market-cap data for the prior day of {len(missing)} rebalance dates, "
                         f"first: {missing[0].date()}")

    parts = [screen_one_date(d, mcap_w, vol_avg, vol_n, first_day, assets, min_volume)
             for d in rebal_dates]
    univ = pd.concat(parts, ignore_index=True)
    for col in ["coinbase_first_candle_date", "first_data_date", "seasoned_from"]:
        univ[col] = pd.to_datetime(univ[col]).dt.strftime("%Y-%m-%d")  # plain dates in the CSV

    args.out_dir.mkdir(parents=True, exist_ok=True)
    univ.to_csv(args.out_dir / "universe_monthly.csv", index=False)
    dist = volume_distribution(univ)
    dist.to_csv(args.out_dir / "universe_volume_distribution.csv", index=False)

    # ---- Short summary ----
    sizes = univ[univ["in_universe"]].groupby("rebalance_date").size().reindex(
        [d.date().isoformat() for d in rebal_dates], fill_value=0)
    print(f"Rebalance dates: {len(rebal_dates)} ({rebal_dates[0].date()} to {rebal_dates[-1].date()})")
    print(f"Volume screen: {'OFF (MIN_AVG_DAILY_VOLUME_USD is None)' if min_volume is None else f'>= {min_volume:,.0f} USD'}")
    print(f"Universe size per date: min {sizes.min()}, max {sizes.max()}, "
          f"dates under {config.SCORING_POOL_SIZE}: {int((sizes < config.SCORING_POOL_SIZE).sum())}")
    top100 = univ[univ["s1_top100"]]
    print("Top-100 coins removed, by first failed screen (all dates):")
    print(top100["first_failed_screen"].replace("", "kept").value_counts().to_string())
    print(f"Wrote {args.out_dir / 'universe_monthly.csv'} ({len(univ)} rows)")
    print(f"Wrote {args.out_dir / 'universe_volume_distribution.csv'} ({len(dist)} rows)")


if __name__ == "__main__":
    main()
