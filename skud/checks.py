"""The checks. Fixed before any strategy was scored. Changing one means a new VERSION, and old results don't carry over.

On the research years:
  costs    still makes money at double trading costs, and with penny fees on a small account, with at least 100 buys
  luck     beats its random control by a margin that grows with every strategy ever tried: p <= 1 / attempts, from 5% down to 0.01%
  eras     ahead of its random control's average in at least 3 of 4 equal stretches
  exit     if it sells early, that must beat the same strategy without it: better return for its risk, and more money or a smaller worst drop
  nudge    move each number by a quarter: at least 3 in 4 versions keep half the edge
On the sealed years, only if all of those pass, and only once per family (same signal, length and filter):
  sealed   makes money at double costs and beats its random control. The first family to get here needs p <= 5%, the second 2.5%, the third
           1.7% and so on down to 0.5%, because every extra try is another chance to pass by luck
Passing everything earns the word "good". It is not proof, and it is never a reason to use real money.

Every failure also gets a cause, measured from the numbers, which is what the coaches learn from.
"""
import math

import numpy as np

from . import engine as E
from .strategy import copy, neighbours, weights

VERSION = "checks-2"
ORDER = ["costs", "luck", "eras", "exit", "nudge", "sealed"]
RESEARCH = 5
DRAWS = 300


def tail(z):
    return 0.5 * math.erfc(z / math.sqrt(2))


def bar(attempts):
    return max(1e-4, min(0.05, 1 / max(1, attempts)))


def sealed_bar(looks):
    return max(0.005, 0.05 / (looks + 1))


def _versus_random(x, held, turn, R, seed, groups):
    null, base = E.shuffled(held, turn, R, DRAWS, seed, groups=groups)
    z = float((E.sharpe(x) - null.mean()) / null.std()) if null.std() > 0 else 0.0
    return z, tail(z), base


def eras(x, m, base):
    """How each quarter of history went, and what the market was doing in the worst one."""
    day, out = m.returns.mean(1), []
    for part, mk in zip(np.array_split(x - base, 4), np.array_split(day, 4)):
        out.append((float(part.mean()), float(np.prod(1 + mk) ** (E.YEAR / len(mk)) - 1), float(mk.std())))
    worst = min(range(4), key=lambda i: out[i][0])
    mood = "falling market" if out[worst][1] < 0.03 else "wild market" if out[worst][2] > 1.2 * float(np.median([o[2] for o in out])) else "one good spell"
    return [o[0] for o in out], mood


def research(s, m, attempts, seed):
    """m must be Market.research(): the sealed years are not in it."""
    R, W = m.returns, weights(s, m)
    x, held, turn = E.daily(W, R)
    buys, sells = E.orders(held)
    n, years = int(buys.sum()), len(x) / E.YEAR
    st, c = E.stats(x), []
    res = {"stats": st, "checks": c, "curve": x, "sd": float(x.std()), "buys_year": n / years, "sells_year": float(sells.sum()) / years,
           "needs": E.smallest(st["yearly"], n / years, float(sells.sum()) / years, s["top"]), "cause": None}

    def step(name, ok, got, need, cause, **more):
        c.append({"check": name, "ok": bool(ok), "got": got, "need": need, **more})
        if not ok:
            res["cause"] = cause
        return ok
    two, small = E.stats(E.daily(W, R, 2 * E.COST)[0])["yearly"], E.stats(E.with_fees(x, buys, sells, E.SMALL))["yearly"]
    gross = E.stats(E.daily(W, R, 0)[0])["yearly"]
    worst = min(two, small)
    if not step("costs", worst > 0 and n >= 100, worst, 0.0, "too few trades" if n < 100 else "costs" if gross > 0 else "no signal", buys=n, small=small):
        return res
    z, p, base = _versus_random(x, held, turn, R, seed, m.groups)
    parts, mood = eras(x, m, base)
    if not step("luck", p <= bar(attempts), p, bar(attempts), "luck" if z >= 0.5 else "no signal", z=z, mood=mood):
        return res
    ahead = sum(q > 0 for q in parts)
    if not step("eras", ahead >= 3, ahead, 3, mood):
        return res
    if s["exit"]["kind"] != "none":
        t = copy(s)
        t["exit"] = {"kind": "none", "x": 0}
        plain = E.stats(E.daily(weights(t, m), R)[0])
        ok = st["sharpe"] > plain["sharpe"] and (st["yearly"] > plain["yearly"] or st["worst_drop"] > 0.9 * plain["worst_drop"])
        if not step("exit", ok, st["sharpe"] - plain["sharpe"], 0.0, "useless exit"):
            return res
    else:
        step("exit", True, None, 0.0, None)
    edge, near = float(x.mean() - base), neighbours(s)
    kept = [(k, float(E.daily(weights(t, m), R)[0].mean() - base) >= edge / 2) for k, t in near]
    share = float(np.mean([k for _, k in kept])) if kept else 0.0
    step("nudge", share >= 0.75, share, 0.75, "fragile", versions=len(near), broke=sorted({k for k, good in kept if not good}))
    return res


def sealed(s, m, seed, looks=0):
    """Opens the sealed years. Signals may look back into research years; only sealed days are scored."""
    W, a = weights(s, m), int(m.prices.index.searchsorted(m.sealed_from))
    x, held, turn = E.daily(W, m.returns)
    two = E.stats(E.daily(W, m.returns, 2 * E.COST)[0][a:])["yearly"]
    z, p, _ = _versus_random(x[a:], held[a:], turn[a:], m.returns[a:], seed, m.groups)
    return {"check": "sealed", "ok": bool(p <= sealed_bar(looks) and two > 0), "got": p, "need": sealed_bar(looks), "z": z, "stats": E.stats(x[a:])}
