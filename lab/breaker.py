"""The breaker for the mills: attacks every rule that has passed all three steps, at once and by itself.   python -m lab.breaker centurymill

The attacks and their marks are in skud/breaker.py. A rule is attacked once, on the years after step 1 (exam and hidden years together), with nothing changed about it. Written down on 30 December 2026.
"""
import ast
import importlib
import json
import sys
import warnings

import numpy as np
import pandas as pd

from skud import breaker as A
from skud.store import ROOT, now

from . import repair as R

SMALL = ["Stricter limit", "Looser limit", "Longer window", "Shorter window", "Held longer", "Held shorter", "More at once", "Fewer at once"]
END = pd.Timestamp("2100-01-01")


def tools(M):
    """What a mill hands to its steps: prices, returns and so on."""
    where = importlib.import_module("lab.askmill") if M.__name__ == "lab.gamemill" else M
    usual = where.steps
    where.steps = lambda *a: a
    try:
        return M.load()
    finally:
        where.steps = usual


def funds(M, t):
    """Rules on when to hold a fund, or which ones. run(rule, days late, where the positions are moved to) -> lead before costs and costs, by day."""
    from . import fundmill as F, pickmill as P
    if M.__name__ == "lab.fundmill":
        own, others, cal, r, idle, _ = t

        def run(x, wait=0, move=0):
            p = F.held(x, own, others, cal)
            return F.book(p.shift(wait), r, idle, F.EXAM, END)[0]
        return run, None                                                # its luck check already looks at how much the days held swing
    if M.__name__ == "lab.signalmill":
        return lambda x, wait=0: M.book(x, *t, M.EXAM, M.END, wait)[0], None
    if M.__name__ == "lab.centurymill":
        r, idle, _ = t
        grown = (1 + r.fillna(0)).cumprod().where(r.notna())
        own, first = {k: pd.DataFrame({x: grown[k] for x in "ohlc"}) for k in r}, M.EXAM
        full = lambda x: {**x, "funds": list(r)}
    else:
        own, r, idle, _ = t
        first, full = F.EXAM, lambda x: x

    def run(x, wait=0):
        return P.look(full(x), own, r, idle, first, END, P.held(full(x), own).shift(wait).fillna(0.0))

    def moved(x, n=A.MOVES):
        p = P.held(full(x), own)
        late = p.index >= first
        g, k, out = np.random.default_rng(0), int(late.sum()), []
        for s in g.integers(60, k - 60, n):
            q = p.copy()
            q.iloc[-k:] = np.roll(p.iloc[-k:].to_numpy(), int(s), axis=0)
            d = P.look(full(x), own, r, idle, first, END, q)
            out.append(float(d.extra.mean()))                           # before costs, as the seam costs once
        return float(run(x).extra.mean()), out
    return run, moved


def firms(M):
    from skud import big
    M.YEARS, last = big.years()

    def run(x, wait=0):
        rule = f"lag({x['rule']}, {wait})" if wait else x["rule"]
        d = M.daily({**x, "formula": rule}, M.YEARS, M.EXAM, pd.Timestamp(f"{max(M.YEARS) + 1}-01-01"))
        return pd.DataFrame({"extra": d.lead, "fee": d.fee}, d.index)
    return run


def bets(M, t):
    """In cents a bet. Later steps don't bet again on a question of an earlier one, and neither does this."""
    from . import askmill as K, bets as B
    if M.__name__ == "lab.oddsmill":
        late = t[0][t[0]["at"] >= M.EXAM]

        def run(x):
            b = M.picks(x, late)
            return pd.DataFrame({"at": b["at"], "extra": b.gain + b.cost, "fee": b.cost})
        return run
    d, begin, pick = (t[0], M.EXAM, M.picks)
    seen = set(d[d["at"] < begin].event)
    late = d[(d["at"] >= begin) & ~d.event.isin(seen)]

    def run(x):
        b = pick(x, late)
        fee = B.fee(b.paid) * 100
        return pd.DataFrame({"at": b["at"], "extra": b.gain * 100 + fee, "fee": fee})
    return run


