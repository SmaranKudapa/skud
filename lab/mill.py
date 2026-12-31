"""The formula mill: dozens of short stock-picking formulas at a time, so that a round of research brings more than four answers.

Written down on 25 December 2026, before the first formula was run. The steps below are never changed after seeing a result.

Why        One hand-made experiment takes a researcher an hour and uses up one of the few tries that luck allows. A formula takes a line. Studies of machines that search this way (AutoAlphaBench, FactorBench and others, 2026) agree on what matters:
           hand out directions, or everybody digs in the same place. What looks best on the years it was found in is always overstated, and more so the more was tried. So the years are split, and trying more costs nothing in the later steps.
Why not    A study of 652 such signals on big US companies (2010 to 2025, preprints 202610.1262) found none that reliably made money after costs, however many were tried. That is what should be expected here too.
Formulas   lab/mill.txt, one a line: name | direction | days held | formula | why somebody should keep losing the money. Blocks: the WorldQuant ones in worldquant.py. Letters: o h l c v w (open, high, low, close, shares traded, average price paid),
           r (the day's return), m (the average stock's return that day), adv(d) (average shares traded).
Trade      As in ranked.py: a part of the money every day into the 50 best of the 1,000 most traded companies, bought at the NEXT close, 0.05% each way, compared with stocks about as jumpy.
Step 1     2017 to 2020: ahead after costs, at least two standard errors above nothing. This only sorts. Passing it means nothing.
Copies     A formula whose daily lead moves together with that of a better one from step 1 (0.7 or more) goes no further.
Step 2     2021 and 2022, never used in step 1: 10% luck, shared by every formula that ever got here, never more than 1% for one. And money made after double costs.
Step 3     2023 on, opened once for whoever passes step 2: 1% luck and the SPY rule, as for every experiment.
Learned    What all formulas from step 1 did together in 2021 and 2022, and how each direction did. That tells where to look, not what to trust.

A formula is run once. Its numbers are kept in data/mill.json, and only new lines are run.
"""
import ast
import json
import os
import sys
import warnings
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd

from skud import big, bills
from skud.store import ROOT, now

from . import ranked, worldquant as Q
from .ledger import bar
from .fundmill import swing
from .sieve import repaired

LIST, KEPT, SHOWN = ROOT / "lab" / "mill.txt", ROOT / "data" / "mill.json", ROOT / "site" / "mill.json"
EXAM, HIDDEN, SORT, TWIN = pd.Timestamp("2021-01-01"), pd.Timestamp("2023-01-01"), 2.0, .7
BLOCKS = {"lag": Q.lag, "total": Q.total, "mean": Q.mean, "delta": Q.delta, "low": Q.low_, "high": Q.high_, "product": Q.product, "fade": Q.fade, "place": Q.place, "when": Q.when, "spread": Q.spread, "cov": Q.cov, "corr": Q.corr,
          "rank": Q.rank, "scale": Q.scale, "alone": Q.alone, "less": Q.less, "pick": Q.pick, "power": Q.power, "sign": np.sign, "abs": np.abs, "log": np.log, "min": np.minimum, "max": np.maximum}
LETTERS, LONGEST = {"o", "h", "l", "c", "v", "w", "r", "m"}, 250
ALLOWED = (ast.Expression, ast.BinOp, ast.UnaryOp, ast.Call, ast.Name, ast.Load, ast.Constant, ast.Add, ast.Sub, ast.Mult, ast.Div, ast.USub, ast.UAdd, ast.Compare, ast.Lt, ast.Gt)


