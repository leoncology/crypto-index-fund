"""Backtest for the Alpaca experiment. Uses backtest/run_backtest.py unchanged, through its own options.

Writes the dashboard files into results/alpaca/ (base case) and a sensitivity run into
results/alpaca/min_1usd/. Nothing under results/ outside alpaca/ is written.

Run (after alpaca_venue\\build_universe_alpaca.py):
    .\\.venv\\Scripts\\python.exe alpaca_venue\\run_backtest_alpaca.py

ASSUMPTIONS (on top of the engine's A1-A13)
  AB1  Fee = Alpaca tier-1 taker 0.25% on every trade (settings.ALPACA_TAKER_FEE).
  AB2  Slippage stays the engine's placeholder (0.10% top-10 coins, 0.30% others). Alpaca routes
       to market makers, so real slippage may differ; unverified, same as for Coinbase.
  AB3  Venue minimum = a flat settings.ALPACA_MIN_ORDER_USD ($10, unverified) for every coin,
       in place of Coinbase's quote_min_size. A $1 run shows how much this choice matters.
  AB4  Same period as the Coinbase baseline (2020-07-01 to 2025-10-31): the holdout year stays shut.
  AB5  The universe is results/alpaca/universe_monthly.csv, which uses today's Alpaca list for
       every past month (hindsight, see build_universe_alpaca.py AL2).
"""

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import config  # noqa: E402
from backtest import run_backtest  # noqa: E402
from alpaca_venue import settings  # noqa: E402

OUT = settings.ALPACA_RESULTS_DIR


def write_listings(min_usd, path):
    """A listings file in the shape the engine expects (product_id, quote_min_size), one row per
    Coinbase product name, so the engine's asset -> product lookup finds a minimum for every coin."""
    assets = pd.read_csv(config.CLEAN_DATA_DIR / "assets.csv")
    products = assets[run_backtest.ASSET_COLS["product"]].dropna().unique()
    pd.DataFrame({run_backtest.LISTING_COLS["product"]: products,
                  run_backtest.LISTING_COLS["min_size"]: min_usd}).to_csv(path, index=False)


def run(results_dir, min_usd):
    results_dir.mkdir(parents=True, exist_ok=True)
    listings = results_dir / "alpaca_listings.csv"
    write_listings(min_usd, listings)
    print(f"\n=== Alpaca backtest, minimum order ${min_usd:g} -> {results_dir} ===")
    run_backtest.main([
        "--universe-file", str(OUT / "universe_monthly.csv"),
        "--listings-file", str(listings),
        "--results-dir", str(results_dir),
        "--fee-rate", str(settings.ALPACA_TAKER_FEE),
        "--end", config.PRE_HOLDOUT_END,   # AB4
        "--no-download",                    # use the S&P 500 file already on disk
    ])


def main():
    if not (OUT / "universe_monthly.csv").exists():
        sys.exit("Run alpaca_venue\\build_universe_alpaca.py first.")
    run(OUT, settings.ALPACA_MIN_ORDER_USD)                               # base case, read by the dashboard
    run(OUT / "min_1usd", settings.ALPACA_MIN_ORDER_USD_LOW)              # sensitivity


if __name__ == "__main__":
    main()
