"""What is waiting to be tested? For the workflow queue.yml: every idea without a result, and whether the mill has new formulas. Standard library only."""
import json

from skud.store import ROOT


def waiting(root=ROOT):
    out = []
    for lab, f in (("stocks", "queue-stocks.txt"), ("bets", "queue.txt")):
        for x in (root / "lab" / f).read_text(encoding="utf-8").splitlines():
            if x.strip() and not x.startswith("#") and not (root / "data" / f"lab-{x.strip()}.json").exists():
                out.append({"id": x.strip(), "lab": lab})
    f, k = root / "lab" / "mill.txt", root / "data" / "mill.json"
    have = {x["name"] for x in json.loads(k.read_text(encoding="utf-8")) if "broke" not in x} if k.exists() else set()
    new = {x.split("|")[0].strip() for x in f.read_text(encoding="utf-8").splitlines() if x.strip() and not x.startswith("#")} - have if f.exists() else set()
    return out, bool(new)


if __name__ == "__main__":
    ideas, mill = waiting()
    print("ideas=" + json.dumps(ideas))
    print("mill=" + ("yes" if mill else ""))
