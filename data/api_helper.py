"""Shared API helper: cached GET/POST with dry-run, call cap, 429 backoff and logging.

Usage:
    client = ApiClient(source="coinbase", max_calls=5)
    data = client.get("https://api.coinbase.com/api/v3/brokerage/time")
    client.summary()

Safety rules built in:
- Headers (where API keys live) are NEVER printed, logged, or used in cache file names.
- A cached response means no network call at all.
"""

import csv
import hashlib
import json
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

import requests

# Let this file find config.py in the project root, even when run directly
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import config  # noqa: E402  (import after the path fix above)

LOG_FILE = config.LOG_DIR / "api_calls.csv"
MAX_RETRIES = 3  # retries after an HTTP 429 "too many requests"


class ApiClient:
    def __init__(self, source, max_calls=None, dry_run=None, sleep_seconds=None):
        self.source = source  # label like "coinbase", used in logs and cache names
        # Fall back to config.py values when the caller doesn't override them
        self.max_calls = config.MAX_API_CALLS if max_calls is None else max_calls
        self.dry_run = config.DRY_RUN if dry_run is None else dry_run
        self.sleep_seconds = config.SLEEP_SECONDS if sleep_seconds is None else sleep_seconds
        self.calls_made = 0    # real (or planned, in dry run) network calls
        self.cache_hits = 0    # requests answered from disk
        config.RAW_CACHE_DIR.mkdir(parents=True, exist_ok=True)
        config.LOG_DIR.mkdir(parents=True, exist_ok=True)

    # ---------- public methods ----------
    def get(self, url, params=None, headers=None):
        return self._request("GET", url, params=params, body=None, headers=headers)

    def post(self, url, body=None, headers=None):
        return self._request("POST", url, params=None, body=body, headers=headers)

    def summary(self):
        mode = "DRY RUN (planned)" if self.dry_run else "real"
        print(f"[{self.source}] {mode} calls: {self.calls_made} | cache hits: {self.cache_hits}")

    # ---------- internals ----------
    def _cache_path(self, method, url, params, body):
        # Build a stable text key from method + url + params + body (sorted so order doesn't matter).
        # Headers are deliberately left out so keys never touch the file system.
        key_text = json.dumps(
            {"m": method, "u": url, "p": params or {}, "b": body or {}}, sort_keys=True
        )
        short_hash = hashlib.sha256(key_text.encode()).hexdigest()[:16]
        # Readable prefix from the URL path, e.g. "api_v3_brokerage_time"
        path_slug = urlparse(url).path.strip("/").replace("/", "_")[:60] or "root"
        return config.RAW_CACHE_DIR / f"{self.source}__{path_slug}__{short_hash}.json"

    def _log(self, endpoint, status):
        is_new = not LOG_FILE.exists()  # write a header row only for a brand-new file
        with open(LOG_FILE, "a", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            if is_new:
                writer.writerow(["time_utc", "source", "endpoint", "cached", "status"])
            writer.writerow([
                datetime.now(timezone.utc).isoformat(timespec="seconds"),
                self.source,
                endpoint,
                status == "cached",  # True/False column the spec asks for
                status,              # cached / dry_run / http status code
            ])

    def _request(self, method, url, params, body, headers):
        endpoint = urlparse(url).path  # log the path only, never query strings or headers
        cache_file = self._cache_path(method, url, params, body)

        # 1) Cache hit: read from disk, no network call
        if cache_file.exists():
            self.cache_hits += 1
            self._log(endpoint, "cached")
            return json.loads(cache_file.read_text(encoding="utf-8"))

        # 2) Call cap: stop before going over budget
        if self.calls_made >= self.max_calls:
            self.summary()
            raise RuntimeError(f"[{self.source}] MAX_API_CALLS={self.max_calls} reached. Stopping.")
        self.calls_made += 1

        # 3) Dry run: describe the call, don't make it
        if self.dry_run:
            print(f"[DRY RUN #{self.calls_made}/{self.max_calls}] {method} {url} "
                  f"params={params} body={body}")
            self._log(endpoint, "dry_run")
            return None

        # 4) Real call, with backoff on HTTP 429
        for attempt in range(MAX_RETRIES + 1):
            time.sleep(self.sleep_seconds)  # polite pause before every call
            resp = requests.request(method, url, params=params, json=body,
                                    headers=headers, timeout=30)
            if resp.status_code != 429:
                break
            if attempt == MAX_RETRIES:
                self._log(endpoint, "429")
                raise RuntimeError(f"[{self.source}] Still rate-limited after {MAX_RETRIES} retries.")
            # Wait what the server asks (Retry-After header), else 2, 4, 8 seconds
            try:
                wait = float(resp.headers.get("Retry-After", 2 ** (attempt + 1)))
            except ValueError:  # Retry-After can be a date string; fall back to doubling
                wait = 2 ** (attempt + 1)
            print(f"[{self.source}] HTTP 429, waiting {wait:.0f}s (retry {attempt + 1}/{MAX_RETRIES})")
            time.sleep(wait)  # actually wait; without this line the retries fired one second apart

        self._log(endpoint, str(resp.status_code))
        if not resp.ok:
            # Show status and a short body snippet only; never the request headers
            raise RuntimeError(f"[{self.source}] HTTP {resp.status_code} on {endpoint}: {resp.text[:200]}")

        data = resp.json()
        # Only successful responses get cached, so errors are retried next run
        cache_file.write_text(json.dumps(data), encoding="utf-8")
        return data


if __name__ == "__main__":
    # Self-test in DRY RUN: Coinbase's public server-time endpoint (no key needed)
    client = ApiClient(source="coinbase_test", max_calls=2, dry_run=True)
    client.get("https://api.coinbase.com/api/v3/brokerage/time")
    client.get("https://api.coinbase.com/api/v3/brokerage/time", params={"demo": 1})
    try:
        client.get("https://api.coinbase.com/api/v3/brokerage/time", params={"demo": 2})
    except RuntimeError as e:
        print("Cap works:", e)
    client.summary()
