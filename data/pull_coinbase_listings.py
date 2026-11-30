"""Task 1.2: Coinbase listing dates for every USD product (public endpoints, no API key).

For each Coinbase product quoted in USD, find:
- the first daily candle date (used as the listing date; `new_at` is unreliable), and
- `quote_min_size` (the smallest order in USD the venue accepts).

How the first candle is found:
The old test walked BACKWARD from today and stopped at the first empty window. That broke on
XRP, which was suspended 2021-23: the empty gap looked like "before listing". This script walks
FORWARD from 2015-01-01 in fixed 350-day windows. Every window before the listing comes back
empty, and the first window that holds any candle contains the true first candle. A trading gap
after listing can't fool it, because we stop at the first NON-empty window.

Known gap (survivorship): Coinbase only returns products that exist today. Coins that had a
Coinbase pair in the past and were later removed are missing.

Run:
    .\\.venv\\Scripts\\python.exe data\\pull_coinbase_listings.py          -> DRY RUN (plan only)
    .\\.venv\\Scripts\\python.exe data\\pull_coinbase_listings.py --real   -> real public calls

Output: data/clean/coinbase_listings.csv
"""

import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # so config.py can be imported
import config  # noqa: E402
from api_helper import ApiClient  # noqa: E402  (same folder)

BASE = "https://api.coinbase.com/api/v3/brokerage/market"
WINDOW_DAYS = 349  # start + 349 days => at most 350 daily candles, the API maximum per call
EARLIEST = datetime.fromisoformat(config.COINBASE_EARLIEST).replace(tzinfo=timezone.utc)
# "Now" = today's UTC midnight, used only to clip the last window
TODAY = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)
OUT_FILE = config.CLEAN_DATA_DIR / "coinbase_listings.csv"


def windows():
    """All (start, end) windows from 2015-01-01 up to today, oldest first.
    Windows are anchored on the fixed start date, so their cache keys stay the same on re-runs
    (only the last, clipped window changes from day to day)."""
    out, start = [], EARLIEST
    while start < TODAY:
        end = min(start + timedelta(days=WINDOW_DAYS), TODAY)
        out.append((start, end))
        start = end + timedelta(days=1)  # next window starts the day after this one ends
    return out


def first_candle(client, product_id, wins):
    """Walk the windows oldest first; return (first candle date, windows checked)."""
    for i, (start, end) in enumerate(wins, start=1):
        data = client.get(
            f"{BASE}/products/{product_id}/candles",
            params={"start": str(int(start.timestamp())), "end": str(int(end.timestamp())),
                    "granularity": "ONE_DAY", "limit": 350},
        )
        if data is None:  # dry run: nothing came back, keep walking to count every planned call
            continue
        candles = data.get("candles", [])
        if candles:
            # "start" is each candle's open time in unix seconds; the smallest is the first day
            first_ts = min(int(c["start"]) for c in candles)
            return datetime.fromtimestamp(first_ts, timezone.utc).date(), i
    return None, len(wins)  # no candle at all (or dry run)


def main():
    real = "--real" in sys.argv
    wins = windows()
    # The product list was cached by the coverage test; read it the same way (a cache hit is not a call)
    probe = ApiClient(source="coinbase", max_calls=1, dry_run=True)
    products_data = probe.get(f"{BASE}/products")
    if products_data is None:
        n_usd = None  # unknown until the product list is fetched
        print("Product list not cached yet: the plan below counts only the product-list call.")
    else:
        usd = [p for p in products_data["products"] if p.get("quote_currency_id") == "USD"]
        n_usd = len(usd)

    # Worst case: every USD product needs every window (listed late, or never traded)
    planned = (0 if products_data else 1) + (n_usd or 0) * len(wins)
    print(f"USD products: {n_usd} | windows per product (2015-01-01 to today): {len(wins)}")
    print(f"Planned Coinbase calls (worst case): {planned} | cap: {planned} | "
          f"mode: {'REAL' if real else 'DRY RUN'}")
    if products_data is None:
        # Fetch the product list itself first (dry run only prints the plan)
        client = ApiClient(source="coinbase", max_calls=1, dry_run=not real)
        products_data = client.get(f"{BASE}/products")
        if products_data is None:
            client.summary()
            return
        usd = [p for p in products_data["products"] if p.get("quote_currency_id") == "USD"]

    # The cap equals the worst-case plan, so the script can never make more calls than it printed
    client = ApiClient(source="coinbase", max_calls=max(planned, 1), dry_run=not real,
                       sleep_seconds=0.2)

    rows = []
    for n, p in enumerate(usd, start=1):
        pid = p["product_id"]
        first, checked = first_candle(client, pid, wins)
        rows.append({
            "product_id": pid,
            "base_currency_id": p.get("base_currency_id"),
            "status": p.get("status"),                    # online / delisted
            "trading_disabled": p.get("trading_disabled"),
            "quote_min_size": p.get("quote_min_size"),    # smallest order in USD
            "base_min_size": p.get("base_min_size"),
            "first_candle_date": first,
            "windows_checked": checked,
            "new_at": p.get("new_at"),                    # kept for reference only (unreliable)
        })
        if n % 25 == 0:  # progress line every 25 products
            print(f"  {n}/{len(usd)} products done | calls so far: {client.calls_made}")

    if not real:
        print("Dry run: no candles fetched, so no CSV written.")
        client.summary()
        return

    table = pd.DataFrame(rows).sort_values("product_id")
    config.CLEAN_DATA_DIR.mkdir(parents=True, exist_ok=True)
    table.to_csv(OUT_FILE, index=False)
    print(f"\nSaved {len(table)} rows to {OUT_FILE}")
    print(f"With a first candle: {table['first_candle_date'].notna().sum()} | "
          f"no candles at all: {table['first_candle_date'].isna().sum()}")
    check = table[table["product_id"].isin(["BTC-USD", "ETH-USD", "XRP-USD", "SOL-USD"])]
    print(check[["product_id", "first_candle_date", "windows_checked", "quote_min_size"]]
          .to_string(index=False))
    client.summary()


if __name__ == "__main__":
    main()
