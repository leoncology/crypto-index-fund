"""Task 1.3: Blockworks daily history pull, 2019-07-01 to 2026-10-31.

What it pulls:
- asset-marketcap (circulating market cap and FDV) for a broad candidate set:
  today's top 400 by rank from /query/tabular/assets, plus LUNC and FTT if missing.
- asset-price (OHLC + USD volume) and asset-supply (circulating, total) only for candidates that
  are not stablecoins, not wrapped, and have a Coinbase USD pair in data/clean/coinbase_listings.csv.

Request sizing:
- At most 10 coins per request (Blockworks limit).
- At most 9,000 points per request. The docs tie the 9,000 cap to the time window, but whether it
  counts per coin or across all coins in a request is untested. To be safe we count it across
  all coins: 10 coins x 900 days = 9,000 points, so the date range is split into 900-day chunks.
- One small request per model first (first batch, first 3 days), then the full history.

Survivorship note: the candidate list is TODAY's top 400. Coins that died and dropped out of the
top 400 are missing unless added by hand (LUNC, FTT). Coinbase pairs are today's pairs only.

Run:
    .\\.venv\\Scripts\\python.exe data\\pull_blockworks_history.py          -> DRY RUN (plan only)
    .\\.venv\\Scripts\\python.exe data\\pull_blockworks_history.py --real   -> real calls.
    Only run --real after Leon has said yes to the printed call count.
"""

import math
import os
import sys
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # so config.py can be imported
import config  # noqa: E402
from api_helper import ApiClient  # noqa: E402  (same folder)

load_dotenv()  # reads .env into environment variables; the key itself is never printed

BASE = "https://api.blockworks.com/query"
MODELS = ["asset-marketcap", "asset-price", "asset-supply"]
LISTINGS_FILE = config.CLEAN_DATA_DIR / "coinbase_listings.csv"
CANDIDATES_FILE = config.CLEAN_DATA_DIR / "blockworks_candidates.csv"
ASSET_FIELDS = ("assetID,name,slug,symbol,isStablecoin,isWrappedAsset,"
                "circulatingMarketcap,circulatingMarketcapRank")

# The exact request the coverage test made for BTC and 9 others. It is cached in data/raw/,
# so repeating it is a cache hit (no call). LUNC and FTT asset IDs come from it.
CACHED_TEST_SYMBOLS = ["BTC", "ETH", "SOL", "XRP", "ADA", "DOGE", "LINK", "AVAX", "LUNC", "FTT"]

# Date window: start inclusive, end exclusive (Blockworks uses [start, end)),
# so the exclusive end is the day after BACKTEST_END
START = date.fromisoformat(config.DATA_START)
END_EXCL = date.fromisoformat(config.BACKTEST_END) + timedelta(days=1)
TOTAL_DAYS = (END_EXCL - START).days
# Longest chunk that keeps a full batch at or under the point cap: 9000 // 10 = 900 days
CHUNK_DAYS = config.BLOCKWORKS_MAX_POINTS // config.BLOCKWORKS_BATCH_SIZE
SMALL_TEST_DAYS = 3  # the "one small request first": 3 days x 10 coins = 30 points


def date_chunks():
    """Split [START, END_EXCL) into pieces of at most CHUNK_DAYS days."""
    out, s = [], START
    while s < END_EXCL:
        e = min(s + timedelta(days=CHUNK_DAYS), END_EXCL)
        out.append((s, e))
        s = e  # end is exclusive, so the next chunk starts on it with no gap or overlap
    return out


def batches(ids):
    """Split a list of asset IDs into groups of at most 10."""
    n = config.BLOCKWORKS_BATCH_SIZE
    return [ids[i:i + n] for i in range(0, len(ids), n)]


def coinbase_bases():
    """Base currencies (e.g. 'BTC') with a Coinbase USD pair that has at least one candle."""
    if not LISTINGS_FILE.exists():
        raise SystemExit(f"Missing {LISTINGS_FILE}. Run data/pull_coinbase_listings.py --real first.")
    lst = pd.read_csv(LISTINGS_FILE)
    return set(lst.loc[lst["first_candle_date"].notna(), "base_currency_id"].str.upper())


