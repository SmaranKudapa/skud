"""GitHub's own clock is unreliable: scheduled runs can be hours late or never start. So it is asked every hour, and this says whether a
planned run is still owed. Standard library only.   python -m skud.due   writes go=yes or go=no for the workflow."""
import json
import os
from datetime import datetime, timedelta, timezone

from .store import ROOT

HOURS = [1, 7, 13, 22]            # UTC. 22:17 is after the US close all year. The dashboard lists the same hours
MINUTE = 17
AWAKE = timedelta(minutes=45)     # a computer that hasn't been heard of for this long is asleep or off
PATIENCE = timedelta(minutes=90)  # how late a run may be before GitHub does it although a computer is on
AGAIN = timedelta(hours=2)        # after a run that broke, how long until the next try


def owed(last, now, broke=False):
    """True if a planned time has passed since the last run started, or if that run broke a while ago."""
    if broke and last and now - last >= AGAIN:
        return True
    return last is None or planned(now) > last


def planned(now):
    """The last planned time that has passed."""
    return max(p for d in (0, 1) for h in HOURS if (p := (now - timedelta(days=d)).replace(hour=h, minute=MINUTE, second=0, microsecond=0)) <= now)


def at_home(now):
    """True if a computer is doing the runs (see pc/), so GitHub needn't. It says so every 20 minutes, and says goodbye when it is paused. If a run is
    still owed long after its time and the computer isn't in the middle of it, something is wrong there and GitHub does it after all."""
    f = ROOT / "site" / "pc.json"
    d = json.loads(f.read_text()) if f.exists() else {}
    here = bool(d.get("on") and d.get("ready")) and now - datetime.fromisoformat(d["at"].replace("Z", "+00:00")) < AWAKE
    return here and (bool(d.get("running")) or now - planned(now) < PATIENCE)


def go(event, last, now, broke, computer):
    """Whether to run the agents now. Started by hand: always. By the clock or by new code: only if a run is owed, because every run tests
    another 200 ideas, and that makes the luck bar stricter for all."""
    return event == "workflow_dispatch" or (owed(last, now, broke) and (computer or not at_home(now)))


if __name__ == "__main__":
    f = ROOT / "data" / "state.json"
    agents = json.loads(f.read_text())["agents"] if f.exists() else {}
    scout = agents.get("scout", {})
    since = scout.get("at") or scout.get("since")
    last = datetime.fromisoformat(since.replace("Z", "+00:00")) if since else None
    event = "schedule" if os.environ.get("TIMER") == "true" else os.environ.get("GITHUB_EVENT_NAME")      # an outside timer starts it by hand, but means the clock
    yes = go(event, last, datetime.now(timezone.utc), any(a.get("state") == "stopped" for a in agents.values()), bool(os.environ.get("SKUD_PC")))
    print("last run", since, "-> run now" if yes else "-> nothing owed, or the computer does it")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as out:
            out.write(f"go={'yes' if yes else 'no'}\n")
