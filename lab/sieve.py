"""The three steps shared by the fund mill (fundmill.py) and the question mill (askmill.py): many short rules at a time, tried on years that are kept apart. mill.py does the same for picking stocks.

Written down on 29 December 2026, before any rule was run. The steps are never changed after seeing a result.

Step 1   Old years. Ahead after costs and at least two standard errors above nothing. This only sorts, passing it means nothing.
Copies   A rule whose daily result moves together with that of a better one (0.7 or more) goes no further.
Step 2   The exam: later years, never used in step 1. 10% luck, shared by every rule that ever got here, never more than 1% for one. And money made after double costs.
Step 3   The hidden years, opened once for whoever passes the exam.
         From 31 December 2026 on the rules of one mill share these years: after n looks 1% becomes 1% / (1 + n / 2), as in ledger.py, because rules of a mill are much alike. Older verdicts stand.
Trying more rules costs nothing in the later steps, and nothing for the experiments made by hand. A rule is run once. Its numbers are kept, and only new lines are run.
"""
import ast
import json
import traceback

import numpy as np

from skud.store import now

from .ledger import bar

SORT, TWIN, HIDDEN = 2.0, .7, .01
ALLOWED = (ast.Expression, ast.BinOp, ast.UnaryOp, ast.Call, ast.Name, ast.Load, ast.Constant, ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Mod, ast.BitAnd, ast.BitOr, ast.Invert, ast.USub,
           ast.Compare, ast.Lt, ast.Gt, ast.LtE, ast.GtE, ast.Eq)


def check(text, names, blocks):
    """Only arithmetic, comparisons and the given words. blocks: functions whose last number is a window of days."""
    tree = ast.parse(text, mode="eval")
    called = {id(n.func) for n in ast.walk(tree) if isinstance(n, ast.Call)}
    for n in ast.walk(tree):
        if not isinstance(n, ALLOWED):
            raise ValueError(f"{type(n).__name__} isn't allowed")
        if isinstance(n, ast.Name) and n.id not in (blocks if id(n) in called else names):
            raise ValueError(f"unknown word {n.id}")
        if isinstance(n, ast.Call):
            d = n.args[-1] if n.args else None
            if n.keywords or not isinstance(n.func, ast.Name) or len(n.args) != 2 or not isinstance(d, ast.Constant) or type(d.value) is not int or not 1 <= d.value <= 250:
                raise ValueError("a call needs a series and a whole number of days from 1 to 250")
        if isinstance(n, ast.Constant) and type(n.value) not in (int, float):
            raise ValueError("odd number")
        if isinstance(n, ast.Compare) and len(n.ops) > 1:
            raise ValueError("one comparison at a time, joined with &")
    return compile(tree, "rule", "eval")


def lines(text, fields, test):
    out = []
    for row in text.splitlines():
        if row.strip() and not row.startswith("#"):
            x = dict(zip(fields, (k.strip() for k in row.split("|", len(fields) - 1)), strict=True))
            test(x)
            out.append(x)
    if len({x["name"] for x in out}) != len(out):
        raise ValueError("two rules have the same name")
    return out


def grind(new, kept, first, exam, hidden):
    """first(rule) -> (numbers with ahead and z, daily result as a Series) or a word saying why not. exam(rule) -> numbers with ahead, z, p and paid (after double costs), or a word. hidden(rule) -> numbers with ok."""
    old, daily = [k for k in kept if k.get("sorted")], {}
    for f in new + old:
        try:
            got = first(f)
        except Exception as e:
            f["at"], f["broke"] = now(), repr(e)[:200]
            continue
        if isinstance(got, str):
            f["at"], f["few"] = now(), got
            continue
        if "sorted" not in f:
            f["at"], f["first"] = now(), got[0]
        daily[f["name"]] = got[1]
    for f in sorted((f for f in new if f.get("first", {}).get("z", 0) >= SORT and f["first"]["ahead"] > 0), key=lambda f: -f["first"]["z"]):
        twin = next((o["name"] for o in old if o["name"] in daily and daily[f["name"]].corr(daily[o["name"]]) >= TWIN), None)
        if twin:
            f["twin"] = twin
        else:
            f["sorted"] = True
            old.append(f)
    go = [f for f in new if f.get("sorted")]
    limit = min(.01, .10 / max(1, sum(bool(k.get("sorted")) for k in kept) + len(go)))
    looks = sum("hidden" in k for k in kept)
    for f in go:
        s = exam(f)
        f["exam"] = {"ahead": 0.0, "z": 0.0, "p": 1.0, "why": s, "ok": False} if isinstance(s, str) else {**s, "need": round(limit, 5), "ok": bool(s["p"] <= limit and s["paid"] > 0)}
        if f["exam"]["ok"]:
            f["hidden"] = worn(hidden(f), looks)
            looks += 1
    return kept + new