def pieces(x):
    """What is left of a rule when parts are taken away: without one condition, or any single part of a formula."""
    if "hold" not in x:
        p = R.parts(x["rule"])
        return [R.join(p[:i] + p[i + 1:]) for i in range(len(p))] if len(p) > 1 else []
    out, whole = [], ast.parse(x["rule"], mode="eval").body

    def down(n):
        if isinstance(n, ast.BinOp) and isinstance(n.op, (ast.Add, ast.Sub, ast.Mult)):
            for part in (n.left, n.right):
                if not isinstance(part, ast.Constant):
                    text = ast.unparse(part)
                    out.append(f"-({text})" if part is n.right and isinstance(n.op, ast.Sub) else text)
                    down(part)
        elif isinstance(n, ast.Call) and n.func.id == "rank":
            down(n.args[0])
    down(whole)
    return list(dict.fromkeys(out))[:10]


def attack(x, run, moved, test, bet):
    lead = lambda d, times=1.0, more=0.0: float((d.extra - times * d.fee - more).mean()) if len(d) else 0.0
    safe = lambda y, **k: _try(lambda: run(y, **k))
    d = run(x)
    base, g = lead(d), np.random.default_rng(0)
    daily = (d.extra - d.fee).groupby(d["at"]).sum().sort_index() if bet else d.extra - d.fee
    near, seen = [], {R.same(x)}
    for how in SMALL * 6:
        if len(near) >= 16:
            break
        new = _try(lambda: R.CHANGES[how](x, g, []))
        y = {**x, **new} if new else None
        if y and R.same(y) not in seen and R.allowed(y, test):
            seen.add(R.same(y))
            q = safe(y)
            if q is not None and len(q) > (30 if bet else 250):
                near.append(lead(q))
    left = {}
    for rule in pieces(x):
        y = {**x, "rule": rule}
        if R.allowed(y, test) and (q := safe(y)) is not None and len(q) > (30 if bet else 250):
            left[rule] = lead(q)
    marks = {"time": A.time(daily), "best days": A.best_days(daily), "relatives": A.relatives(base, near), "simpler": A.simpler(base, left)}
    if bet:
        marks["costs"] = A.costs(lead(d, 2.0, 2.0))
    else:
        marks["late"] = A.late(base, [lead(run(x, wait=k)) for k in (1, 5)])
        marks["costs"] = A.costs(lead(d, A.dear()))
        if moved:
            marks["timing"] = A.timing(*moved(x))
    return {"name": x["name"], "at": now(), "lead": round(base * (1 if bet else 252), 4), **A.verdict(marks)}


def _try(f):
    try:
        return f()
    except Exception:
        return None


def main(mill):
    M = importlib.import_module(f"lab.{mill}")
    f = ROOT / "data" / f"breaker-{mill}.json"
    done = json.loads(f.read_text(encoding="utf-8")) if f.exists() else []
    kept = json.loads(M.KEPT.read_text(encoding="utf-8")) if M.KEPT.exists() else []
    new = [k for k in kept if (k.get("hidden") or {}).get("ok") and k["name"] not in {d["name"] for d in done}]
    print(mill, "passed everything:", sum(bool((k.get("hidden") or {}).get("ok")) for k in kept), "| to attack:", len(new))
    if new:
        moved, bet, test = None, mill in ("askmill", "gamemill", "oddsmill"), getattr(M, "test", None) or (lambda x: M.check(x["rule"]))
        with np.errstate(all="ignore"), warnings.catch_warnings():
            warnings.simplefilter("ignore")
            if mill == "mill":
                new, run = [{**k, "rule": k["formula"]} for k in new], firms(M)
            elif bet:
                run = bets(M, tools(M))
            else:
                run, moved = funds(M, tools(M))
            done += [attack(x, run, moved, test, bet) for x in new]
        print("::notice::BREAKER", json.dumps(done[-len(new):]))
    f.write_text(json.dumps(done, indent=1, ensure_ascii=False), encoding="utf-8")
    (ROOT / "site" / f"breaker-{mill}.json").write_text(json.dumps(done, separators=(",", ":"), ensure_ascii=False), encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1])
