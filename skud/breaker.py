"""The breaker: tries to break whatever has passed every check. The marks below were written down on 30 December 2026 and are the same for all.

A test asks whether an idea made money. The breaker asks whether it would have under slightly worse luck. It can only take away: surviving it is no new proof, because it uses the same past.

  time       ahead in at least 4 of 5 equal stretches
  best days  still ahead without the 3 best of 20 stretches
  relatives  of its near relatives (every number a little up or down) 8 in 10 are ahead, and the middle one keeps half the lead
  late       bought a day later and a week later, it keeps half the lead
  costs      still ahead at three times the costs the tests assume, or at what practice orders really cost if that is more. For bets: at double fees and 2 cents more a bet
  timing     the same positions, moved to 200 other times, do as well in at most 5 of 100 cases
  simpler    no part of it alone keeps nine tenths of the lead. If one does, the rest is decoration, and decoration is where luck hides
An attack that can't be made on a kind of idea is left out. Nothing failed: survived. One or two: cracked. More: broke.

How good it is, measured on made-up prices the same day: 52 real patterns that looked like a pass all survived. Of 24 rules that lose their costs all broke. But of 10 accidents that looked like a pass (2.6 standard errors ahead by luck),
7 survived and 3 cracked. The marks were not changed after seeing this. So "broke" and "cracked" say a lot, and "survived" says little: an accident that fits all of the past fits its parts as well. Only new prices can tell.
"""
import numpy as np

from . import engine as E, real

PARTS, SLICES, MOVES = 5, 20, 200


def time(x):
    p = [float(np.mean(q)) for q in np.array_split(np.asarray(x, float), PARTS)]
    n = sum(v > 0 for v in p)
    return {"ok": n >= PARTS - 1, "said": f"ahead in {n} of {PARTS} stretches"}


def best_days(x):
    p = np.sort([float(np.sum(q)) for q in np.array_split(np.asarray(x, float), SLICES)])
    return {"ok": bool(p[:-3].sum() > 0), "said": f"{'still ahead' if p[:-3].sum() > 0 else 'behind'} without its best stretches"}


def relatives(lead, others):
    if len(others) < 6 or lead <= 0:
        return None
    n = sum(v > 0 for v in others)
    return {"ok": bool(n >= .8 * len(others) and np.median(others) >= lead / 2), "said": f"{n} of {len(others)} relatives ahead"}


def late(lead, others):
    keep = min(others) / lead if lead > 0 else 0
    return {"ok": bool(keep >= .5), "said": f"keeps {max(keep, 0):.0%} when bought late"}


def costs(lead):
    return {"ok": bool(lead > 0), "said": "still ahead at real costs" if lead > 0 else "costs eat it"}


def timing(real_, moved):
    if len(moved) < 100:
        return None
    n = float(np.mean(np.asarray(moved) >= real_))
    return {"ok": n <= .05, "said": f"other times do as well in {n * 100:.0f} of 100"}


def simpler(lead, parts):
    """parts: {what is left: its lead}"""
    if not parts or lead <= 0:
        return None
    best = max(parts, key=parts.get)
    ok = parts[best] < .9 * lead
    return {"ok": bool(ok), "said": "needs all its parts" if ok else "a simpler rule does as well", **({} if ok else {"core": best})}


def verdict(marks):
    marks = {k: v for k, v in marks.items() if v}
    n = sum(not v["ok"] for v in marks.values())
    return {"verdict": "survived" if not n else "cracked" if n < 3 else "broke", "marks": marks}


def dear():
    """How many times the usual cost."""
    return max(3.0, real.cost() / E.COST)


def strategy(s, m):
    """A strategy that has passed its sealed years, on those years: its lead over holding the average of what it may hold just as much."""
    from .strategy import neighbours, on, weights
    if "team" in s:
        return None
    q = on(s, m)
    a = int(q.prices.index.searchsorted(q.sealed_from))
    W = weights(s, q)

    def lead(W, cost=E.COST):
        x, held, _ = E.daily(W, q.returns, cost)
        return (x - held.sum(1) * q.control.mean(1))[a:]
    wait = lambda k: np.concatenate([np.zeros((k, W.shape[1])), W[:-k]])
    x, near = lead(W), []
    for _, t in neighbours(s):
        r = on(t, m)
        if r.returns.shape == q.returns.shape:
            near.append(float(lead(weights(t, r)).mean()))
    g, U = np.random.default_rng(0), W[a:]
    base = float(x.mean())

    def moved(k):
        V = W.copy()
        V[a:] = np.roll(U, k, axis=0)
        return float(lead(V).mean())
    shifts = [moved(int(k)) for k in g.integers(21, len(U) - 21, MOVES)] if len(U) > 250 else []
    return verdict({"time": time(x), "best days": best_days(x), "relatives": relatives(base, near), "late": late(base, [float(lead(wait(k)).mean()) for k in (1, 5)]), "costs": costs(float(lead(W, dear() * E.COST).mean())), "timing": timing(base, shifts)})
