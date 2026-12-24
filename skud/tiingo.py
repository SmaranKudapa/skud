"""Prices from before Alpaca's begin, from Tiingo's free plan: 2004 to early 2016, downloaded once and kept in the runner's private cache.

  python -m skud.tiingo     fetch some of what is still missing. Free accounts get 50 requests an hour, so a long list takes a few runs.

The prices are for internal use only, so they are never written to the repo or the dashboard.
"""
import json
import os
import urllib.error

from .alpaca import fetch
from .store import ROOT

FILE = ROOT / "cache" / "history.json"
BATCH, START, END = 45, "2004-01-01", "2016-03-31"


def saved():
    return json.loads(FILE.read_text()) if FILE.exists() else {}


def more(symbols, have, key, get=fetch, batch=BATCH):
    """Adds up to one batch of names. A name with no older history is kept as empty, so it isn't asked for again."""
    out, todo = dict(have), [s for s in symbols if s not in have][:batch]
    for s in todo:
        try:
            rows = get(f"https://api.tiingo.com/tiingo/daily/{s.lower()}/prices?startDate={START}&endDate={END}&columns=date,adjClose",
                       {"Authorization": f"Token {key}"})
        except urllib.error.HTTPError as e:
            if e.code == 404:
                rows = []
            elif e.code == 429:
                print("Tiingo's hourly limit is used up. The rest comes with the next run.")
                break
            else:
                print(f"Tiingo answered {e.code}." + (" The TIINGO_KEY secret looks wrong." if e.code in (401, 403) else ""))
                break
        if not isinstance(rows, list):                       # Tiingo sometimes sends a message where the prices should be
            print("Tiingo sent a message instead of prices. Trying again next run.")
            break
        out[s] = {r["date"][:10]: r["adjClose"] for r in rows if r.get("adjClose")}
    return out


if __name__ == "__main__":
    from .market import WIDE as NAMES
    key, have = (os.environ.get("TIINGO_KEY") or "").strip(), saved()
    left = [s for s in NAMES if s not in have]
    if not key:
        print("No TIINGO_KEY secret, so testing starts in 2016.")
    elif left:
        got = more(NAMES, have, key)
        FILE.parent.mkdir(exist_ok=True)
        FILE.write_text(json.dumps(got, separators=(",", ":")))
        print(f"Older prices for {len(got)} of {len(NAMES)} names")
        if len(got) > len(have) and os.environ.get("GITHUB_OUTPUT"):
            with open(os.environ["GITHUB_OUTPUT"], "a") as f:
                f.write("new=yes\n")
    else:
        print(f"Older prices for all {len(NAMES)} names")
    ready = not key or all(s in saved() for s in NAMES)          # until they are all back the agents wait: a shorter history would give other verdicts
    if not ready:
        print("Waiting for the rest. The next run, within the hour, fetches more.")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as f:
            f.write(f"ready={'yes' if ready else 'no'}\n")
