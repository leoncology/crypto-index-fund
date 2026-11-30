"""Task 9: extend the Blockworks cache past BACKTEST_END (2026-10-31) for paper trading.

The history pull (data/pull_blockworks_history.py) uses FIXED dates on purpose, so its cache keys
never change. This script leaves it alone. Instead it pulls only the days AFTER each coin's last
cached day, up to a "through" day (default: yesterday, UTC), for:
    - the same coins as the history pull (rebuilt from the cached asset lists, no calls), and
    - only coins whose data is still alive (a row within config.UPDATE_ACTIVE_DAYS of the last
      cached day), so dead feeds don't cost calls.
Models: config.UPDATE_MODELS (market cap and price; add supply with --with-supply).

Every request that succeeds is written to config.BLOCKWORKS_UPDATE_MANIFEST (model, series,
start, end). data/build_clean_tables.py reads that list and adds those days to the clean tables.
With no list, the rebuild is exactly what it was before.

Request sizing is the same as the history pull: at most 10 coins per request and at most
9,000 points (10 coins x 900 days) per request.

Run:
    .\\.venv\\Scripts\\python.exe data\\pull_blockworks_update.py                      -> DRY RUN (plan only)
    .\\.venv\\Scripts\\python.exe data\\pull_blockworks_update.py --through 2026-11-30 -> DRY RUN to that day
    .\\.venv\\Scripts\\python.exe data\\pull_blockworks_update.py --real               -> real calls.
    Only run --real after Leon has said yes to the printed call count. At about 25 calls an hour,
    the helper waits out each 429; a run can be stopped and restarted, and it continues where
    the manifest says it stopped.
Then rebuild the clean tables: .\\.venv\\Scripts\\python.exe data\\build_clean_tables.py
"""

import argparse
import math
import os
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))  # so config.py can be imported
sys.path.insert(0, str(Path(__file__).resolve().parent))         # so the data/ modules can be imported
import config  # noqa: E402
import pull_blockworks_history as pull  # noqa: E402  (base URL, batching, candidate list)
from api_helper import ApiClient  # noqa: E402

load_dotenv()  # reads .env into environment variables; the key itself is never printed

MANIFEST_COLUMNS = ["model", "series", "start", "end"]  # end is exclusive, like Blockworks
# Clean table and "has data" column for each model, used to find coins that are still alive
CLEAN_FILES = {"asset-marketcap": ("marketcap_daily.csv", "circulating_marketcap"),
               "asset-price": ("prices_daily.csv", "close"),
               "asset-supply": ("supply_daily.csv", "circulating_supply")}
HISTORY_LAST_DAY = date.fromisoformat(config.BACKTEST_END)  # the fixed pull covers up to this day


# ------------------------------------------------------------------ manifest
def manifest_file() -> Path:
    # Read from config at call time, so a test can point it at a temp folder
    return Path(config.BLOCKWORKS_UPDATE_MANIFEST)


def load_manifest() -> pd.DataFrame:
    """Every update request already pulled (empty table if there is none)."""
    f = manifest_file()
    if not f.exists():
        return pd.DataFrame(columns=MANIFEST_COLUMNS)
    return pd.read_csv(f, dtype=str)


def manifest_params(model):
    """The update requests for one model, as the params dicts the API client was given.
    build_clean_tables.py uses this to ask the cache for exactly the same requests."""
    m = load_manifest()
    m = m[m["model"] == model]
    return [{"series": r.series, "start": r.start, "end": r.end} for r in m.itertuples()]


def record(model, params):
    """Add one successful request to the manifest (once only)."""
    m = load_manifest()
    row = {"model": model, **params}
    dup = ((m["model"] == model) & (m["series"] == params["series"])
           & (m["start"] == params["start"]) & (m["end"] == params["end"]))
    if dup.any():
        return
    f = manifest_file()
    f.parent.mkdir(parents=True, exist_ok=True)
    pd.concat([m, pd.DataFrame([row])], ignore_index=True)[MANIFEST_COLUMNS].to_csv(f, index=False)


# ------------------------------------------------------------------ planning
def last_cached_day(model, ids):
    """Last day each coin is covered by a cached request: the fixed history pull covers every coin
    to BACKTEST_END; each manifest request extends its coins to (its end - 1 day)."""
    last = {c: HISTORY_LAST_DAY for c in ids}
    for p in manifest_params(model):
        end_incl = date.fromisoformat(p["end"]) - timedelta(days=1)  # end is exclusive
        for c in p["series"].split(","):
            if c in last and end_incl > last[c]:
                last[c] = end_incl
    return last


def alive_ids(model, ids, clean_dir):
    """Coins with a real data row within UPDATE_ACTIVE_DAYS of the newest day in the clean table.
    Returns (alive list, number skipped). Without a clean table every coin counts as alive."""
    fname, col = CLEAN_FILES[model]
    path = Path(clean_dir) / fname
    if not path.exists():
        return list(ids), 0
    df = pd.read_csv(path, usecols=["date", "asset_id", col])
    df = df[df[col].notna() & (df[col] > 0)]  # zero or missing values don't count as "alive"
    newest = pd.to_datetime(df["date"]).max()
    last_by_coin = pd.to_datetime(df.groupby("asset_id")["date"].max())
    cutoff = newest - pd.Timedelta(days=config.UPDATE_ACTIVE_DAYS)
    alive = set(last_by_coin[last_by_coin >= cutoff].index)
    keep = [c for c in ids if c in alive]
    return keep, len(ids) - len(keep)


