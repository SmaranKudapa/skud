"""What is waiting to be tested? For the workflow queue.yml: every idea without a result, and which mills have new lines. """
import json
from datetime import datetime, timedelta, timezone

from skud.store import ROOT


LATER = {"weeks": "2027-04-10"}      # written long before its months were over. It stands in line, and isn't started before this day


def due(m, root=ROOT):
    """Has the repair shop (repair.py) looked at this mill in the last five hours? The same as repair.due, without its libraries."""
    f = root / "data" / f"repair-{m}.json"
    at = json.loads(f.read_text(encoding="utf-8"))["at"] if f.exists() else None
    return not at or datetime.now(timezone.utc) - datetime.strptime(at, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc) > timedelta(hours=5)


def winner(m, root=ROOT):
    """Has something passed everything that the breaker (breaker.py) hasn't attacked yet?"""
    k, f = root / "data" / f"{m}.json", root / "data" / f"breaker-{m}.json"
    done = {x["name"] for x in json.loads(f.read_text(encoding="utf-8"))} if f.exists() else set()
    return k.exists() and any((x.get("hidden") or {}).get("ok") and x["name"] not in done for x in json.loads(k.read_text(encoding="utf-8")))


def grist(root=ROOT):
    """Which of the newer mills (sieve.py) have rules that haven't run."""
    out = []
    for m in ("fundmill", "askmill", "gamemill", "pickmill", "oddsmill", "centurymill", "signalmill"):
        f, k = root / "lab" / f"{m}.txt", root / "data" / f"{m}.json"
        have = {x["name"] for x in json.loads(k.read_text(encoding="utf-8")) if "broke" not in x} if k.exists() else set()
        if f.exists() and {x.split("|")[0].strip() for x in f.read_text(encoding="utf-8").splitlines() if x.strip() and not x.startswith("#")} - have:
            out.append(m)
        elif k.exists() and (due(m, root) or winner(m, root)):
            out.append(m)                                                                    # time for a round of repairs
    return out


def follow(f):
    """An idea on trial under the rules of fresh.py is asked again every four weeks until its year is over, and one that was proven for as long as it lives, because what works can stop."""
    x = json.loads(f.read_text(encoding="utf-8"))
    return bool(x.get("follow") and (not x.get("sealed") or x["sealed"].get("ok"))) and datetime.now(timezone.utc) - datetime.strptime(x["at"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc) >= timedelta(days=28)


def waiting(root=ROOT):
    out = []
    for lab, f in (("stocks", "queue-stocks.txt"), ("bets", "queue.txt")):
        for x in (root / "lab" / f).read_text(encoding="utf-8").splitlines():
            f_ = root / "data" / f"lab-{x.strip()}.json"
            if x.strip() and not x.startswith("#") and LATER.get(x.strip(), "") <= f"{datetime.now(timezone.utc):%Y-%m-%d}" and (not f_.exists() or follow(f_)):
                out.append({"id": x.strip(), "lab": lab})
    f, k = root / "lab" / "mill.txt", root / "data" / "mill.json"
    have = {x["name"] for x in json.loads(k.read_text(encoding="utf-8")) if "broke" not in x} if k.exists() else set()
    new = {x.split("|")[0].strip() for x in f.read_text(encoding="utf-8").splitlines() if x.strip() and not x.startswith("#")} - have if f.exists() else set()
    return out, bool(new)


if __name__ == "__main__":
    ideas, mill = waiting()
    print("ideas=" + json.dumps(ideas))
    print("mill=" + ("yes" if mill or due("mill") or winner("mill") else ""))
    print("mills=" + json.dumps(grist()))
