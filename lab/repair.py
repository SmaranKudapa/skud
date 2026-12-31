"""The repair shop: ideas from the mills that failed are examined, changed and tried again, and it learns which change helps against which kind of failure.   python -m lab.repair fundmill

Written down on 29 December 2026, before the first repair. No AI, only arithmetic, so it costs nothing and runs a few times a day.

Why it is needed   A mill tries a rule once and writes down that it failed. Many rules fail for a reason that can be cured: too few cases, costs, a limit set badly, the right idea on the wrong side.
The danger         Whoever changes a failed rule often enough finds a version that fits the past by accident. That is the most common way to fool oneself in this field. So:
  Only step 1      Nothing but the old years or months of step 1 is ever looked at here. The exam and the hidden time stay shut. That a rule failed its exam is known, how is not used.
  Two halves       Step 1 is cut into short stretches, taken in turn: practice, check, practice, check. A change must do better than the rule it came from on the practice stretches AND on the check stretches.
  One exam         A repaired rule that is at least two standard errors ahead over all of step 1, and one on the check stretches alone, may sit the mill's exam like any other. At most one in two days for each mill, because every exam makes the bar higher for the rest.
  Hidden years     Once a rule or a repair of it has opened the hidden years, the whole family is left alone. Else copy after copy could try its luck there (since 31 December 2026).
  Not a copy       It must move differently (less than 0.7 alike) from every rule that has already sat the exam.
How it learns      Every repair is written down as: kind of failure, kind of change, and what it did to the check stretches. Each round draws its changes by how well they have done so far, with room for those hardly tried (Thompson sampling). What other mills have learned counts as a first guess.
What stays honest  By pure chance about one change in four looks better on both halves. So "better" here is never a result. The only result is the exam, and the page shows how repaired rules do there.
"""
import ast
import importlib
import json
import math
import sys
import warnings
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd

from skud.store import ROOT, now

MILLS = {"fundmill": "Q", "pickmill": "Q", "askmill": "M", "gamemill": "W", "mill": "Q", "oddsmill": "Q", "centurymill": "Q", "signalmill": "M"}      # how long one stretch is: quarter, month, week
ROUND, WAIT, REST, DEEP, ALIVE = {"mill": 24}, 5, 48, 5, 40
SURE, HALF, TWIN = 2.0, 1.0, .7

# ---- why a rule failed, from its numbers in step 1

CAUSES = {"few": "Too few cases", "backwards": "The other way round", "costs": "Eaten by costs", "faded": "Fine at first, then faded", "weak": "Right, but too weak", "nothing": "Nothing there"}
CURES = {"few": ["Looser limit", "One condition less", "Other funds"], "backwards": ["Turned round"], "costs": ["Held longer", "Longer window", "Stricter limit", "Two windows averaged"],
         "faded": ["Two windows averaged", "Mixed with another", "One condition less"], "weak": ["Stricter limit", "One condition more", "Mixed with another", "Fewer at once", "Only in good times"], "nothing": ["Turned round", "Other funds", "Longer window", "Shorter window"]}


def cause(x):
    if "few" in x:
        return "few"
    f = x["first"]
    if x.get("exam"):
        return "faded"
    fees = f.get("fees", 1.75)                                                                       # a bet on Kalshi costs one to two cents
    if f["ahead"] <= 0 and f["ahead"] + fees > 0:
        return "costs"
    if f["z"] <= -1.5 and f["ahead"] + 2 * fees < 0:                                               # only then does the other side pay
        return "backwards"
    return "weak" if f["z"] > .4 else "nothing"


def promise(x):
    """How much a rule is worth another try, in standard errors."""
    c = cause(x)
    return .4 if c == "few" else -x["first"]["z"] - .8 if c == "backwards" else x["first"]["z"]


# ---- the changes. Each takes a rule as a dict and gives a changed copy, or None

def number(n):
    try:
        v = ast.literal_eval(n)
        return v if type(v) in (int, float) else None
    except ValueError:
        return None


def near(v, up):
    """The next sensible number. Small whole numbers move by one, all others by a fifth."""
    if type(v) is int and abs(v) <= 12:
        return v + (1 if up else -1)
    w = v + (.2 if up else -.2) * abs(v)
    return round(w) if type(v) is int else float(f"{w:.3g}")


