"""Background job behind the dashboard's "Refresh data" button. The app starts it ONLY after Leon
presses "Pull N calls" in the confirmation dialog. It runs the same scripts as the command line:

  1. data/pull_blockworks_update.py --real --through T   (real Blockworks calls; with --dry-run: no --real)
  2. data/build_clean_tables.py                           (reads the cache only; makes no calls)
  3. paper/run_rebalance.py --date D                      (preview only, never --log; skipped when the
                                                           data does not reach D-1 yet)

It writes its progress to config.DASHBOARD_REFRESH_STATUS_FILE so the app can show it.
No orders, no trading code, no Coinbase calls. It never reads or prints the API key.

Run by hand (testing only; makes NO real calls and skips steps 2-3):
    .\\.venv\\Scripts\\python.exe dashboard\\refresh_job.py --dry-run --calls 0 --rebalance-date 2026-12-01
"""

import argparse
import json
import subprocess
import sys
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import config  # noqa: E402

PY = sys.executable


def write_status(**fields):
    """Overwrite the status file with the given fields plus the time of this update."""
    fields["updated_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    Path(config.DASHBOARD_REFRESH_STATUS_FILE).write_text(json.dumps(fields, indent=1), encoding="utf-8")


def run_step(name, args, status):
    """Run one script; raise with the step name if it fails. Its output goes to this job's log."""
    status.update(step=name)
    write_status(**status)
    print(f"== {name}: {' '.join(args)}", flush=True)
    proc = subprocess.run([PY, *args], cwd=ROOT)
    if proc.returncode != 0:
        raise RuntimeError(f"{name} failed (exit code {proc.returncode}); see {config.DASHBOARD_REFRESH_LOG_FILE}")


def main(argv=None):
    p = argparse.ArgumentParser()
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--real", action="store_true", help="real pull (only from the app's confirm button)")
    mode.add_argument("--dry-run", action="store_true", help="test the job: update script without --real")
    p.add_argument("--calls", type=int, required=True, help="planned call count shown in the dialog")
    p.add_argument("--through", default=None, help="last day to pull, YYYY-MM-DD (default: the script's)")
    p.add_argument("--rebalance-date", required=True, help="next rebalance date for the paper preview")
    a = p.parse_args(argv)

    status = {"state": "running", "real": a.real, "calls": a.calls, "through": a.through,
              "started_utc": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    try:
        pull = ["data/pull_blockworks_update.py"] + (["--real"] if a.real else [])
        if a.through:
            pull += ["--through", a.through]
        run_step("Pulling Blockworks data", pull, status)
        if a.real:
            run_step("Rebuilding clean tables", ["data/build_clean_tables.py"], status)
            d = date.fromisoformat(a.rebalance_date)
            # The paper preview needs data up to the day before the rebalance (point-in-time rule)
            if a.through and date.fromisoformat(a.through) >= d - timedelta(days=1):
                run_step("Scoring the next rebalance (preview only)",
                         ["paper/run_rebalance.py", "--date", d.isoformat()], status)
            else:
                print(f"Preview for {d} skipped: data does not reach {d - timedelta(days=1)} yet.")
        status.update(state="success", step="done")
    except Exception as e:  # any failure: record it; the old data stays in place
        status.update(state="error", message=str(e))
    status["finished_utc"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    write_status(**status)
    return 0 if status["state"] == "success" else 1


if __name__ == "__main__":
    sys.exit(main())
