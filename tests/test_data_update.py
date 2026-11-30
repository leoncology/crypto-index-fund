"""Offline test for data/pull_blockworks_update.py and its part in data/build_clean_tables.py.

1. Runs tests/fake_cache_test.py first, which builds a fake Blockworks cache and fake clean tables
   in <system temp>/crypto_trader_tests/fake (never the real data/).
2. Plans an update through 2026-11-10 and checks the requests (start 2026-11-01, <= 10 coins,
   <= 9,000 points).
3. Pretends the update ran: writes made-up responses for exactly those requests into the fake
   cache and lists them in a temp manifest. No API calls (every client has a call cap of 0).
4. Rebuilds the clean tables: the history rows must be unchanged and the 10 new days must appear.
5. Plans again: nothing is left to pull.

Run:
    .\\.venv\\Scripts\\python.exe tests\\test_data_update.py
"""
import json
import subprocess
import sys
import tempfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
PY = ROOT / ".venv" / "Scripts" / "python.exe"
SCR = Path(tempfile.gettempdir()) / "crypto_trader_tests" / "fake"  # the folder fake_cache_test.py fills

# ---- 1. fake cache + fake clean tables ----
r = subprocess.run([str(PY), str(ROOT / "tests" / "fake_cache_test.py")], capture_output=True, text=True)
assert r.returncode == 0, r.stdout[-2000:] + r.stderr[-2000:]
print("fake_cache_test.py: " + r.stdout.strip().splitlines()[-1])

# Point every folder at the temp copy BEFORE importing the data modules
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "data"))
import config  # noqa: E402
config.RAW_CACHE_DIR, config.CLEAN_DATA_DIR = SCR / "raw", SCR / "clean"
config.RESULTS_DIR, config.LOG_DIR = SCR / "results", SCR / "logs"
config.BLOCKWORKS_UPDATE_MANIFEST = SCR / "blockworks_update_requests.csv"
import api_helper  # noqa: E402
api_helper.LOG_FILE = SCR / "logs" / "api_calls.csv"
import pull_blockworks_history as pull  # noqa: E402
pull.LISTINGS_FILE = ROOT / "data" / "clean" / "coinbase_listings.csv"  # read only
import pull_blockworks_update as update  # noqa: E402
import build_clean_tables  # noqa: E402

before = {f: pd.read_csv(SCR / "clean" / f) for f in ["marketcap_daily.csv", "prices_daily.csv"]}
assert before["marketcap_daily.csv"]["date"].max() == config.BACKTEST_END

# ---- 2. plan ----
THROUGH = date(2026, 11, 10)
ids = update.candidate_ids(api_helper.ApiClient("blockworks", max_calls=0, dry_run=True))
plans = {m: update.plan_requests(m, ids[m], THROUGH, SCR / "clean")[0] for m in config.UPDATE_MODELS}
for m, reqs in plans.items():
    assert reqs, f"{m}: nothing planned"
    for p in reqs:
        n = len(p["series"].split(","))
        assert n <= config.BLOCKWORKS_BATCH_SIZE
        assert p["start"] == "2026-11-01" and p["end"] == "2026-11-11"  # end exclusive
        assert n * 10 <= config.BLOCKWORKS_MAX_POINTS
    covered = sum(len(p["series"].split(",")) for p in reqs)
    assert covered == len(ids[m]), (m, covered, len(ids[m]))  # every alive coin, once
    print(f"{m}: {len(reqs)} requests planned for {covered} coins")

# ---- 3. pretend the real update ran ----
SCHEMAS = {"asset-marketcap": ["time", "circulating-marketcap", "circulating-marketcap-dominance",
                               "fully-diluted-marketcap"],
           "asset-price": ["time", "open", "high", "low", "close", "volume"]}
writer = api_helper.ApiClient(source="blockworks", max_calls=0, dry_run=True)
# One extra fake day BEFORE the start (2026-10-31) in every response: the build must ignore it,
# because the history pull already owns that day
for m, reqs in plans.items():
    url = f"{pull.BASE}/timeseries/{m}/1d"
    for p in reqs:
        series = []
        for aid in p["series"].split(","):
            pts, d = [], date(2026, 10, 31)
            while d < date.fromisoformat(p["end"]):
                ts = int(datetime(d.year, d.month, d.day, tzinfo=timezone.utc).timestamp())
                vals = [5e6, 0.1, 6e6] if m == "asset-marketcap" else [5.0, 5.1, 4.9, 5.0, 1e5]
                pts.append([ts] + vals)
                d += timedelta(days=1)
            series.append({"key": aid, "entity": {"symbol": aid}, "points": pts})
        body = {"error": None, "data": {"point_schema": [{"field": f} for f in SCHEMAS[m]],
                                        "series": series}}
        writer._cache_path("GET", url, p, None).write_text(json.dumps(body))
        update.record(m, p)
        update.record(m, p)  # recording twice must not duplicate the manifest row
man = pd.read_csv(config.BLOCKWORKS_UPDATE_MANIFEST)
assert len(man) == sum(len(r) for r in plans.values()) and not man.duplicated().any()

# ---- 4. rebuild ----
build_clean_tables.main()
for f in before:
    after = pd.read_csv(SCR / "clean" / f)
    old_part = after[after["date"] <= config.BACKTEST_END].reset_index(drop=True)
    pd.testing.assert_frame_equal(old_part, before[f].reset_index(drop=True))  # history unchanged
    new = after[after["date"] > config.BACKTEST_END]
    assert sorted(new["date"].unique()) == [f"2026-11-{d:02d}" for d in range(1, 11)], f
    assert not after.duplicated(["asset_id", "date"]).any()
    print(f"{f}: history rows unchanged, {len(new)} new rows for 2026-11-01..2026-11-10")

# ---- 5. nothing left ----
for m in config.UPDATE_MODELS:
    assert update.plan_requests(m, ids[m], THROUGH, SCR / "clean")[0] == []
later = update.plan_requests("asset-price", ids["asset-price"], date(2026, 11, 20), SCR / "clean")[0]
assert later and all(p["start"] == "2026-11-11" for p in later)  # continues after the last cached day
print("DATA UPDATE TEST PASSED")