def pick(nodes, g):
    return nodes[int(g.integers(len(nodes)))] if nodes else None


def limit(x, g, strict):
    t = ast.parse(x["rule"], mode="eval")
    n = pick([n for n in ast.walk(t) if isinstance(n, ast.Compare) and isinstance(n.ops[0], (ast.Lt, ast.Gt)) and number(n.comparators[0])], g)
    if n is None:
        return None
    n.comparators[0] = ast.parse(repr(near(number(n.comparators[0]), isinstance(n.ops[0], ast.Gt) == strict)), mode="eval").body
    return {"rule": ast.unparse(t)}


def windows(t):
    return [n for n in ast.walk(t) if isinstance(n, ast.Call) and n.args and isinstance(n.args[-1], ast.Constant) and type(n.args[-1].value) is int]


def window(x, g, by):
    t = ast.parse(x["rule"], mode="eval")
    n = pick([n for n in windows(t) if (n.args[-1].value < 250 if by > 1 else n.args[-1].value > 1)], g)
    if n is None:
        return None
    v = n.args[-1].value
    n.args[-1] = ast.Constant(int(np.clip(round(v * by) if v > 2 else v + (1 if by > 1 else -1), 1, 250)))
    return {"rule": ast.unparse(t)}


def parts(rule):
    """The conditions of a rule, joined with &."""
    def split(n):
        return split(n.left) + split(n.right) if isinstance(n, ast.BinOp) and isinstance(n.op, ast.BitAnd) else [ast.unparse(n)]
    return split(ast.parse(rule, mode="eval").body)


def join(ps):
    return " & ".join(f"({p})" for p in ps)


def fewer(x, g):
    p = parts(x["rule"])
    if len(p) < 2:
        return None
    p.pop(int(g.integers(len(p))))
    return {"rule": join(p)}


def more(x, g, others):
    p = parts(x["rule"])
    o = [c for y in others for c in parts(y["rule"]) if c not in p]
    return {"rule": join(p + [o[int(g.integers(len(o)))]])} if o and len(p) < 7 else None


def turned(x, g):
    if "side" in x:
        return {"side": {"yes": "no", "no": "yes"}[x["side"]]}
    if "hold" in x:
        r = x["rule"]
        return {"rule": r[2:-1] if r.startswith("-(") and r.endswith(")") and r.count("(") == 1 else f"-({r})"}
    t = ast.parse(x["rule"], mode="eval")
    n = pick([n for n in ast.walk(t) if isinstance(n, ast.Compare) and isinstance(n.ops[0], (ast.Lt, ast.Gt))], g)
    if n is None:
        return None
    n.ops[0] = ast.Gt() if isinstance(n.ops[0], ast.Lt) else ast.Lt()
    return {"rule": ast.unparse(t)}


def times(x, key, by, low, high):
    v = int(x[key])
    w = int(np.clip(max(v + 1, round(v * by)) if by > 1 else min(v - 1, round(v * by)), low, high))
    return None if w == v else {key: type(x[key])(w)}


