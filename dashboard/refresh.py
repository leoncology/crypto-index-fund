"""The "Refresh data" flow: plan with a dry run, then (only after Leon confirms in the app) start the
real pull in the background.

Safety:
  - plan_refresh() runs data/pull_blockworks_update.py WITHOUT --real. That is the script's dry run:
    it makes no Blockworks request (it writes "dry_run" rows to logs/api_calls.csv, as it always does).
  - start_real_refresh() is only called from the "Pull N calls" button in the confirmation dialog,
    and refuses unless config.DRY_RUN is False and the plan fits MAX_API_CALLS and the monthly budget.
  - Nothing here reads, prints or stores an API key; the update script loads it from .env itself.
  - No orders, no trading code, no Coinbase calls.
"""

import json
import math
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import config  # noqa: E402

PYTHON = sys.executable                             # the .venv python that runs the app
UPDATE_SCRIPT = ROOT / "data" / "pull_blockworks_update.py"
JOB_SCRIPT = ROOT / "dashboard" / "refresh_job.py"

# Plain-English names for the groups in the dialog
GROUP_NAMES = {"asset-marketcap": "Daily market caps (alive coins)",
               "asset-price": "Daily prices and volume (alive coins)",
               "asset-supply": "Circulating supply"}

# "asset-price: 145 coins, 140 alive, 5 skipped as dead feeds | 15 requests"
_GROUP_RE = re.compile(r"^(asset-[a-z]+): .*\| (\d+) requests\s*$", re.M)
_TOTAL_RE = re.compile(r"Planned Blockworks calls: (\d+)")
_WINDOW_RE = re.compile(r"through (\d{4}-\d{2}-\d{2}) \(inclusive\)")


def parse_dry_run(text):
    """Turn the update script's printed plan into {groups: [(name, n)], total, through}.
    Raises ValueError when the text does not contain a total (the script failed)."""
    total = _TOTAL_RE.search(text)
    if not total:
        raise ValueError("the dry run did not print a planned call count")
    groups = [(GROUP_NAMES.get(m, m), int(n)) for m, n in _GROUP_RE.findall(text)]
    through = _WINDOW_RE.search(text)
    return {"groups": groups, "total": int(total.group(1)),
            "through": through.group(1) if through else None}


def hours_needed(calls):
    """Estimated hours at the account's ~25 history calls per hour."""
    return calls / config.BLOCKWORKS_CALLS_PER_HOUR


def plan_refresh():
    """Run the update script's DRY RUN and return the parsed plan (see parse_dry_run).
    No --real flag is ever passed here, so no Blockworks request can be made."""
    proc = subprocess.run([PYTHON, str(UPDATE_SCRIPT)], cwd=ROOT, capture_output=True, text=True,
                          timeout=config.DASHBOARD_DRY_RUN_TIMEOUT_SECONDS)
    if proc.returncode != 0:
        # Show only the last line of the error (a SystemExit message or exception name)
        last = (proc.stderr or proc.stdout).strip().splitlines()[-1:] or ["unknown error"]
        raise RuntimeError(f"dry run failed: {last[0]}")
    return parse_dry_run(proc.stdout)


def blockers(total, used):
    """Reasons the real pull must stay disabled (empty list = allowed). Spec 06: respect DRY_RUN
    and MAX_API_CALLS from config.py, and never go over the monthly budget."""
    out = []
    remaining = config.BLOCKWORKS_MONTHLY_REQUEST_LIMIT - used
    if total == 0:
        out.append("Nothing to pull: the cache already reaches yesterday.")
    if total > remaining:
        out.append(f"This pull needs {total} requests but only {max(remaining, 0)} are left this month. "
                   "Refresh is blocked until the budget resets on the 1st.")
    if total > config.MAX_API_CALLS:
        out.append(f"{total} calls is more than MAX_API_CALLS = {config.MAX_API_CALLS} in config.py.")
    if config.DRY_RUN:
        out.append("DRY_RUN is True in config.py, so real pulls are switched off.")
    return out


# ------------------------------------------------------------------ background job
def read_status():
    """The status file the background job writes, or None if no refresh was ever started here."""
    f = Path(config.DASHBOARD_REFRESH_STATUS_FILE)
    if not f.exists():
        return None
    try:
        return json.loads(f.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def is_running():
    s = read_status()
    return bool(s and s.get("state") == "running")


def start_real_refresh(plan, used, rebalance_date):
    """Start the REAL pull in a background process. Only the dialog's confirm button calls this.
    Refuses (raises) if any blocker applies, so a bug in the page cannot bypass the checks."""
    problems = blockers(plan["total"], used)
    if problems:
        raise RuntimeError(" ".join(problems))
    if is_running():
        raise RuntimeError("a refresh is already running")
    args = [PYTHON, str(JOB_SCRIPT), "--real", "--calls", str(plan["total"]),
            "--rebalance-date", rebalance_date.isoformat()]
    if plan.get("through"):
        args += ["--through", plan["through"]]   # pull exactly the window that was confirmed
    log = open(config.DASHBOARD_REFRESH_LOG_FILE, "w", encoding="utf-8")  # the job's printed output
    # Run detached from the page: the pull can take hours at ~25 calls an hour
    flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    subprocess.Popen(args, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, creationflags=flags)


def stale(last, now=None):
    """True when the last refresh is older than DASHBOARD_STALE_HOURS (or there was none)."""
    if last is None:
        return False   # "Never" is shown instead
    now = now or datetime.now(timezone.utc)
    return (now - last).total_seconds() > config.DASHBOARD_STALE_HOURS * 3600


def hourly_blocks(calls):
    """Number of hourly blocks of ~25 calls the pull needs (the limit resets on the hour)."""
    return math.ceil(hours_needed(calls))
