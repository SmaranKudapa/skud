"""The checks. Fixed before any strategy was scored. Changing one means a new VERSION, and old results don't carry over.

On the research years:
  1 pays      still makes money at double costs, with at least 100 entries
  2 luck      beats its random control by a margin that grows with every strategy ever tried: p <= min(5%, 1 / attempts)
  3 steady    ahead of its random control's average in at least 3 of 4 equal stretches
  4 sturdy    nudge each number by a quarter: at least 3 in 4 versions keep half the edge
On the sealed years, only if 1-4 pass, and only once per family (same signal, length and filter), so a failed idea can't
come back slightly changed and try again:
  5 sealed    makes money at double costs and beats its random control at p <= 5%
Passing all five earns a place in paper trading. It is not proof, and it is never a reason to use real money.
"""
import math

import numpy as np

from . import engine as E
from .strategy import neighbours, weights

VERSION = "checks-1"
ORDER = ["pays", "luck", "steady", "sturdy", "sealed"]
DRAWS = 300


def tail(z):
    return 0.5 * math.erfc(z / math.sqrt(2))


def _versus_random(x, held, turn, R, seed, groups):
    null, base = E.shuffled(held, turn, R, DRAWS, seed, groups=groups)
    z = float((E.sharpe(x) - null.mean()) / null.std()) if null.std() > 0 else 0.0
    return z, tail(z), base


def research(s, m, attempts, seed):
    """m must be Market.research(): the sealed years are not in it."""
    R = m.returns
    W = weights(s, m)
    x, held, turn = E.daily(W, R)
    x2 = E.daily(W, R, 2 * E.COST)[0]
    n = E.entries(held)
    g = []
    res = {"stats": E.stats(x), "entries": n, "invested": float(held.sum(1).mean()), "checks": g, "curve": x}
    st2 = E.stats(x2)
    g.append({"check": "pays", "ok": bool(st2["yearly"] > 0 and n >= 100), "got": st2["yearly"], "need": 0.0, "entries": n})
    if not g[-1]["ok"]:
        return res
    z, p, base = _versus_random(x, held, turn, R, seed, m.groups)
    bar = min(0.05, 1 / max(1, attempts))
    g.append({"check": "luck", "ok": p <= bar, "got": p, "need": bar, "z": z})
    if not g[-1]["ok"]:
        return res
    parts = [float(q.mean() - base) for q in np.array_split(x, 4)]
    g.append({"check": "steady", "ok": sum(q > 0 for q in parts) >= 3, "got": sum(q > 0 for q in parts), "need": 3, "parts": parts})
    if not g[-1]["ok"]:
        return res
    edge = float(x.mean() - base)
    near = [float(E.daily(weights(t, m), R)[0].mean() - base) for t in neighbours(s)]
    share = float(np.mean([e >= edge / 2 for e in near])) if near else 0.0
    g.append({"check": "sturdy", "ok": share >= 0.75, "got": share, "need": 0.75, "versions": len(near)})
    return res


def sealed(s, m, seed):
    """Opens the sealed years. Signals may look back into research years; only sealed days are scored."""
    W, a = weights(s, m), int(m.prices.index.searchsorted(m.sealed_from))
    x, held, turn = E.daily(W, m.returns)
    x2 = E.daily(W, m.returns, 2 * E.COST)[0]
    z, p, _ = _versus_random(x[a:], held[a:], turn[a:], m.returns[a:], seed, m.groups)
    st2 = E.stats(x2[a:])
    return {"check": "sealed", "ok": bool(p <= 0.05 and st2["yearly"] > 0), "got": p, "need": 0.05, "z": z,
            "yearly_2x": st2["yearly"], "stats": E.stats(x[a:])}, x[a:]