def check(text):
    """Only arithmetic and the blocks. Anything else is refused, and so is a look into the future."""
    tree = ast.parse(text, mode="eval")
    for n in ast.walk(tree):
        if not isinstance(n, ALLOWED):
            raise ValueError(f"{type(n).__name__} isn't allowed")
        if isinstance(n, ast.Name) and n.id not in LETTERS and n.id not in BLOCKS and n.id != "adv":
            raise ValueError(f"unknown word {n.id}")
        if isinstance(n, ast.Call) and (n.keywords or not isinstance(n.func, ast.Name) or n.func.id in LETTERS):
            raise ValueError("odd call")
        if isinstance(n, ast.Constant) and (type(n.value) not in (int, float) or not 0 <= n.value <= 1e6):
            raise ValueError("odd number")
        if isinstance(n, ast.Call) and n.func.id in ("lag", "total", "mean", "delta", "low", "high", "product", "fade", "place", "when", "spread", "cov", "corr", "adv"):
            d = n.args[-1]
            if not isinstance(d, ast.Constant) or type(d.value) is not int or not 1 <= d.value <= LONGEST:
                raise ValueError("a window must be a whole number of days from 1 to 250")
    return compile(tree, "formula", "eval")


def lines(text):
    out = []
    for row in text.splitlines():
        if row.strip() and not row.startswith("#"):
            name, way, hold, formula, why = (x.strip() for x in row.split("|"))
            check(formula)
            out.append({"name": name, "way": way, "hold": int(hold), "formula": formula, "why": why})
    if len({x["name"] for x in out}) != len(out):
        raise ValueError("two formulas have the same name")
    return out


def score(formula, t):
    o, h, l, c, v, w = (t[k].to_numpy(float) for k in ("open", "high", "low", "close", "volume", "vwap"))
    r = c / Q.lag(c, 1) - 1
    words = BLOCKS | {"o": o, "h": h, "l": l, "c": c, "v": v, "w": w, "r": r, "m": np.nanmean(np.where(np.isfinite(r), r, np.nan), 1, keepdims=True) + 0 * c, "adv": lambda d: Q.mean(v, d)}
    x = np.broadcast_to(np.asarray(eval(check(formula), {"__builtins__": {}}, words), float), c.shape)
    return np.where(np.isfinite(x) & np.isfinite(c), x, np.nan)


def daily(f, years, first, last):
    """The daily book of one formula between two dates. Nothing from `last` on is looked at."""
    parts = []
    for y, t in years.items():
        if first.year <= y < last.year:
            t = {k: d[d.index < last] for k, d in t.items()}
            a, b = ranked.span(t["close"].index, y)
            parts.append(Q.daily(t["close"], ranked.layers(score(f["formula"], t), a, b, f["hold"]), y))
    d = Q.join(parts)
    d = d[(d.index >= first) & (d.index < last)]
    return d.assign(lead=Q.clean(d))


def seen(d):
    """Since the evening of 31 December 2026 with the lead's memory of the last days, for formulas run from then on."""
    x = (d.lead - d.fee).to_numpy()
    return {"ahead": round(float(x.mean() * 252), 4), "z": round(float(x.mean() / swing(x) * np.sqrt(len(x))), 2) if x.std() > 0 else 0.0, "fees": round(float(d.fee.mean() * 252), 4)}


YEARS = {}


def work(job):
    f, first, last = job
    try:
        with np.errstate(all="ignore"), warnings.catch_warnings():
            warnings.simplefilter("ignore")
            return daily(f, YEARS, first, last)
    except Exception as e:
        return repr(e)[:200]


