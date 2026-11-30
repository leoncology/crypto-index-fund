"""Task 2: data quality checks on the clean tables (no API calls).

Checks from .md/02_data_sources.md:
1. Missing days (gaps between a coin's first and last date)
2. Zero or negative prices
3. Market cap approximately equals close price x circulating supply
4. Extreme one-day moves, flagged for review
Plus coverage: how many coins have market-cap data on the dates in config.QC_COVERAGE_DATES.

Run:
    .\\.venv\\Scripts\\python.exe data\\quality_checks.py
Output: results/data_quality_report.md
"""

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # so config.py can be imported
import config  # noqa: E402

REPORT = config.RESULTS_DIR / "data_quality_report.md"


def md_table(df, max_rows=15):
    """Small markdown table writer (avoids needing the 'tabulate' library)."""
    if df.empty:
        return "_none_\n"
    df = df.head(max_rows)
    lines = ["| " + " | ".join(map(str, df.columns)) + " |",
             "|" + "---|" * len(df.columns)]
    for _, r in df.iterrows():
        lines.append("| " + " | ".join(
            f"{v:.4g}" if isinstance(v, float) else str(v) for v in r.values) + " |")
    return "\n".join(lines) + "\n"


def load(name):
    df = pd.read_csv(config.CLEAN_DATA_DIR / name)
    df["date"] = pd.to_datetime(df["date"])
    return df


def missing_days(df, label):
    """Per asset: calendar days between its first and last date with no row."""
    g = df.groupby(["asset_id", "symbol"])["date"].agg(["min", "max", "count"]).reset_index()
    g["expected"] = (g["max"] - g["min"]).dt.days + 1  # inclusive day count
    g["missing"] = g["expected"] - g["count"]
    bad = g[g["missing"] > 0].sort_values("missing", ascending=False)
    text = (f"- {label}: {len(g)} assets, {len(bad)} with gaps, "
            f"{int(g['missing'].sum())} missing asset-days in total.\n")
    out = bad[["symbol", "asset_id", "min", "max", "missing"]].copy()
    out["min"] = out["min"].dt.date
    out["max"] = out["max"].dt.date
    return text, out


