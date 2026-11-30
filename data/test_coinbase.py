"""Step 2: Coinbase public data test (no API key, public endpoints only).

Run:
    python data/test_coinbase.py          -> DRY RUN (prints the plan, no calls)
    python data/test_coinbase.py --real   -> real public calls (cached to data/raw/)
"""

import sys
from datetime import datetime, timedelta, timezone

import pandas as pd

from api_helper import ApiClient  # same folder, so a plain import works

BASE = "https://api.coinbase.com/api/v3/brokerage/market"
COINS = ["BTC", "ETH", "SOL", "XRP", "ADA", "DOGE", "LINK", "AVAX", "LTC", "DOT"]
WINDOW_DAYS = 349        # 349-day window => at most 350 daily candles (the API max)
EARLIEST_GUESS = datetime(2015, 1, 1, tzinfo=timezone.utc)  # Coinbase USD trading began ~2015
CALL_CAP = 150           # separate cap for this script (public, free, but still bounded)

# Fixed "now" = today's UTC midnight, so re-runs on the same day hit the cache
TODAY = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0)


def planned_calls():
    # Worst case: every coin has history back to 2015, plus one final empty window
    windows = (TODAY - EARLIEST_GUESS).days // WINDOW_DAYS + 2
    return 1 + len(COINS) * windows


def earliest_candle(client, product_id):
    """Step backward one window at a time until a window comes back empty."""
    end = TODAY
    earliest, count = None, 0
    while True:
        start = end - timedelta(days=WINDOW_DAYS)
        data = client.get(
            f"{BASE}/products/{product_id}/candles",
            params={"start": str(int(start.timestamp())), "end": str(int(end.timestamp())),
                    "granularity": "ONE_DAY", "limit": 350},
        )
        if data is None:          # dry run: no data, so stop after planning one call
            return None, 0
        candles = data.get("candles", [])
        if not candles:           # empty window = we've gone past the first trading day
            break
        count += len(candles)
        first_ts = min(int(c["start"]) for c in candles)   # "start" = candle open time (unix secs)
        earliest = datetime.fromtimestamp(first_ts, timezone.utc).date()
        end = start - timedelta(days=1)  # next window ends the day before this one began
    return earliest, count


def main():
    real = "--real" in sys.argv
    print(f"Planned calls (worst case): {planned_calls()} | cap: {CALL_CAP} | mode: "
          f"{'REAL' if real else 'DRY RUN'}")
    client = ApiClient(source="coinbase", max_calls=CALL_CAP, dry_run=not real, sleep_seconds=0.25)

    data = client.get(f"{BASE}/products")
    if data is None:
        print("Dry run: product list not fetched, so candle calls can't be planned per coin.")
        client.summary()
        return

    products = data["products"]
    print(f"Products returned: {len(products)} (API says num_products={data.get('num_products')})")

    # Field names, from the real BTC-USD record (no guessing)
    btc = next(p for p in products if p["product_id"] == "BTC-USD")
    print("\nField names of one product record (BTC-USD):")
    print(sorted(btc.keys()))
    min_fields = [k for k in btc if "min" in k.lower()]
    date_fields = [k for k in btc if any(w in k.lower() for w in ("date", "time", "launch", "list", "new"))]
    print("Fields with 'min':", {k: btc[k] for k in min_fields})
    print("Possible listing-date fields:", {k: btc[k] for k in date_fields} or "NONE")

    # USD quote pairs that are online (field names confirmed from the record above)
    usd_online = [p for p in products if p.get("quote_currency_id") == "USD" and p.get("status") == "online"]
    print(f"\nUSD pairs online: {len(usd_online)}")
    by_id = {p["product_id"]: p for p in usd_online}

    rows = []
    for coin in COINS:
        pid = f"{coin}-USD"
        if pid not in by_id:
            print(f"Skip {coin}: no online USD pair")
            continue
        earliest, count = earliest_candle(client, pid)
        p = by_id[pid]
        rows.append({"product": pid, "earliest_candle": earliest, "candles": count,
                     **{k: p.get(k) for k in min_fields}})

    table = pd.DataFrame(rows)
    print("\n", table.to_string(index=False))
    table.to_csv("results/coinbase_coverage.csv", index=False)  # saved for the Step 5 report
    client.summary()


if __name__ == "__main__":
    main()
