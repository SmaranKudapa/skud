"""GitHub's own clock is unreliable: scheduled runs can be hours late or never start. So it is asked every hour, and this says whether a
planned run is still owed. Standard library only.   python -m skud.due   writes go=yes or go=no for the workflow."""
import json
import os
from datetime import datetime, timedelta, timezone

from .store import ROOT

HOURS = [1, 7, 13, 22]            # UTC. 22:17 is after the US close all year. The dashboard lists the same hours
MINUTE = 17


AGAIN = timedelta(hours=2)        # after a run that broke, how long until the next try


def owed(last, now, broke=False):
    """True if a planned time has passed since the last run started, or if that run broke a while ago."""
    if broke and last and now - last >= AGAIN:
        return True
    plan = [(now - timedelta(days=d)).replace(hour=h, minute=MINUTE, second=0, microsecond=0) for d in (0, 1) for h in HOURS]
    return last is None or max(p for p in plan if p <= now) > last


if __name__ == "__main__":
    f = ROOT / "data" / "state.json"
    scout = json.loads(f.read_text())["agents"].get("scout", {}) if f.exists() else {}
    since = scout.get("at") or scout.get("since")
    broke = f.exists() and any(a.get("state") == "stopped" for a in json.loads(f.read_text())["agents"].values())
    last = datetime.fromisoformat(since.replace("Z", "+00:00")) if since else None
    go = os.environ.get("GITHUB_EVENT_NAME") != "schedule" or owed(last, datetime.now(timezone.utc), broke)
    print("last run", since, "-> run now" if go else "-> nothing owed")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as out:
            out.write(f"go={'yes' if go else 'no'}\n")