def main():
    mcap = load("marketcap_daily.csv")
    px = load("prices_daily.csv")
    sup = load("supply_daily.csv")
    assets = pd.read_csv(config.CLEAN_DATA_DIR / "assets.csv")
    r = [f"# Data Quality Report\n",
         f"Window: {config.DATA_START} to {config.BACKTEST_END}. Source: Blockworks daily, "
         f"cached pull. Built by `data/quality_checks.py`.\n"]

    # ---- Overview ----
    r.append("## Overview\n")
    r.append(f"- Candidates: {len(assets)} (today's top {config.BLOCKWORKS_TOP_N} by rank, plus "
             f"{', '.join(config.BLOCKWORKS_EXTRA_SYMBOLS)} if missing).\n")
    r.append(f"- Price and supply pulled for {int(assets['in_price_pull'].sum())} coins "
             f"(not stablecoin, not wrapped, with a Coinbase USD pair).\n")
    for name, df in [("marketcap_daily.csv", mcap), ("prices_daily.csv", px), ("supply_daily.csv", sup)]:
        r.append(f"- `{name}`: {len(df):,} rows, {df['asset_id'].nunique()} assets.\n")
    no_mcap = assets[~assets["asset_id"].isin(mcap["asset_id"])]
    r.append(f"- Candidates with no market-cap data at all: {len(no_mcap)}.\n")

    # ---- Coverage on key dates ----
    r.append("\n## Market-cap coverage on key dates\n")
    r.append("The 2020-07-01 backtest start needs broad coverage from 2019-07 (12 months of seasoning).\n\n")
    for d in config.QC_COVERAGE_DATES:
        day = mcap[(mcap["date"] == d) & (mcap["circulating_marketcap"] > 0)]
        r.append(f"- {d}: {day['asset_id'].nunique()} coins have a positive market cap.\n")
    first = mcap[mcap["circulating_marketcap"] > 0].groupby("asset_id")["date"].min()
    by_year = first.dt.year.value_counts().sort_index()
    r.append("\nFirst market-cap date by year (number of coins): "
             + ", ".join(f"{y}: {n}" for y, n in by_year.items()) + ".\n")
    r.append("Coins whose data starts after 2019-07-01 mostly launched later, but this can't "
             "be told apart from late coverage by the data source.\n")

    # ---- 1. Missing days ----
    r.append("\n## 1. Missing days\n")
    # Coins in the price pull are the ones that can be traded, so split market-cap gaps by that
    traded = set(assets.loc[assets["in_price_pull"], "asset_id"])
    for name, df in [("market cap", mcap), ("market cap, price-pull coins only",
                                             mcap[mcap["asset_id"].isin(traded)]),
                     ("price", px), ("supply", sup)]:
        text, table = missing_days(df, name)
        r.append(text)
        if name == "price":  # the backtest trades on prices, so show the worst gaps here
            r.append("\nWorst price gaps:\n\n" + md_table(table) + "\n")

    # ---- 2. Zero or negative prices ----
    r.append("\n## 2. Zero, negative or missing prices\n")
    price_cols = [c for c in ["open", "high", "low", "close"] if c in px.columns]
    bad_px = px[(px[price_cols] <= 0).any(axis=1) | px["close"].isna()]
    r.append(f"- Rows with a zero, negative or missing price: {len(bad_px)} "
             f"across {bad_px['asset_id'].nunique()} assets.\n\n")
    r.append(md_table(bad_px.groupby("symbol").size().rename("rows").reset_index()
                      .sort_values("rows", ascending=False)))

    # Zero market caps: a coin with a zero market cap can't rank, so count them by coin type
    zero = mcap[mcap["circulating_marketcap"] <= 0]
    z_traded = zero[zero["asset_id"].isin(traded)]
    r.append(f"\n- Market-cap rows that are zero or negative: {len(zero):,} across "
             f"{zero['asset_id'].nunique()} assets; of these, {len(z_traded):,} rows across "
             f"{z_traded['asset_id'].nunique()} price-pull coins.\n\n")
    r.append("Most zero market caps (all candidates):\n\n")
    r.append(md_table(zero.groupby(["symbol", "asset_id"]).size().rename("zero_days").reset_index()
                      .merge(assets[["asset_id", "name"]], on="asset_id")
                      .sort_values("zero_days", ascending=False)[["symbol", "name", "zero_days"]]))

    # ---- 3. Market cap vs price x circulating supply ----
    r.append("\n## 3. Market cap vs price x circulating supply\n")
    m = (mcap[["asset_id", "symbol", "date", "circulating_marketcap"]]
         .merge(px[["asset_id", "date", "close"]], on=["asset_id", "date"])
         .merge(sup[["asset_id", "date", "circulating_supply"]], on=["asset_id", "date"]))
    m = m[(m["close"] > 0) & (m["circulating_supply"] > 0)]
    m["ratio"] = m["circulating_marketcap"] / (m["close"] * m["circulating_supply"])
    m["off"] = (m["ratio"] - 1).abs() > config.QC_MCAP_TOLERANCE
    per = (m.groupby("symbol").agg(days=("ratio", "size"), median_ratio=("ratio", "median"),
                                   pct_days_off=("off", "mean")).reset_index())
    per["pct_days_off"] = per["pct_days_off"] * 100
    r.append(f"- Asset-days compared: {len(m):,}. Outside +/-{config.QC_MCAP_TOLERANCE:.0%}: "
             f"{int(m['off'].sum()):,} ({m['off'].mean():.1%}).\n")
    r.append(f"- Coins with more than 10% of days off: {(per['pct_days_off'] > 10).sum()} "
             f"of {len(per)}.\n\nCoins with any day off:\n\n")
    r.append(md_table(per[per["pct_days_off"] > 0].sort_values("pct_days_off", ascending=False)))

    # ---- 4. Extreme one-day moves ----
    r.append(f"\n## 4. Extreme one-day moves (|close change| > {config.QC_EXTREME_MOVE:.0%})\n")
    # Zero/negative prices are already reported in check 2; leave them out so they don't show as "inf"
    px = px[px["close"] > 0].sort_values(["asset_id", "date"])
    # Change vs the previous row of the same coin; gaps make this a multi-day change
    px["ret"] = px.groupby("asset_id")["close"].pct_change()
    ext = px[px["ret"].abs() > config.QC_EXTREME_MOVE]
    r.append(f"- Flagged moves: {len(ext)} across {ext['asset_id'].nunique()} coins. "
             f"These need review, not automatic removal: crashes like LUNC are real.\n\n")
    show = ext.assign(date=ext["date"].dt.date, move_pct=ext["ret"] * 100)
    r.append(md_table(show.reindex(show["move_pct"].abs().sort_values(ascending=False).index)
                      [["symbol", "date", "close", "move_pct"]], max_rows=20))

    # ---- Known biases ----
    r.append("\n## Known biases and gaps\n")
    r.append("- **Survivorship:** candidates are today's top 400 plus LUNC and FTT. Coins that "
             "were big in 2019-2022 and later died or fell out of the top 400 are missing, which "
             "flatters the backtest.\n")
    r.append("- **Coinbase pairs:** only today's Coinbase products are known, so coins that had a "
             "Coinbase pair in the past but were delisted are missing from the price pull.\n")
    r.append("- **Ticker matching:** Blockworks assets are matched to Coinbase by ticker; only the "
             "best-ranked asset per ticker gets the match.\n")

    config.RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("".join(r), encoding="utf-8")
    print("".join(r))
    print(f"Saved {REPORT}")


if __name__ == "__main__":
    main()
