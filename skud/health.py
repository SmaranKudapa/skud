"""Asks GitHub how Skud's own runs went, for the Health tab. Uses the token every GitHub run is given; it can only read this repo."""
import json
import math
import os
import urllib.request
from datetime import datetime, timezone

from .store import ROOT, now

FREE_MINUTES = 2000        # a month, on GitHub's free plan for private repos. Public ones have no limit


def _ask(path):
    q = urllib.request.Request(f"https://api.github.com/repos/{os.environ['GITHUB_REPOSITORY']}/{path}".rstrip("/"),
                               headers={"Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(q, timeout=30) as f:
        return json.load(f)


def summarise(runs, step_of):
    t = lambda s: datetime.fromisoformat(s.replace("Z", "+00:00"))
    out, minutes, month = [], 0, datetime.now(timezone.utc).strftime("%Y-%m")
    for r in runs:
        if r["status"] != "completed":
            continue
        took = max(1, (t(r["updated_at"]) - t(r["run_started_at"])).total_seconds())
        if r["run_started_at"].startswith(month):
            minutes += math.ceil(took / 60)                   # GitHub rounds every job up to a minute
        # Left out of the list: runs replaced by a newer one, and tryouts on other branches. Their minutes count all the same.
        if len(out) < 30 and r["conclusion"] not in ("cancelled", "skipped") and r.get("head_branch", "main") == "main":
            ok = r["conclusion"] == "success" or (r["name"] == "lives" and r["conclusion"] == "cancelled")         # one that waited in line and wasn't needed
            if ok and r["name"] in ("live", "lives"):         # many a day, and they would push everything else off the list
                continue
            out.append({"what": r["name"], "at": r["run_started_at"], "ok": ok, "secs": round(took), "step": None if ok else step_of(r["id"]), "url": r["html_url"]})
    return {"runs": out, "minutes": minutes, "free": FREE_MINUTES}


def main():
    month, runs = datetime.now(timezone.utc).strftime("%Y-%m-01"), []
    for page in range(1, 11):
        got = _ask(f"actions/runs?per_page=100&page={page}&created=>={month}")["workflow_runs"]
        runs += got
        if len(got) < 100:
            break

    def step_of(i):
        return next((s["name"] for j in _ask(f"actions/runs/{i}/jobs")["jobs"] for s in j["steps"] if s["conclusion"] == "failure"), "unknown")
    size = sum(f.stat().st_size for d in ("data", "site") for f in (ROOT / d).glob("*"))
    (ROOT / "data" / "health.json").write_text(json.dumps({**summarise(runs, step_of), "free": None if not _ask("")["private"] else FREE_MINUTES, "bytes": size, "at": now()}))


if __name__ == "__main__":
    main()
