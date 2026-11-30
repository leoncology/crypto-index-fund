"""Offline test for data/build_clean_tables.py and data/quality_checks.py.

Builds a FAKE Blockworks cache in <system temp>/crypto_trader_tests/fake, with planted faults
(a gap, a zero price, a crash, a market-cap mismatch), then runs the build and the checks there.
It points config's folders and the API log at that temp folder, so it never writes to the real
data/, results/ or logs/. It only READS data/clean/coinbase_listings.csv and the cached
asset-list files in data/raw/. No API calls (the client cap is 0).

Run:
    .\\.venv\\Scripts\\python.exe tests\\fake_cache_test.py
"""
import json, shutil, sys, tempfile
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent  # project root
SCR = Path(tempfile.gettempdir()) / "crypto_trader_tests" / "fake"  # outside the project
sys.path.insert(0, str(ROOT)); sys.path.insert(0, str(ROOT / "data"))
import config
shutil.rmtree(SCR, ignore_errors=True)
for d in ["raw", "clean", "results", "logs"]:
    (SCR / d).mkdir(parents=True)
config.RAW_CACHE_DIR, config.CLEAN_DATA_DIR = SCR / "raw", SCR / "clean"
config.RESULTS_DIR, config.LOG_DIR = SCR / "results", SCR / "logs"
# Task 9: the build also reads the update-request list; point it at the temp folder (none there)
config.BLOCKWORKS_UPDATE_MANIFEST = SCR / "blockworks_update_requests.csv"
import api_helper
api_helper.LOG_FILE = SCR / "logs" / "api_calls.csv"
import pull_blockworks_history as pull
pull.LISTINGS_FILE = ROOT / "data" / "clean" / "coinbase_listings.csv"
pull.CANDIDATES_FILE = SCR / "clean" / "blockworks_candidates.csv"
# Copy the real cached coverage-test asset file (LUNC/FTT)
for f in (ROOT / "data" / "raw").glob("blockworks__query_tabular_assets__*.json"):
    shutil.copy(f, SCR / "raw" / f.name)

writer = api_helper.ApiClient(source="blockworks", max_calls=0, dry_run=True)
def put(url, params, obj):
    writer._cache_path("GET", url, params, None).write_text(json.dumps(obj))

cb = pd.read_csv(pull.LISTINGS_FILE)
syms = list(cb["base_currency_id"].head(250)) + [f"ZZ{i}" for i in range(150)]
syms[5] = syms[3]  # duplicate ticker
rows = [{"assetID": f"id{i}", "name": s, "slug": s.lower(), "symbol": s,
         "isStablecoin": s in ("USDT", "USDC", "DAI"), "isWrappedAsset": i == 7,
         "circulatingMarketcap": 1e9 / (i + 1), "circulatingMarketcapRank": i + 1}
        for i, s in enumerate(syms)]
put(f"{pull.BASE}/tabular/assets", pull.top_list_params(), {"error": None, "data": rows})

cand = pull.build_candidates({"data": rows},
                             api_helper.ApiClient("blockworks", 0, True).get(
                                 f"{pull.BASE}/tabular/assets", params=pull.cached_test_params()),
                             set(cb["base_currency_id"].str.upper()))
schemas = {
    "asset-marketcap": ["time", "circulating-marketcap", "circulating-marketcap-dominance", "fully-diluted-marketcap"],
    "asset-price": ["time", "open", "high", "low", "close", "volume"],
    "asset-supply": ["time", "circulating-supply", "total-supply"],
}
def price(aid, d):  # deterministic fake price
    h = int(aid[2:]) if aid[2:].isdigit() else 999
    return (h + 1) * (1 + 0.001 * (d - date(2019, 7, 1)).days)
def make(model, params):
    s, e = date.fromisoformat(params["start"]), date.fromisoformat(params["end"])
    series = []
    for aid in params["series"].split(","):
        pts, d = [], s
        start_d = date(2019, 7, 1) if aid != "id3" else date(2021, 1, 1)  # one late starter
        while d < e:
            if d >= start_d and not (aid == "id1" and d == date(2022, 3, 3)):  # one gap
                ts = int(datetime(d.year, d.month, d.day, tzinfo=timezone.utc).timestamp())
                p = price(aid, d)
                if aid == "id2" and d == date(2023, 5, 5): p = 0.0  # zero price
                if aid == "id4" and d == date(2022, 5, 10): p = p * 0.1  # crash
                supply = 1e6
                mc = p * supply * (1.2 if aid == "id6" else 1.0)  # mismatch
                vals = {"asset-marketcap": [mc, 1.0, mc * 2],
                        "asset-price": [p, p, p, p, 1e5],
                        "asset-supply": [supply, supply * 2]}[model]
                pts.append([ts] + vals)
            d += timedelta(days=1)
        series.append({"key": aid, "entity": {"symbol": aid}, "points": pts})
    return {"error": None, "data": {"point_schema": [{"field": f} for f in schemas[model]],
                                    "series": series}}
mcap_ids = cand["assetID"].tolist()
px_ids = cand.loc[cand["in_price_pull"], "assetID"].tolist()
for model, ids in [("asset-marketcap", mcap_ids), ("asset-price", px_ids), ("asset-supply", px_ids)]:
    for params in pull.full_history_params(ids):
        put(f"{pull.BASE}/timeseries/{model}/1d", params, make(model, params))

import build_clean_tables, quality_checks
quality_checks.REPORT = SCR / "results" / "data_quality_report.md"
build_clean_tables.main()
quality_checks.main()

# ---- Planted faults must be found ----
clean = SCR / "clean"
a = pd.read_csv(clean / "assets.csv")
assert len(a) == 402 and a["asset_id"].is_unique             # 400 + LUNC + FTT, asset ID is the key
px = pd.read_csv(clean / "prices_daily.csv")
assert (px["close"] == 0).sum() == 1                          # zero price kept, reported
assert not ((px["asset_id"] == "id1") & (px["date"] == "2022-03-03")).any()  # the gap
report = (SCR / "results" / "data_quality_report.md").read_text(encoding="utf-8")
assert "| id6 |" in report and "| id4 |" in report             # mismatch and crash flagged
print("ALL FAKE-CACHE TESTS PASSED")
