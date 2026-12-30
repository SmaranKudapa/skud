"""Is this all that a round of research may change? Looks at what is staged against HEAD, before anything a researcher wrote is run or pushed. Standard library only.

A researcher reads the open web, so its work is treated as if a stranger had sent it: only the files that a round needs, no scripts, no links, nothing that judges the results."""
import re
import subprocess
import sys
from pathlib import Path

NOTES = {"lab/families.json", "lab/queue.txt", "lab/queue-stocks.txt", "lab/ideas.md", "lab/ideas-stocks.md", "lab/competitions.md", "lab/mill.txt", "lab/fundmill.txt", "lab/askmill.txt", "lab/gamemill.txt", "lab/pickmill.txt", "lab/oddsmill.txt", "lab/centurymill.txt", "lab/signalmill.txt", "lab/places.md", "tests/test_lab.py"}


def wrong(rows, waiting):
    """rows: (old mode, new mode, what happened, path). waiting: ideas in line that have no result yet."""
    out = []
    for old, new, did, path in rows:
        m = re.fullmatch(r"lab/([a-z][a-z0-9_]{1,40})\.py", path)
        if new != "100644" or did not in ("A", "M"):
            out.append(f"{path}: only plain files may be added or changed")
        elif not (path in NOTES and did == "M" or m and (did == "A" or m[1] in waiting)):
            out.append(f"{path}: not a file that a round may change")
    return out


def staged():
    raw = subprocess.run(["git", "diff", "--cached", "--raw", "--no-renames", "-z", "HEAD"], check=True, capture_output=True, text=True).stdout.split("\0")
    return [(*[(p := a[1:].split())[i] for i in (0, 1)], p[4], b) for a, b in zip(raw[::2], raw[1::2])]


def waiting(root):
    """Ideas in line without a result. Read from main itself, and nothing of the round is imported: this also runs where the repo can be written to."""
    lines = [x.strip() for f in ("lab/queue.txt", "lab/queue-stocks.txt") for x in subprocess.run(["git", "show", f"HEAD:{f}"], check=True, capture_output=True, text=True, cwd=root).stdout.splitlines()]
    return {x for x in lines if re.fullmatch(r"[a-z][a-z0-9_]*", x) and not (root / "data" / f"lab-{x}.json").exists()}


def main():
    rows = staged()
    bad = wrong(rows, waiting(Path(__file__).resolve().parents[2]))
    size = len(subprocess.run(["git", "diff", "--cached", "HEAD"], check=True, capture_output=True).stdout)
    if size > 400_000:
        bad.append(f"{size} bytes is too much for one round")
    print("\n".join(bad) or f"{len(rows)} files, all fine")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