def small_test_params(ids):
    """The "one small request first": first batch, first 3 days."""
    small_end = START + timedelta(days=SMALL_TEST_DAYS)
    return {"series": ",".join(batches(ids)[0]), "start": START.isoformat(),
            "end": small_end.isoformat()}


def full_history_params(ids):
    """Every full-history request for one model: each batch of 10 x each date chunk.
    The build script reuses this so it asks the cache for exactly the same requests."""
    out = []
    for b in batches(ids):
        for s, e in date_chunks():
            # Points in this request = coins x days; must stay at or under the cap
            assert len(b) * (e - s).days <= config.BLOCKWORKS_MAX_POINTS
            out.append({"series": ",".join(b), "start": s.isoformat(), "end": e.isoformat()})
    return out


def fetch_model(client, headers, model, ids, label):
    """One small request, then the full history in batches x date chunks."""
    url = f"{BASE}/timeseries/{model}/1d"
    # 1) Small first request
    data = client.get(url, headers=headers, params=small_test_params(ids))
    if data is not None:  # real run: make sure the shape is right before spending more calls
        series = data["data"].get("series", [])
        n_pts = sum(len(s.get("points") or []) for s in series)
        print(f"{model} small test: {len(series)} series, {n_pts} points")
        if n_pts == 0:
            raise SystemExit(f"{model}: small test returned no points. Stopping before the full pull. "
                             f"Response start: {str(data)[:300]}")
    # 2) Full history
    for params in full_history_params(ids):
        data = client.get(url, headers=headers, params=params)
        if data is not None and data["data"].get("unknown_series"):
            print(f"{model} {label} unknown series:",
                  [u.get("key") for u in data["data"]["unknown_series"]])


def top_list_params():
    """Request for today's top 400 by circulating market cap rank."""
    return {"selections": ASSET_FIELDS, "sortBy": "circulatingMarketcapRank",
            "sortDirection": "asc", "pageSize": config.BLOCKWORKS_TOP_N, "page": 1}


def cached_test_params():
    """Same params as the coverage test's asset request, so it is a cache hit."""
    return {"symbolIsOneOf": ",".join(CACHED_TEST_SYMBOLS), "selections": ASSET_FIELDS,
            "sortBy": "circulatingMarketcapRank", "sortDirection": "asc", "pageSize": 100}


def build_candidates(top, test, cb_bases):
    """Turn the two asset-list responses into one candidate table with pull flags."""
    df = pd.DataFrame(top["data"])
    n_rows = len(df)
    df = df[df["circulatingMarketcapRank"].notna()]  # rows with no rank can't be "top 400"
    print(f"Top list rows: {n_rows}, with a rank: {len(df)} (asked for {config.BLOCKWORKS_TOP_N})")
    ranks = df["circulatingMarketcapRank"].tolist()
    print(f"Ranks run from {min(ranks)} to {max(ranks)}; "
          f"in ascending order as returned: {ranks == sorted(ranks)}")
    df["source"] = "top_list"
    if test is not None:
        extra = pd.DataFrame(test["data"]).drop_duplicates("symbol")  # best-ranked per ticker
        extra = extra[extra["symbol"].isin(config.BLOCKWORKS_EXTRA_SYMBOLS)]
        extra = extra[~extra["assetID"].isin(df["assetID"])]       # add only if missing
        extra["source"] = "extra"
        df = pd.concat([df, extra], ignore_index=True)
    df = df.sort_values("circulatingMarketcapRank").reset_index(drop=True)
    # A ticker can belong to several assets; only the best-ranked one is matched to Coinbase
    best_per_symbol = ~df["symbol"].str.upper().duplicated()
    df["coinbase_usd"] = df["symbol"].str.upper().isin(cb_bases) & best_per_symbol
    df["in_price_pull"] = (df["coinbase_usd"] & (df["isStablecoin"] != True)  # noqa: E712
                           & (df["isWrappedAsset"] != True))                   # noqa: E712
    return df


