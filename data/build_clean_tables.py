"""Task 2: build clean long-format tables from the cached Blockworks responses.

Reads ONLY the cache in data/raw/. It can never make an API call: the client runs with a call
cap of 0, so a request that is not cached raises an error instead of going to the network.
Run data/pull_blockworks_history.py --real first (after Leon's yes) to fill the cache.

Writes to data/clean/ (one row per asset and day; asset ID is the key, because several
assets can share a ticker; symbol is kept as a column):
    assets.csv          asset ID, symbol, name, flags, today's rank, Coinbase pair info
    marketcap_daily.csv circulating market cap, FDV
    prices_daily.csv    open, high, low, close, USD volume
    supply_daily.csv    circulating and total supply

Task 9: if data/pull_blockworks_update.py has pulled days after BACKTEST_END, they are listed in
config.BLOCKWORKS_UPDATE_MANIFEST and added here (also cache only). No list = same output as before.

Run:
    .\\.venv\\Scripts\\python.exe data\\build_clean_tables.py
"""

import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # so config.py can be imported
import config  # noqa: E402
import pull_blockworks_history as pull  # noqa: E402  (same folder: request shapes live there)
import pull_blockworks_update as update  # noqa: E402  (Task 9: list of update requests after BACKTEST_END)
from api_helper import ApiClient  # noqa: E402

# Output file name for each model
OUTPUTS = {"asset-marketcap": "marketcap_daily.csv",
           "asset-price": "prices_daily.csv",
           "asset-supply": "supply_daily.csv"}


def cache_only_client():
    # dry_run=True plus max_calls=0: a cache hit returns data; anything else raises RuntimeError
    return ApiClient(source="blockworks", max_calls=0, dry_run=True)


def series_to_rows(data, wanted_ids):
    """Flatten one timeseries response into rows of (date, asset_id, symbol, field values)."""
    d = data["data"]
    # Column names come from the response itself, e.g. "circulating-marketcap" -> "circulating_marketcap"
    fields = [f["field"].replace("-", "_") for f in d["point_schema"]][1:]  # first field is time
    rows = []
    for s in d.get("series", []):
        if s["key"] not in wanted_ids:  # keep only series this request asked for
            continue
        symbol = (s.get("entity") or {}).get("symbol")
        for p in s.get("points") or []:
            row = {"date": datetime.fromtimestamp(p[0], timezone.utc).date().isoformat(),
                   "asset_id": s["key"], "symbol": symbol}
            row.update(dict(zip(fields, p[1:])))  # values follow point_schema order
            rows.append(row)
    return rows


def update_rows(client, model, ids):
    """Rows from the update requests (data/pull_blockworks_update.py) for days AFTER BACKTEST_END.
    No manifest file = no rows, so a rebuild from the history cache alone is unchanged."""
    url = f"{pull.BASE}/timeseries/{model}/1d"
    wanted, rows = set(ids), []
    for params in update.manifest_params(model):  # the exact requests the update made
        data = client.get(url, params=params)      # cache only; a missing file raises an error
        part = series_to_rows(data, set(params["series"].split(",")) & wanted)
        # Keep only days inside that request's own window [start, end) and after the history end
        rows += [r for r in part if params["start"] <= r["date"] < params["end"]
                 and r["date"] > config.BACKTEST_END]
    return rows


def build_model(client, model, ids):
    url = f"{pull.BASE}/timeseries/{model}/1d"
    rows, unknown = [], []
    for params in pull.full_history_params(ids):  # the exact requests the pull made
        data = client.get(url, params=params)
        rows += series_to_rows(data, set(params["series"].split(",")))
        unknown += [u.get("key") for u in data["data"].get("unknown_series") or []]
    df = pd.DataFrame(rows)
    if df.empty:
        return df, unknown
    # Date chunks don't overlap ([start, end)), but drop exact repeats just in case
    df = df.drop_duplicates(["asset_id", "date"]).sort_values(["asset_id", "date"])
    # Keep the pull window only (2019-07-01 to 2026-10-31)
    df = df[(df["date"] >= config.DATA_START) & (df["date"] <= config.BACKTEST_END)]
    # Task 9: add the days pulled by the update script, if any (all dated after BACKTEST_END)
    extra = update_rows(client, model, ids)
    if extra:
        df = pd.concat([df, pd.DataFrame(extra)], ignore_index=True)
        # Overlapping update requests can repeat a day; keep one row per coin and day
        df = df.drop_duplicates(["asset_id", "date"]).sort_values(["asset_id", "date"])
    return df, unknown


def main():
    client = cache_only_client()
    cb = pd.read_csv(pull.LISTINGS_FILE)
    cb_bases = set(cb.loc[cb["first_candle_date"].notna(), "base_currency_id"].str.upper())

    # ---- Candidate list, from the cached asset-list responses ----
    top = client.get(f"{pull.BASE}/tabular/assets", params=pull.top_list_params())
    test = client.get(f"{pull.BASE}/tabular/assets", params=pull.cached_test_params())
    cand = pull.build_candidates(top, test, cb_bases)

    # ---- assets.csv ----
    assets = cand.rename(columns={
        "assetID": "asset_id", "isStablecoin": "is_stablecoin", "isWrappedAsset": "is_wrapped",
        "circulatingMarketcapRank": "rank_today", "circulatingMarketcap": "mcap_today"})
    # Coinbase info only for the asset that won the ticker match
    cb = cb.assign(symbol_upper=cb["base_currency_id"].str.upper())
    cb_cols = cb[["symbol_upper", "product_id", "first_candle_date", "quote_min_size", "status"]]
    cb_cols = cb_cols.rename(columns={"product_id": "coinbase_product", "status": "coinbase_status"})
    assets["symbol_upper"] = assets["symbol"].str.upper()
    assets = assets.merge(cb_cols, on="symbol_upper", how="left")
    cb_fields = ["coinbase_product", "first_candle_date", "quote_min_size", "coinbase_status"]
    assets.loc[~assets["coinbase_usd"], cb_fields] = None  # blank for the losing duplicate ticker
    assets = assets.drop(columns="symbol_upper")
    config.CLEAN_DATA_DIR.mkdir(parents=True, exist_ok=True)
    assets.to_csv(config.CLEAN_DATA_DIR / "assets.csv", index=False)
    print(f"assets.csv: {len(assets)} assets | price/supply pulled: {int(assets['in_price_pull'].sum())}")

    # ---- daily tables ----
    mcap_ids = cand["assetID"].tolist()
    px_ids = cand.loc[cand["in_price_pull"], "assetID"].tolist()
    for model, ids in [("asset-marketcap", mcap_ids), ("asset-price", px_ids),
                       ("asset-supply", px_ids)]:
        df, unknown = build_model(client, model, ids)
        df.to_csv(config.CLEAN_DATA_DIR / OUTPUTS[model], index=False)
        n_assets = df["asset_id"].nunique() if not df.empty else 0
        print(f"{OUTPUTS[model]}: {len(df)} rows, {n_assets} of {len(ids)} assets have data, "
              f"unknown series: {len(set(unknown))}")
    client.summary()  # should show 0 calls


if __name__ == "__main__":
    main()
