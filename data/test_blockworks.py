"""Step 3: Blockworks Data API coverage test (4 requests).

Call 1: look up asset IDs by ticker.
Calls 2-4: market cap, price/volume, supply timeseries for 10 assets with bounds=true
           (returns only the first and last point, so we learn the earliest date cheaply).

Run:
    python data/test_blockworks.py          -> DRY RUN (prints the plan, no calls)
    python data/test_blockworks.py --real   -> real calls (cached afterwards)
"""

import os
import sys
from datetime import datetime, timezone

import pandas as pd
from dotenv import load_dotenv

from api_helper import ApiClient

load_dotenv()

BASE = "https://api.blockworks.com/query"
# 8 live large caps + 2 "dead" coins (LUNC = old Terra, FTT = FTX token).
# LTC and DOT are left out: the batch limit is 10 series and Coinbase already covered them.
SYMBOLS = ["BTC", "ETH", "SOL", "XRP", "ADA", "DOGE", "LINK", "AVAX", "LUNC", "FTT"]
MODELS = ["asset-marketcap", "asset-price", "asset-supply"]


def to_date(ts):
    """Timestamps may come back as unix seconds, unix milliseconds, or text; return a date."""
    if isinstance(ts, (int, float)):
        if ts > 1e12:          # milliseconds are 1000x bigger than seconds
            ts = ts / 1000
        return datetime.fromtimestamp(ts, timezone.utc).date()
    return str(ts)[:10]        # text like "2015-08-07T00:00:00Z" -> "2015-08-07"


def main():
    real = "--real" in sys.argv
    key = os.getenv("BLOCKWORKS_API_KEY")
    if not key:
        raise SystemExit("BLOCKWORKS_API_KEY is empty in .env")
    headers = {"X-Blockworks-API-Key": key}  # never printed: the helper doesn't log headers
    client = ApiClient(source="blockworks", max_calls=4, dry_run=not real)
    print(f"Planned calls: 4 | mode: {'REAL' if real else 'DRY RUN'}")

    # --- Call 1: asset IDs. Sorted by market-cap rank so the "real" coin wins a shared ticker.
    assets = client.get(f"{BASE}/tabular/assets", headers=headers, params={
        "symbolIsOneOf": ",".join(SYMBOLS),
        "selections": "assetID,name,slug,symbol,isStablecoin,isWrappedAsset,"
                      "circulatingMarketcap,circulatingMarketcapRank",
        "sortBy": "circulatingMarketcapRank", "sortDirection": "asc", "pageSize": 100,
    })

    if assets is None:  # dry run: we don't know the IDs yet, so use placeholders
        ids = [f"<id-{s}>" for s in SYMBOLS]
    else:
        df = pd.DataFrame(assets["data"])
        print(f"\nAsset rows returned: {len(df)} (several assets can share a ticker)")
        # Keep the first (best-ranked) row per ticker
        picked = df.drop_duplicates("symbol").set_index("symbol").reindex(SYMBOLS)
        print(picked[["name", "slug", "circulatingMarketcapRank", "isStablecoin"]].to_string())
        missing = picked[picked["assetID"].isna()].index.tolist()
        if missing:
            print("No asset found for:", missing)
        ids = picked["assetID"].dropna().tolist()

    # --- Calls 2-4: earliest/latest point per model, all 10 assets in one call each
    rows = []
    for model in MODELS:
        try:
            data = client.get(f"{BASE}/timeseries/{model}/1d", headers=headers,
                              params={"series": ",".join(ids), "bounds": "true"})
        except RuntimeError as e:  # e.g. 403 = this plan lacks access; keep testing the others
            print(f"\n{model}: FAILED -> {e}")
            continue
        if data is None:
            continue
        d = data["data"]
        print(f"\n{model} fields:", [f.get("field") for f in d.get("point_schema", [])])
        if d.get("unknown_series"):
            print(f"{model} unknown series:", [u.get("key") for u in d["unknown_series"]])
        for s in d.get("series", []):
            pts = s.get("points") or []
            rows.append({
                "model": model,
                "symbol": (s.get("entity") or {}).get("symbol"),
                "first_date": to_date(pts[0][0]) if pts else None,
                "last_date": to_date(pts[-1][0]) if pts else None,
                "first_values": pts[0][1:] if pts else None,  # values on the earliest day
            })

    if rows:
        table = pd.DataFrame(rows)
        print("\n", table.to_string(index=False))
        table.to_csv("results/blockworks_coverage.csv", index=False)
    client.summary()


if __name__ == "__main__":
    main()
