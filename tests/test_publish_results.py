"""Offline test for paper/publish_results.py. Uses a throwaway git repository with a local "remote"
in the system temp folder, so nothing is ever sent to GitHub.

    .\\.venv\\Scripts\\python.exe tests\\test_publish_results.py
"""
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from paper import publish_results as pub  # noqa: E402


def git(cwd, *args):
    """Run git in a folder and return what it printed."""
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout


def write(root, name, text):
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def make_repo():
    """A working copy on main with one commit, already pushed to a bare repository next to it."""
    base = Path(tempfile.mkdtemp(prefix="publish_test_"))
    git(base, "init", "--bare", "-b", "main", "remote.git")
    git(base, "clone", "remote.git", "work")
    root = base / "work"
    git(root, "config", "user.name", "Test")
    git(root, "config", "user.email", "test@example.com")
    write(root, ".gitignore", "results/**/universe*.csv\n")
    write(root, "results/trades.csv", "old\n")
    write(root, "config.py", "old\n")
    git(root, "add", "-A")
    git(root, "commit", "-m", "start")
    git(root, "push", "-u", "origin", "main")
    return root, base / "remote.git"


def change(root):
    """What a month looks like: new results, a new preview's universe file, and an unrelated edit."""
    write(root, "results/trades.csv", "new\n")
    write(root, "results/paper/universe_2026-11-01.csv", "vendor\n")
    write(root, "results/paper/universe_2026-12-01.csv", "vendor\n")
    write(root, "config.py", "edited by hand\n")


def stops(root, push=True):
    """True when the script refuses to go on."""
    try:
        pub.publish(root, push=push)
    except pub.Stop:
        return True
    return False


def head(repo):
    return git(repo, "rev-parse", "main").strip()


# a dry run changes nothing
root, remote = make_repo()
change(root)
before, status = head(remote), git(root, "status", "--porcelain")
pub.publish(root, push=False)
assert head(remote) == before and head(root) == before and git(root, "status", "--porcelain") == status
print("dry run changes nothing OK")

# --push sends only results/, with the date file and without the vendor data
pub.publish(root, push=True)
sent = git(remote, "show", "--name-only", "--format=", "main").split()
assert sorted(sent) == ["results/paper/preview_date.txt", "results/trades.csv"], sent
assert git(remote, "show", "main:results/paper/preview_date.txt").strip() == "2026-12-01"
assert "config.py" in git(root, "status", "--porcelain")   # the unrelated edit is left alone
print("push sends results and the date only OK")

# running it again does nothing
after = head(remote)
pub.publish(root, push=True)
assert head(remote) == after
print("second run does nothing OK")

# a push that failed earlier is retried
root, remote = make_repo()
change(root)
git(root, "remote", "set-url", "--push", "origin", str(root.parent / "missing.git"))   # only the push fails
assert stops(root) and head(root) != head(remote)   # committed, not sent
git(root, "remote", "set-url", "--push", "origin", str(remote))
pub.publish(root, push=True)
assert head(remote) == head(root)
print("failed push is retried OK")

# it refuses: another branch, files already staged, unrelated unpushed commits, a newer remote
root, remote = make_repo()
change(root)
git(root, "switch", "-c", "other")
assert stops(root) and stops(root, push=False)
git(root, "switch", "main")
git(root, "add", "config.py")
assert stops(root)
git(root, "commit", "-m", "my own work")
assert stops(root)
assert head(remote) != head(root)
print("refuses other branch, staged files, unrelated commits OK")

root, remote = make_repo()
git(root.parent, "clone", "remote.git", "second")
second = root.parent / "second"
git(second, "-c", "user.name=T", "-c", "user.email=t@example.com", "commit", "--allow-empty", "-m", "newer")
git(second, "push")
change(root)
assert stops(root)
print("refuses when GitHub is newer OK")

print("ALL PUBLISH TESTS PASSED")