def grind(new, kept, books, spy=None, cash=None):
    """Runs new formulas through all steps. books: (formulas, first day, last day) -> their daily books."""
    START = pd.Timestamp("2017-01-01")
    old = [k for k in kept if k.get("sorted")]
    first = books(new + old, START, EXAM)
    leads = {f["name"]: d.lead - d.fee for f, d in zip(new + old, first) if not isinstance(d, str)}
    for f, d in zip(new, first):
        f["at"] = now()
        if isinstance(d, str):
            f["broke"] = d
        else:
            f["first"] = seen(d)
    for f in sorted((f for f in new if f.get("first", {}).get("z", 0) >= SORT), key=lambda f: -f["first"]["z"]):
        twin = next((o["name"] for o in old if leads[f["name"]].corr(leads[o["name"]]) >= TWIN), None)
        if twin:
            f["twin"] = twin
        else:
            f["sorted"] = True
            old.append(f)
    go = [f for f in new if f.get("sorted")]
    limit = min(.01, .10 / max(1, sum(bool(k.get("sorted")) for k in kept) + len(go)))
    for f, d in zip(go, books(go, EXAM, HIDDEN) if go else []):
        s = seen(d)
        p = float(Q.checks.tail(s["z"]))
        f["exam"] = {**s, "p": round(p, 5), "need": round(limit, 5), "ok": bool(p <= limit and (d.lead - 2 * d.fee).mean() > 0)}
    win = [f for f in go if f["exam"]["ok"]]
    looks = sum("hidden" in k for k in kept)
    for n, (f, d) in enumerate(zip(win, books(win, HIDDEN, pd.Timestamp("2100-01-01")) if win else [])):
        r = Q.judge(d, spy, cash, bar(looks + n, .01), strict=True)[0]                                     # the rules of one mill share these years, see sieve.py
        f["hidden"] = {"checks": r["checks"], "ok": bool(r["checks"][1]["ok"] and r["checks"][2]["ok"])}
    return kept + new


def summary(kept):
    ran = [k for k in kept if "first" in k]
    ways = {}
    for k in ran:
        ways.setdefault(k["way"], []).append(k)
    show = lambda k: {"name": k["name"], "way": k["way"], "why": k["why"], "first": k["first"]["ahead"], "exam": (k.get("exam") or {}).get("ahead"), "ok": bool((k.get("hidden") or {}).get("ok"))}
    sorted_ = [k for k in ran if k.get("exam")]
    return {"at": max((k["at"] for k in kept), default=None), "tried": len(ran), "broke": sum("broke" in k for k in kept), "ahead": sum(k["first"]["ahead"] > 0 for k in ran), "sorted": len(sorted_), "twins": sum("twin" in k for k in ran), "passed": sum(k["exam"]["ok"] for k in sorted_),
            "hidden": sum(bool((k.get("hidden") or {}).get("ok")) for k in ran), "before": round(float(np.mean([k["first"]["ahead"] for k in sorted_])), 4) if sorted_ else None, "after": round(float(np.mean([k["exam"]["ahead"] for k in sorted_])), 4) if sorted_ else None,
            "ways": sorted([[w, len(v), sum(bool(k.get("exam")) for k in v), round(float(np.mean([k["first"]["z"] for k in v])), 2)] for w, v in ways.items()], key=lambda x: -x[3]), "best": [show(k) for k in (sorted(sorted_, key=lambda k: (not (k.get("hidden") or {}).get("ok"), -k["exam"]["z"])) or sorted(ran, key=lambda k: -k["first"]["z"])[:5])[:8]]}


def main():
    kept = json.loads(KEPT.read_text(encoding="utf-8")) if KEPT.exists() else []
    have = {k["name"] for k in kept if "broke" not in k}
    kept = [k for k in kept if k["name"] in have]
    new = [f for f in lines(LIST.read_text(encoding="utf-8")) + [{**f, "formula": f["rule"]} for f in repaired(KEPT)] if f["name"] not in have]
    print(len(new), "new formulas,", len(kept), "known", flush=True)
    if new:
        global YEARS
        YEARS, spy = big.years()

        def books(fs, a, b):
            with ProcessPoolExecutor(min(4, os.cpu_count() or 1)) as x:       # started after YEARS is filled, so every helper has it
                return list(x.map(work, [(f, a, b) for f in fs]))
        kept = grind(new, kept, books, spy, bills.rates())
    KEPT.write_text(json.dumps(kept, indent=0, ensure_ascii=False), encoding="utf-8")
    SHOWN.write_text(json.dumps(summary(kept), separators=(",", ":"), ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary(kept), indent=1, ensure_ascii=False))
    for k in kept:
        if "broke" in k:
            print(f"::warning::{k['name']} broke: {k['broke']}")


if __name__ == "__main__":
    main() if len(sys.argv) < 2 else print(len(lines(LIST.read_text(encoding="utf-8"))), "formulas, all readable")