def calls_for(n_coins):
    """Calls for one model: 1 small test + (batches x date chunks)."""
    if n_coins == 0:
        return 0
    return 1 + math.ceil(n_coins / config.BLOCKWORKS_BATCH_SIZE) * len(date_chunks())


def main():
    real = "--real" in sys.argv
    key = os.getenv("BLOCKWORKS_API_KEY")
    if real and not key:
        raise SystemExit("BLOCKWORKS_API_KEY is empty in .env")
    headers = {"X-Blockworks-API-Key": key or ""}  # never printed: the helper doesn't log headers
    cb_bases = coinbase_bases()

    # ---- Work out the plan before any call ----
    chunks = date_chunks()
    n_top = config.BLOCKWORKS_TOP_N
    n_extra = len(config.BLOCKWORKS_EXTRA_SYMBOLS)
    n_mcap = n_top + n_extra                    # worst case: LUNC and FTT are not in the top 400
    n_px = min(n_mcap, len(cb_bases))           # upper bound: every Coinbase coin is a candidate
    plan = {"assets list (top 400)": 1,
            "asset-marketcap": calls_for(n_mcap),
            "asset-price": calls_for(n_px),
            "asset-supply": calls_for(n_px)}
    total = sum(plan.values())
    print(f"Window {START} to {END_EXCL} (end exclusive) = {TOTAL_DAYS} days "
          f"-> {len(chunks)} chunks of <= {CHUNK_DAYS} days: {[(c[1] - c[0]).days for c in chunks]}")
    print(f"Points per request <= {config.BLOCKWORKS_BATCH_SIZE} coins x {CHUNK_DAYS} days "
          f"= {config.BLOCKWORKS_BATCH_SIZE * CHUNK_DAYS} (cap {config.BLOCKWORKS_MAX_POINTS})")
    print(f"Coins: market cap {n_mcap} (top {n_top} + {n_extra} extras, worst case); "
          f"price/supply <= {n_px} (Coinbase USD bases with candles: {len(cb_bases)})")
    print("Each model = 1 small test + ceil(coins / 10) batches x chunks")
    for k, v in plan.items():
        print(f"  {k}: {v}")
    print(f"Planned Blockworks calls (UPPER BOUND): {total} | cap: {total} | "
          f"mode: {'REAL' if real else 'DRY RUN'}")

    client = ApiClient(source="blockworks", max_calls=total, dry_run=not real)

    # ---- Asset list: today's top 400 by circulating market cap rank ----
    top = client.get(f"{BASE}/tabular/assets", headers=headers, params=top_list_params())
    # LUNC and FTT: same params as the coverage test, so this is read from the cache
    test = client.get(f"{BASE}/tabular/assets", headers=headers, params=cached_test_params())

    if top is None:
        # Dry run: real asset IDs are unknown, so plan with placeholders at the worst-case counts
        mcap_ids = [f"<mcap-{i}>" for i in range(n_mcap)]
        px_ids = [f"<px-{i}>" for i in range(n_px)]
    else:
        df = build_candidates(top, test, cb_bases)
        config.CLEAN_DATA_DIR.mkdir(parents=True, exist_ok=True)
        df.to_csv(CANDIDATES_FILE, index=False)
        print(f"Saved {len(df)} candidates to {CANDIDATES_FILE}; "
              f"price/supply pull: {int(df['in_price_pull'].sum())} coins")
        mcap_ids = df["assetID"].tolist()
        px_ids = df.loc[df["in_price_pull"], "assetID"].tolist()

    # ---- Timeseries pulls ----
    fetch_model(client, headers, "asset-marketcap", mcap_ids, "mcap")
    if px_ids:
        fetch_model(client, headers, "asset-price", px_ids, "price")
        fetch_model(client, headers, "asset-supply", px_ids, "supply")
    client.summary()
    if not real:
        print("Dry run only. No Blockworks data was requested. Waiting for Leon's yes.")


if __name__ == "__main__":
    main()
