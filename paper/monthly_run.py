"""One command for the monthly PAPER rebalance. Places no orders and makes no Coinbase calls.

It chains the three scripts that already exist:
  1. data\\pull_blockworks_update.py   fetch the days since the last pull (the only step with API calls)
  2. data\\build_clean_tables.py       rebuild the clean CSVs from the cache (no API calls)
  3. paper\\run_rebalance.py --log     score, pick, weight and log the intended PAPER trades

Usage:
  .\\.venv\\Scripts\\python.exe paper\\monthly_run.py           dry run: shows the planned call count, pulls nothing
  .\\.venv\\Scripts\\python.exe paper\\monthly_run.py --real    makes the real Blockworks calls, then logs the month

Safety:
- Without --real it never hits Blockworks. If the plan is 0 calls it carries on, because nothing needs pulling.
- It stops if the planned calls exceed config.AUTO_REBALANCE_MAX_CALLS or would pass the monthly budget.
- A month that is already logged is left alone, so running it twice is harmless.
- If a step fails, later steps do not run. Rerunning is safe: finished calls are cached and not repeated.
"""

import argparse
import csv
import re
import subprocess
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent  # project root, so the script works from any folder
sys.path.insert(0, str(ROOT))
import config  # noqa: E402  (import after the path fix above)


def run_step(script, *args, capture=False):
    """Run one of the project's scripts with the same Python. Returns its printed text if capture=True."""
    cmd = [sys.executable, str(ROOT / script), *args]
    print(f"\n>>> {script} {' '.join(args)}", flush=True)
    done = subprocess.run(cmd, cwd=ROOT, text=True, capture_output=capture)
    if capture:
        print(done.stdout, end="")
        print(done.stderr, end="", file=sys.stderr)
    if done.returncode != 0:  # stop the chain: never rebalance on half-updated data
        sys.exit(f"MONTHLY RUN FAILED at {script} (exit code {done.returncode}). Nothing after it ran.")
    return done.stdout if capture else ""


def blockworks_calls_this_month():
    """Count successful (HTTP 200) Blockworks requests logged this UTC month."""
    log_file = config.LOG_DIR / "api_calls.csv"
    if not log_file.exists():
        return 0
    month = datetime.now(timezone.utc).strftime("%Y-%m")  # e.g. "2026-12"
    with open(log_file, newline="", encoding="utf-8") as f:
        return sum(1 for row in csv.DictReader(f)
                   if row["source"] == "blockworks" and row["status"] == "200"
                   and row["time_utc"].startswith(month))


def main():
    today = datetime.now(timezone.utc).date()
    first = today.replace(day=config.REBALANCE_DAY)  # this month's rebalance day
    p = argparse.ArgumentParser(description="Monthly PAPER rebalance in one command. Places no orders.")
    p.add_argument("--date", default=first.isoformat(), help="rebalance date (default: the 1st of this UTC month)")
    p.add_argument("--real", action="store_true", help="allow the real Blockworks calls")
    p.add_argument("--results-dir", type=Path, default=config.RESULTS_DIR, help="for testing only")
    p.add_argument("--paper-dir", type=Path, default=config.PAPER_DIR, help="for testing only")
    args = p.parse_args()
    day = date.fromisoformat(args.date)
    prior = day - timedelta(days=1)  # the decision uses this day's close (UTC)

    if today < day:  # the prior day has not closed yet, so its prices are not final
        sys.exit(f"MONTHLY RUN STOPPED: too early. {prior} (UTC) has not closed yet.")

    # Already logged? Then there is nothing to do this month.
    log_file = args.paper_dir / "rebalance_log.csv"
    if log_file.exists():
        with open(log_file, newline="", encoding="utf-8") as f:
            if any(row["rebalance_date"] == args.date for row in csv.DictReader(f)):
                print(f"MONTHLY RUN: {args.date} is already logged. Nothing to do.")
                return

    # ---- step 1: plan the data update (dry run, no network), then decide whether to pull ----
    out = run_step("data/pull_blockworks_update.py", "--through", prior.isoformat(), capture=True)
    planned = int(re.search(r"Planned Blockworks calls: (\d+)", out).group(1))  # read the count the script printed
    used = blockworks_calls_this_month()
    print(f"Planned calls: {planned} | used this month: {used} | "
          f"monthly limit: {config.BLOCKWORKS_MONTHLY_REQUEST_LIMIT}")
    if planned > 0:
        if planned > config.AUTO_REBALANCE_MAX_CALLS:
            sys.exit(f"MONTHLY RUN STOPPED: {planned} planned calls is over the cap of "
                     f"{config.AUTO_REBALANCE_MAX_CALLS} (AUTO_REBALANCE_MAX_CALLS in config.py).")
        if used + planned > config.BLOCKWORKS_MONTHLY_REQUEST_LIMIT:
            sys.exit("MONTHLY RUN STOPPED: this pull would pass the monthly Blockworks budget.")
        if not args.real:
            sys.exit(f"MONTHLY RUN STOPPED: dry run only. {planned} Blockworks calls are needed. "
                     f"Run again with --real to make them.")
        hours = planned / config.BLOCKWORKS_CALLS_PER_HOUR
        print(f"Pulling for real. At {config.BLOCKWORKS_CALLS_PER_HOUR} calls an hour this takes about {hours:.1f} hours.")
        run_step("data/pull_blockworks_update.py", "--through", prior.isoformat(), "--real")

    # ---- step 2: rebuild the clean tables from the cache (no API calls) ----
    run_step("data/build_clean_tables.py")

    # ---- step 3: log the paper rebalance (intended trades only, no orders) ----
    run_step("paper/run_rebalance.py", "--date", args.date, "--log",
             "--results-dir", str(args.results_dir), "--paper-dir", str(args.paper_dir))
    print(f"\nMONTHLY RUN OK: {args.date} logged as PAPER. No orders were placed.")


if __name__ == "__main__":
    main()