def funds(x, g, others):
    o = sorted({y["funds"] for y in others} - {x["funds"]})
    if not o:
        return None
    new = {"funds": pick(o, g)}
    if "best" in x:
        from .pickmill import GROUPS
        new["best"] = str(max(2, len(GROUPS[new["funds"]]) // 4))
    return new


def averaged(x, g):
    t = ast.parse(x["rule"], mode="eval")
    if not windows(t):
        return None
    for n in windows(t):
        n.args[-1] = ast.Constant(int(np.clip(round(n.args[-1].value * 1.6), 1, 250)))
    return {"rule": f"rank({x['rule']}) + rank({ast.unparse(t)})"}


def mixed(x, g, others):
    o = pick([y for y in others if y["rule"] != x["rule"]], g)
    return {"rule": f"rank({x['rule']}) + rank({o['rule']})"} if o else None


GOOD = "less(0 * r, total(m, 250))"
CHANGES = {
    "Stricter limit": lambda x, g, o: limit(x, g, True), "Looser limit": lambda x, g, o: limit(x, g, False), "One condition less": lambda x, g, o: fewer(x, g), "One condition more": more,
    "Longer window": lambda x, g, o: window(x, g, 1.5), "Shorter window": lambda x, g, o: window(x, g, .65), "Turned round": lambda x, g, o: turned(x, g), "Other funds": funds,
    "Held longer": lambda x, g, o: times(x, "hold", 1.7, 1, 60), "Held shorter": lambda x, g, o: times(x, "hold", .6, 1, 60), "More at once": lambda x, g, o: times(x, "best", 1.4, 1, 5 if "funds" in x else 13), "Fewer at once": lambda x, g, o: times(x, "best", .7, 1 if "funds" in x else 2, 13),
    "Two windows averaged": lambda x, g, o: averaged(x, g), "Mixed with another": mixed, "Only in good times": lambda x, g, o: {"rule": f"rank({x['rule']}) * {GOOD} + rank(-spread(r, 120)) * (1 - {GOOD})"},
}
RULES = ["Stricter limit", "Looser limit", "One condition less", "One condition more", "Turned round"]
FORMULAS = ["Longer window", "Shorter window", "Turned round", "Held longer", "Held shorter", "Two windows averaged", "Mixed with another", "Only in good times"]
FITS = {"signalmill": RULES + ["Longer window", "Shorter window", "Other funds"], "oddsmill": RULES, "centurymill": FORMULAS + ["More at once", "Fewer at once"], "askmill": RULES, "gamemill": RULES, "fundmill": RULES + ["Longer window", "Shorter window", "Other funds"], "pickmill": FORMULAS + ["Other funds", "More at once", "Fewer at once"], "mill": FORMULAS}


def same(x):
    """What makes a rule this rule and no other."""
    return "|".join([ast.unparse(ast.parse(x["rule"], mode="eval")), *(str(x.get(k, "")) for k in ("side", "funds", "best", "hold")), *([x["when"]] if "when" in x else [])])


# ---- what has been learned

def learn(books, mill):
    """{(cause, change): [number, sum of what it did to the check stretches]}. Other mills count a third."""
    out = {}
    for m, b in books.items():
        w = 1 if m == mill else 1 / 3
        for t in b["tries"]:
            k = out.setdefault((t["cause"], t["how"]), [0.0, 0.0])
            k[0] += w
            k[1] += w * float(np.clip(t["check"], -2, 2))
    return out


def choose(why, options, known, g):
    """One change, drawn by how well it has done against this kind of failure."""
    def draw(how):
        n, s = known.get((why, how), (0, 0))
        return (s + 3 * (.25 if how in CURES[why] else 0)) / (n + 3) + g.normal(0, .8) / math.sqrt(n + 1)
    return max(options, key=draw)


# ---- one round

def halves(s, length):
    """Standard errors above nothing on the practice stretches and on the check stretches, and over all of it."""
    k = pd.PeriodIndex(pd.to_datetime(list(s.index)), freq=length).astype("int64") % 2
    v = s.to_numpy(float)
    z = lambda x: float(x.mean() / x.std() * math.sqrt(len(x))) if len(x) > 9 and x.std() > 0 else 0.0
    return z(v[k == 0]), z(v[k == 1]), z(v)


def allowed(x, test):
    try:
        test(x)
        return len(x["rule"]) < 700
    except (ValueError, SyntaxError, RecursionError):
        return False


def round_(mill, kept, book, books, first, test, g, size=36):
    """first(list of rules) -> for each (numbers, daily result) or a word saying why not. Changes book."""
    length, tried = MILLS[mill], {}
    for t in book["tries"]:
        tried[t["root"]] = tried.get(t["root"], 0) + 1
    shut = {x.get("from", x["name"]) for x in kept if "hidden" in x}
    book["alive"] = [x for x in book["alive"] if x["root"] not in shut]
    pool = [{**{k: v for k, v in x.items() if k not in ("at", "hidden", "why_not")}, "root": x["name"], "steps": []} for x in kept if ("first" in x or "few" in x and x["few"] != "only 0 bets") and "twin" not in x and "from" not in x and x["name"] not in shut] + book["alive"]
    if not pool:
        return book
    good = sorted((x for x in pool if x.get("first", {}).get("z", 0) > .4), key=lambda x: -x["first"]["z"])[:40]
    w = np.array([math.exp(.9 * min(promise(x), 3)) / (1 + .5 * tried.get(x["root"], 0)) for x in pool])
    seen, jobs, known = set(book["seen"]) | {same(x) for x in pool}, [], learn(books, mill)
    for _ in range(size * 12):
        if len(jobs) >= size:
            break
        x = pool[int(g.choice(len(pool), p=w / w.sum()))]
        why = cause(x)
        how = choose(why, [h for h in FITS[mill] if h != "Turned round" or why not in ("weak", "faded")], known, g)      # what points the right way isn't turned
        try:
            new = CHANGES[how](x, g, good)
        except (KeyError, ValueError):
            new = None
        if not new:
            continue
        y = {k: v for k, v in x.items() if k not in ("first", "few", "exam", "sorted", "z")} | new
        if same(y) in seen or not allowed(y, test):
            continue
        seen.add(same(y))
        jobs.append((x, why, how, y))
    olds = {same(x): x for x, *_ in jobs}
    sat = [x for x in kept if x.get("sorted")]
    todo = [*olds.values(), *(j[3] for j in jobs), *sat]
    got = first([{k: v for k, v in x.items() if k not in ("root", "steps")} for x in todo])
    before = {k: r for k, r in zip(olds, got)}
    made, daily = got[len(olds):len(olds) + len(jobs)], [r[1] for r in got[len(olds) + len(jobs):] if not isinstance(r, str)]
    for (x, why, how, y), r in zip(jobs, made):
        b = before[same(x)]
        old = (0.0, 0.0, 0.0) if isinstance(b, str) else halves(b[1], length)
        t = {"at": now(), "root": x["root"], "cause": why, "how": how}
        if isinstance(r, str):
            book["tries"].append({**t, "check": -.3, "better": False, "none": True})                # still nothing to judge
            continue
        z = halves(r[1], length)
        ok = z[0] > old[0] + .15 and z[1] > old[1] and z[1] > .3 and r[0]["ahead"] > 0
        book["tries"].append({**t, "check": round(z[1] - old[1], 2), "better": bool(ok), "was": None if isinstance(b, str) else b[0]["ahead"], "is": r[0]["ahead"], "z": round(z[2], 2)})
        if ok and len(y["steps"]) < DEEP:
            book["alive"].append({**y, "steps": y["steps"] + [how], "first": {k: v for k, v in r[0].items()}, "z": [round(v, 2) for v in z]})
            alike = lambda d: float(r[1].corr(d)) if len(d) else 0.0
            book["alive"][-1]["copy"] = bool(any(alike(d) >= TWIN for d in daily))
    book["seen"] = sorted(seen - {same(x) for x in pool} | set(book["seen"]))[-6000:]
    ready = [x for x in book["alive"] if min(x["first"]["z"], x["z"][2]) >= SURE and x["z"][1] >= HALF and not x["copy"] and x["first"].get("paid", 1) > 0]      # the exam asks for money left at double costs, so don't waste a seat
    late = lambda at: datetime.now(timezone.utc) - datetime.strptime(at, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc) > timedelta(hours=REST)
    if ready and (not book["sent"] or late(book["sent"][-1]["at"])):
        x = max(ready, key=lambda x: min(x["z"][:2]))
        n = len(book["sent"]) + 1
        rule = {k: v for k, v in x.items() if k not in ("root", "steps", "first", "z", "copy")}
        rule |= {"name": f"{x['root']}, repair {n}", "from": x["root"], "steps": x["steps"], "why": f"{x['why']}. Changed: {', '.join(s.lower() for s in x['steps'])}"}
        book["sent"].append({"at": now(), "rule": rule})
        book["alive"].remove(x)
    # the best of each family stay, so that repairs can build on each other
    best, count = [], {}
    for x in sorted(book["alive"], key=lambda x: -min(x["z"][:2])):
        count[x["root"]] = count.get(x["root"], 0) + 1
        if count[x["root"]] <= 3:
            best.append(x)
    book["alive"], book["at"], book["rounds"] = best[:ALIVE], now(), book["rounds"] + 1
    return book


def summary(mill, book, kept):
    t, by, why = book["tries"], {}, {}
    for x in t:
        by.setdefault(x["how"], []).append(x)
        why.setdefault(x["cause"], []).append(x)
    result = {x["name"]: x for x in kept}
    exams = [{"name": s["rule"]["from"], "how": s["rule"]["steps"], "exam": (e.get("exam") or {}).get("ahead"), "ok": bool((e.get("exam") or {}).get("ok")), "all": bool((e.get("hidden") or {}).get("ok"))} for s in book["sent"] if (e := result.get(s["rule"]["name"]))]
    best = lambda c: max(((h, float(np.mean([x["check"] for x in v]))) for h in by if len(v := [x for x in why[c] if x["how"] == h]) >= 4), key=lambda k: k[1], default=None)
    return {"at": book["at"], "mill": mill, "rounds": book["rounds"], "tried": len(t), "better": sum(x["better"] for x in t), "sent": len(exams), "passed": sum(e["ok"] for e in exams),
            "helps": sorted([[h, len(v), sum(x["better"] for x in v), round(float(np.mean([x["check"] for x in v])), 2)] for h, v in by.items()], key=lambda x: -x[3]),
            "causes": sorted([[CAUSES[c], len(v), *(b if (b := best(c)) and b[1] > 0 else (None, None))] for c, v in why.items()], key=lambda x: -x[1]),
            "best": [{"name": x["root"], "how": x["steps"], "now": x["first"]["ahead"], "z": x["z"][2]} for x in sorted(book["alive"], key=lambda x: -min(x["z"][:2]))[:4]], "exams": exams[-4:]}


# ---- files

def file(mill, root=ROOT):
    return root / "data" / f"repair-{mill}.json"


def load(mill, root=ROOT):
    f = file(mill, root)
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {"at": None, "rounds": 0, "tries": [], "alive": [], "seen": [], "sent": []}


def due(mill, root=ROOT):
    at = load(mill, root)["at"]
    return not at or datetime.now(timezone.utc) - datetime.strptime(at, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc) > timedelta(hours=WAIT)


def formulas(M):
    """The formula mill keeps its books in another way."""
    from concurrent.futures import ProcessPoolExecutor
    import os
    from skud import big
    M.YEARS, _ = big.years()

    def first(rules):
        with ProcessPoolExecutor(min(4, os.cpu_count() or 1)) as x:
            days = list(x.map(M.work, [({**f, "formula": f["rule"]}, pd.Timestamp("2017-01-01"), M.EXAM) for f in rules]))
        return [d if isinstance(d, str) else (M.seen(d), d.lead - d.fee) for d in days]
    return first


def main(mill):
    M, book = importlib.import_module(f"lab.{mill}"), load(mill)
    if not due(mill):
        return print("The last round of repairs was less than", WAIT, "hours ago")
    kept = json.loads(M.KEPT.read_text(encoding="utf-8"))
    if mill == "mill":
        kept, first, test = [{**x, "rule": x["formula"]} for x in kept], formulas(M), lambda x: M.check(x["rule"])
    else:
        one, test = M.load()[0], M.test

        def safe(x):
            try:
                return one(x)
            except Exception as e:
                return repr(e)[:100]
        first = lambda rules: [safe(x) for x in rules]
    with np.errstate(all="ignore"), warnings.catch_warnings():
        warnings.simplefilter("ignore")
        book = round_(mill, kept, book, {m: book if m == mill else load(m) for m in MILLS}, first, test, np.random.default_rng([book["rounds"], len(mill), len(kept)]), ROUND.get(mill, 36))
    file(mill).write_text(json.dumps(book, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    said = summary(mill, book, kept)
    show(mill, said)
    print(json.dumps(said, indent=1, ensure_ascii=False))


def show(mill, said):
    (ROOT / "site" / f"repair-{mill}.json").write_text(json.dumps(said, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")


def again(mill):
    """After the exam: only the page."""
    kept, book = json.loads((ROOT / "data" / f"{mill}.json").read_text(encoding="utf-8")), load(mill)
    if book["at"]:
        show(mill, summary(mill, book, kept))


if __name__ == "__main__":
    main(sys.argv[1]) if len(sys.argv) < 3 else again(sys.argv[1])