def worn(h, looks):
    """The hidden years after `looks` other rules of this mill have opened them. h: numbers with p and ok."""
    need = bar(looks, HIDDEN)
    return {**h, "need": round(need, 5), "ok": bool(h["ok"] and h["p"] <= need)} if "p" in h else h


def summary(kept, unit):
    ran = [k for k in kept if "first" in k]
    ways = {}
    for k in ran:
        ways.setdefault(k["way"], []).append(k)
    done = [k for k in ran if k.get("exam")]
    show = lambda k: {"name": k["name"], "way": k["way"], "why": k["why"], "first": k["first"]["ahead"], "exam": (k.get("exam") or {}).get("ahead"), "ok": bool((k.get("hidden") or {}).get("ok")), "later": (k.get("hidden") or {}).get("ahead")}
    mean = lambda x: round(float(np.mean(x)), 4) if x else None
    return {"at": max((k["at"] for k in kept), default=None), "unit": unit, "tried": len(ran), "few": sum("few" in k for k in kept), "broke": sum("broke" in k for k in kept), "ahead": sum(k["first"]["ahead"] > 0 for k in ran), "sorted": len(done),
            "twins": sum("twin" in k for k in ran), "passed": sum(k["exam"]["ok"] for k in done), "hidden": sum(bool((k.get("hidden") or {}).get("ok")) for k in ran), "before": mean([k["first"]["ahead"] for k in done]), "after": mean([k["exam"]["ahead"] for k in done]),
            "ways": sorted([[w, len(v), sum(bool(k.get("exam")) for k in v), round(float(np.mean([k["first"]["z"] for k in v])), 2)] for w, v in ways.items()], key=lambda x: -x[3]),
            "best": [show(k) for k in (sorted(done, key=lambda k: (not (k.get("hidden") or {}).get("ok"), -k["exam"]["z"])) or sorted(ran, key=lambda k: -k["first"]["z"])[:5])[:8]]}


def repaired(kept_file):
    """Rules that the repair shop (repair.py) has sent to the exam."""
    f = kept_file.with_name(f"repair-{kept_file.name}")
    return [s["rule"] for s in json.loads(f.read_text(encoding="utf-8"))["sent"]] if f.exists() else []


def run(unit, rules, kept_file, shown_file, load):
    """load() -> (first, exam, hidden). Only asked for when there is something new."""
    kept = json.loads(kept_file.read_text(encoding="utf-8")) if kept_file.exists() else []
    kept = [k for k in kept if "broke" not in k]
    have = {k["name"] for k in kept}
    new = [f for f in rules + repaired(kept_file) if f["name"] not in have]
    print(len(new), "new rules,", len(kept), "known", flush=True)
    if new:
        try:
            tools = load()
        except Exception as e:                                                                # said on the run's page, where it can be read without signing in
            where = traceback.extract_tb(e.__traceback__)[-6:]
            print("::error::" + (repr(e)[:400] + " at " + ", ".join(f"{t.filename.split('/')[-1]}:{t.lineno}" for t in where)).replace("\n", " "), flush=True)
            raise
        kept = grind(new, kept, *tools)
    said = summary(kept, unit)
    kept_file.write_text(json.dumps(kept, indent=0, ensure_ascii=False), encoding="utf-8")
    shown_file.write_text(json.dumps(said, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    print(json.dumps(said, indent=1, ensure_ascii=False))
    for k in kept:
        if "broke" in k:
            print(f"::warning::{k['name']} broke: {k['broke']}")
