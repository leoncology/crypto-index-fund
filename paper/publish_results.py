"""Send this month's results to GitHub, which makes Vercel rebuild the hosted dashboard.

It commits ONLY the results/ folder. Code, config and data/ are never included, and the vendor
market data (universe*.csv) stays ignored by git. It places no orders and makes no data calls.
NOTE: the repository is public, so whatever is pushed can be read by anyone.

Usage:
  .\\.venv\\Scripts\\python.exe paper\\publish_results.py          dry run: lists what would be sent
  .\\.venv\\Scripts\\python.exe paper\\publish_results.py --push   commits and pushes to main

It stops, changing nothing, if the folder is not on main, if files are already staged, if GitHub has
commits this computer does not, or if there are unpushed commits it did not make itself.
"""

import argparse
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent   # project root, so the script works from any folder
BRANCH = "main"                                 # Vercel deploys production from this branch
PREFIX = "Monthly results"                      # start of every commit message this script writes
DATE_FILE = "results/paper/preview_date.txt"    # the preview's date, which git can keep


class Stop(Exception):
    """A reason not to continue, written for the person running the script."""


def git(root, *args):
    """Run one git command and return its output; stop with git's own message if it fails."""
    done = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True)
    if done.returncode != 0:
        raise Stop(f"git {args[0]} failed: {done.stderr.strip()}")
    return done.stdout


def preview_date(root):
    """Date of the newest universe_<date>.csv, or None. Only the file NAME is read."""
    found = [m.group(1) for f in (root / "results" / "paper").glob("universe_*.csv")
             if (m := re.fullmatch(r"universe_(\d{4}-\d{2}-\d{2})\.csv", f.name))]
    return max(found) if found else None   # ISO dates sort correctly as text


def check(root):
    """Refuse unless it is safe to commit and push."""
    branch = git(root, "branch", "--show-current").strip()
    if branch != BRANCH:
        raise Stop(f"this folder is on '{branch}', not '{BRANCH}'.")
    if git(root, "diff", "--cached", "--name-only").strip():
        raise Stop("files are already staged. Commit or unstage them first.")
    git(root, "fetch", "origin", BRANCH)   # only looks; changes no files
    if git(root, "rev-list", f"HEAD..origin/{BRANCH}").strip():
        raise Stop("GitHub has newer commits. Run 'git pull' first.")
    ahead = git(root, "log", "--format=%s", f"origin/{BRANCH}..HEAD").splitlines()
    if any(not message.startswith(PREFIX) for message in ahead):
        raise Stop("there are unpushed commits of your own. Push or remove them first.")
    return bool(ahead)   # True = an earlier run committed but could not push


def publish(root=ROOT, push=False):
    """Commit results/ and push it. Without push=True it only reports."""
    unsent = check(root)
    day = preview_date(root)
    date_path = root / DATE_FILE
    new_date = day and (not date_path.exists() or date_path.read_text(encoding="utf-8").strip() != day)

    # Changed and new files under results/ (git leaves ignored files out by itself)
    changed = [line[3:] for line in git(root, "status", "--porcelain", "-uall", "--", "results").splitlines()]
    if new_date and DATE_FILE not in changed:
        changed.append(DATE_FILE)

    if not changed and not unsent:
        print("Nothing new in results/. Nothing to send.")
        return
    print("Files to send:" if changed else "An earlier commit still needs to be pushed.")
    for name in changed:
        print(f"  {name}")
    if not push:
        print("Dry run: nothing was committed or pushed. Add --push to send.")
        return

    if new_date:
        date_path.parent.mkdir(parents=True, exist_ok=True)
        date_path.write_text(day + "\n", encoding="utf-8")
    # Build the dashboard's data first, so results that would break the site are never sent
    if (root / "dashboard" / "export.py").exists():
        done = subprocess.run([sys.executable, "-m", "dashboard.export"], cwd=root, capture_output=True, text=True)
        if done.returncode != 0:
            raise Stop(f"the dashboard export failed, so nothing was sent:\n{done.stderr.strip()}")
    if changed:
        git(root, "add", "--", "results")
        git(root, "commit", "-m", f"{PREFIX} {date.today().isoformat()}")
    git(root, "push", "origin", BRANCH)
    print("Pushed. Vercel now rebuilds the site; check it in a few minutes.")


def main():
    parser = argparse.ArgumentParser(description="Commit results/ and push, so Vercel redeploys.")
    parser.add_argument("--push", action="store_true", help="really commit and push")
    args = parser.parse_args()
    try:
        publish(ROOT, push=args.push)
    except Stop as reason:
        sys.exit(f"PUBLISH STOPPED: {reason}")


if __name__ == "__main__":
    main()
