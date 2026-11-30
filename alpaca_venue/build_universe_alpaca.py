"""Monthly universe for the Alpaca experiment. Writes results/alpaca/universe_monthly.csv.

It runs the SAME screens as universe/build_universe.py (that file is not edited), with one change
to screen 3: a coin must have a Coinbase USD pair on the rebalance date (as before) AND be on
Alpaca's USD pair list (alpaca_usd_pairs.csv).

Run:
    .\\.venv\\Scripts\\python.exe alpaca_venue\\build_universe_alpaca.py

ASSUMPTIONS
  AL1  Alpaca's list comes from its support page "What cryptocurrencies does Alpaca currently
       support?" (page dated March 2026, read 2026-11-30):
       https://alpaca.markets/support/what-cryptocurrencies-does-alpaca-currently-support
  AL2  HINDSIGHT: Alpaca does not publish when each coin was added, so today's list is used for
       every month back to 2020. Coins Alpaca added late (HYPE, ONDO, ADA, ...) are treated as
       tradable earlier than they really were. The Coinbase first candle date still stops a coin
       from entering before it traded anywhere in the US, which limits the damage, but the
       backtest will look somewhat better than reality.
  AL3  The listing date used for screen 3 stays the Coinbase first candle date (the earliest
       date we know a US USD pair existed). Only coins on Alpaca's list keep it.
  AL4  Tickers are matched on the asset that already won the Coinbase ticker match in
       assets.csv (coinbase_usd = True), so a look-alike token with the same ticker can't slip in.
  AL5  Column names are kept as in the Coinbase file so the backtest can read it unchanged.
       In THIS file, s3_coinbase_listed means "Coinbase pair AND on Alpaca". The extra column
       on_alpaca shows the Alpaca part, and coins dropped only for Alpaca get the label
       3_not_on_alpaca.
"""

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))   # so "config", "universe" and "alpaca_venue" import from anywhere
from universe import build_universe as bu  # noqa: E402
from alpaca_venue import settings  # noqa: E402

PAIRS_FILE = Path(__file__).resolve().parent / "alpaca_usd_pairs.csv"


def alpaca_symbols():
    """Upper-case tickers on Alpaca's USD pair list."""
    return set(pd.read_csv(PAIRS_FILE)["symbol"].astype(str).str.strip().str.upper())


def alpaca_asset_ids(assets, symbols):
    """asset_ids that are on Alpaca: ticker on the list AND the winner of the Coinbase ticker match (AL4)."""
    sym = assets["symbol"].astype(str).str.upper()
    return set(assets.index[sym.isin(symbols) & assets["coinbase_usd"]])


def main():
    symbols = alpaca_symbols()
    original_load = bu.load_inputs
    on_alpaca = set()   # filled in by the wrapper below, used again after the run

    def load_inputs_alpaca(clean_dir):
        """Same clean tables, but coins not on Alpaca lose their listing date, so screen 3 drops them."""
        assets, mcap, prices = original_load(clean_dir)
        on_alpaca.update(alpaca_asset_ids(assets, symbols))
        not_on = ~assets.index.isin(list(on_alpaca))
        assets.loc[not_on, "first_candle_date"] = pd.NaT   # NaT fails screen 3 (see build_universe)
        return assets, mcap, prices

    # Swap the loader inside this run only; universe/build_universe.py on disk is unchanged
    bu.load_inputs = load_inputs_alpaca
    out_dir = settings.ALPACA_RESULTS_DIR
    # build_universe reads its options from the command line, so hand it the Alpaca output folder
    sys.argv = [sys.argv[0], "--out-dir", str(out_dir)]
    bu.main()

    # ---- Mark the Alpaca part of screen 3 so the file explains itself (AL5) ----
    path = out_dir / "universe_monthly.csv"
    univ = pd.read_csv(path)
    univ["on_alpaca"] = univ["asset_id"].isin(on_alpaca)
    # A coin that failed screen 3 only because Alpaca lacks it had a Coinbase date the original file would show
    dropped_for_alpaca = (univ["first_failed_screen"] == "3_no_coinbase_pair_yet") & ~univ["on_alpaca"]
    univ.loc[dropped_for_alpaca, "first_failed_screen"] = "3_not_on_alpaca"
    univ.to_csv(path, index=False)

    found = sorted(univ.loc[univ["on_alpaca"], "symbol"].astype(str).str.upper().unique())
    missing = sorted(symbols - set(found))
    print(f"Alpaca tickers matched in the data: {len(found)} of {len(symbols)}")
    print(f"Not found in the data (never in the top-400 list, or no Coinbase match): {', '.join(missing) or 'none'}")


if __name__ == "__main__":
    main()