def date_chunks(start, end_excl):
    """Split [start, end_excl) into pieces of at most 900 days (10 coins x 900 = 9,000 points)."""
    chunk = config.BLOCKWORKS_MAX_POINTS // config.BLOCKWORKS_BATCH_SIZE
    out, s = [], start
    while s < end_excl:
        e = min(s + timedelta(days=chunk), end_excl)
        out.append((s, e))
        s = e  # end is exclusive, so the next piece starts on it with no gap
    return out


def plan_requests(model, ids, through, clean_dir):
    """All requests still needed for one model so every alive coin reaches `through`.
    Coins are grouped by the day after their last cached day, then batched by 10."""
    alive, n_dead = alive_ids(model, ids, clean_dir)
    last = last_cached_day(model, alive)
    groups = {}  # first missing day -> coins that need data from that day
    for c in alive:
        first_missing = last[c] + timedelta(days=1)
        if first_missing <= through:
            groups.setdefault(first_missing, []).append(c)
    reqs = []
    end_excl = through + timedelta(days=1)  # Blockworks end is exclusive
    for start in sorted(groups):
        for b in pull.batches(groups[start]):
            for s, e in date_chunks(start, end_excl):
                assert len(b) * (e - s).days <= config.BLOCKWORKS_MAX_POINTS  # point cap
                reqs.append({"series": ",".join(b), "start": s.isoformat(), "end": e.isoformat()})
    return reqs, len(alive), n_dead


def candidate_ids(client):
    """Same coins as the history pull, rebuilt from the two CACHED asset-list responses."""
    cb = pd.read_csv(pull.LISTINGS_FILE)
    cb_bases = set(cb.loc[cb["first_candle_date"].notna(), "base_currency_id"].str.upper())
    top = client.get(f"{pull.BASE}/tabular/assets", params=pull.top_list_params())
    test = client.get(f"{pull.BASE}/tabular/assets", params=pull.cached_test_params())
    if top is None:
        raise SystemExit("The cached top-400 asset list is missing; run the history pull first.")
    cand = pull.build_candidates(top, test, cb_bases)
    return {"asset-marketcap": cand["assetID"].tolist(),
            "asset-price": cand.loc[cand["in_price_pull"], "assetID"].tolist(),
            "asset-supply": cand.loc[cand["in_price_pull"], "assetID"].tolist()}


# ------------------------------------------------------------------ main
def parse_args(argv):
    yesterday = datetime.now(timezone.utc).date() - timedelta(days=1)  # last fully closed UTC day
    p = argparse.ArgumentParser(description="Pull Blockworks days after the cached history (Task 9).")
    p.add_argument("--through", default=yesterday.isoformat(),
                   help="last day to include, YYYY-MM-DD (default: yesterday UTC)")
    p.add_argument("--real", action="store_true", help="make real calls (only after Leon's yes)")
    p.add_argument("--with-supply", action="store_true", help="also update asset-supply")
    p.add_argument("--clean-dir", type=Path, default=None, help="default: config.CLEAN_DATA_DIR")
    return p.parse_args(argv)


def main(argv=None):
    args = parse_args(argv)
    through = date.fromisoformat(args.through)
    today = datetime.now(timezone.utc).date()
    if through >= today:
        # Today's daily row is not closed yet; pulling it would bake a half-day into the cache
        raise SystemExit(f"--through {through} is not a closed day yet (today UTC is {today}).")
    clean_dir = args.clean_dir or config.CLEAN_DATA_DIR
    models = list(config.UPDATE_MODELS) + (["asset-supply"] if args.with_supply else [])

    key = os.getenv("BLOCKWORKS_API_KEY")
    if args.real and not key:
        raise SystemExit("BLOCKWORKS_API_KEY is empty in .env")
    headers = {"X-Blockworks-API-Key": key or ""}  # never printed: the helper doesn't log headers

    # The asset lists are cache hits, so this planning client may make no calls at all
    ids = candidate_ids(ApiClient(source="blockworks", max_calls=0, dry_run=True))

    plan = {}
    for m in models:
        reqs, n_alive, n_dead = plan_requests(m, ids[m], through, clean_dir)
        plan[m] = reqs
        print(f"{m}: {len(ids[m])} coins, {n_alive} alive, {n_dead} skipped as dead feeds | "
              f"{len(reqs)} requests")
    total = sum(len(r) for r in plan.values())
    hours = total / config.BLOCKWORKS_CALLS_PER_HOUR
    print(f"Window: day after each coin's last cached day through {through} (inclusive)")
    print(f"Planned Blockworks calls: {total} | at {config.BLOCKWORKS_CALLS_PER_HOUR}/hour about "
          f"{hours:.1f} hours ({math.ceil(hours)} hourly blocks) | mode: "
          f"{'REAL' if args.real else 'DRY RUN'}")

    client = ApiClient(source="blockworks", max_calls=total, dry_run=not args.real)
    for m, reqs in plan.items():
        url = f"{pull.BASE}/timeseries/{m}/1d"
        for params in reqs:
            data = client.get(url, headers=headers, params=params)
            if data is not None:  # real call (or cache hit): remember it for the rebuild
                record(m, params)
    client.summary()
    if not args.real:
        print("Dry run only. No Blockworks data was requested. Waiting for Leon's yes.")
    else:
        print(f"Requests listed in {manifest_file()}. Now run data\\build_clean_tables.py.")
    return total


if __name__ == "__main__":
    main()
