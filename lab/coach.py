"""The two lab coaches. After every test they work out which KINDS of idea come closest, and tell the researchers where to look next. Standard library only.   python -m lab.coach

Each kind gets its average distance from luck (z), pulled towards zero as if two more ideas had shown nothing, so one lucky result can't lead the way. Kinds hardly tried yet get a bonus, or they would never be tried. It is
the usual way to share tries between options one knows little about (the upper confidence bound). It decides where to look, never whether an idea passes.
What the bets on Kalshi's questions teach (climb.py) counts too: an idea with 20 settled bets gives its kind one more result, and its lessons are passed on.
Writes site/labs.json."""
import json
import math
import re
from datetime import datetime, timezone
from pathlib import Path
from statistics import NormalDist

ROOT = Path(__file__).resolve().parent.parent
LABS = {"stocks": ("lab.json", "ideas-stocks.md", "queue-stocks.txt"), "bets": ("questions.json", "ideas.md", "queue.txt")}
PULL, NEW = 2, .8


def z(x):
    """How far a result is from luck. Taken from its chance of being luck where it isn't given."""
    k = next(c for c in x["checks"] if c["check"] == "luck")
    v = k["z"] if k.get("z") else NormalDist().inv_cdf(1 - min(max(k["got"], 1e-6), 1 - 1e-6))
    if any(c["check"] == "costs" and not c["ok"] for c in x["checks"]):                      # not luck, but it doesn't pay either
        v = min(v, 0)
    return max(min(v, 5), -5)


def kinds(results, families, live={}):
    """[{name, tried, ahead, score, closest}], best place to look first."""
    ids_ = {x["id"] for x in results}
    by, out = {x["id"]: x for x in results if x["id"] + "_again" not in ids_}, []                 # a second look holds the first one's bets too, so it isn't counted twice
    placed = {i for ids in families.values() for i in ids}
    groups = {**families, "Not sorted yet": [i for i in by if i not in placed]}
    for name, ids in groups.items():
        got = [by[i] for i in ids if i in by]
        if not got and name == "Not sorted yet":
            continue
        s = [z(x) for x in got]
        real = [max(min(live[i][1], 5), -5) for i in ids if i in live and i in by]                    # how it does on real offers since
        out.append({"name": name, "tried": len(got), "ahead": sum(v > 0 for v in s), "score": round(sum(s + real) / (len(s + real) + PULL), 2), "closest": got[s.index(max(s))]["name"] if s and max(s) > 0 else None})
    return sorted(out, key=lambda k: -(k["score"] + NEW / math.sqrt(k["tried"] + 1)))


def notes(text):
    """What the researcher has written down: ideas waiting, lessons, and the last round."""
    part = lambda head: (re.search(rf"^## {head}.*?\n(.*?)(?=^## |\Z)", text, re.S | re.M) or [0, ""])[1]
    waiting = re.findall(r"^- \*\*(.+?)\.?\*\*", part("Waiting"), re.M)
    learned = re.findall(r"^- (\d{4}-\d\d-\d\d): (.+)$", part("Learned"), re.M)
    last = re.search(r"^Last round: (\d{4}-\d\d-\d\d)\b[^.]*\. (.+)$", text, re.M)
    return {"waiting": waiting, "learned": [{"at": a,  "text": re.sub(r" ?\(`[^`]+`\)", "", t)} for a, t in sorted(learned, key=lambda k: k[0], reverse=True)[:6]], "round": {"at": last[1], "text": last[2]} if last else None}


def climbed(c):
    """What the $5 tries have taught, in words. Nothing until five bets of a kind have settled."""
    if not c:
        return []
    known, over = [x for x in c["subjects"] + c["prices"] if x["n"] >= 5], [x for x in c["tries"] if x["ended"]]
    say = lambda x: f"{x['name']}: expected to win {x['said']:.0%} of {x['n']} bets, won {x['won']:.0%}. Its own opinion counts {x['trust']:.0%} now"
    out = [say(x) for x in sorted(known, key=lambda x: -abs(x["trust"] - .5) * math.sqrt(x["n"]))[:2]]
    if len(over) >= 3:
        w = c["ways"][0]
        out.append(f"From $5: {len(over)} tries are over, the best reached ${c['best']:g}. Highest on average: {w['name'][0].lower() + w['name'][1:]}, ${w['average']:g} over {w['tries']} {'try' if w['tries'] == 1 else 'tries'}")
    return [{"at": c["at"][:10], "text": t} for t in out]


def lab(results, families, text, queue, climb=None):
    done, ids = {x["id"] for x in results}, [q for q in queue.split("\n") if q.strip() and not q.startswith("#")]
    newest = max(results, key=lambda x: x["at"], default=None)
    said = notes(text)
    said["learned"] = (climbed(climb) + said["learned"])[:6]
    return {"kinds": kinds(results, families, (climb or {}).get("live", {})), **said, "queue": [i.strip() for i in ids if i.strip() not in done], "newest": {"name": newest["name"], "at": newest["at"]} if newest else None}


def main():
    read = lambda f, other: f.read_text(encoding="utf-8") if f.exists() else other
    fam = json.loads((ROOT / "lab" / "families.json").read_text(encoding="utf-8"))
    out = {"at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")}
    for name, (results, ideas, queue) in LABS.items():
        out[name] = lab(json.loads(read(ROOT / "site" / results, "[]")), fam[name], read(ROOT / "lab" / ideas, ""), read(ROOT / "lab" / queue, ""), json.loads(read(ROOT / "site" / "climb.json", "null")) if name == "bets" else None)
        print(name, "| look next:", ", ".join(k["name"] for k in out[name]["kinds"][:2]), "| waiting", len(out[name]["waiting"]), "| in line", out[name]["queue"])
    (ROOT / "site" / "labs.json").write_text(json.dumps(out, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main()
