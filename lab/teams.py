"""Would several teams do better than one?

Written down on 24 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Why it might work   Big funds such as Citadel and Millennium split their money between many small teams that work apart, and cut the ones that lose.
                    Ideas that earn at different times are steadier together, so a smaller edge shows.
Why it might not    Splitting money cannot create an edge. If the ideas inside have none, more teams only average out the luck.
Ideas               The same 800 the present team was chosen from: random or published ones, never ones bred from results.
How                 Stand at the start of a year, choose with earlier years only, trade that year, move on. 2009 to 2022.
Recipes             one     what Skud does now: the best 8 of all, no two alike
                    five    a team of up to 8 from each island (trend, rebound, steady, wild, funds), a fifth of the money each
                    cut     the same five, but a team 5% behind similar names since its best day that year gets half its money, and at 7.5% it sits
                            out until the new year. Its money earns bill interest. Those are the limits Millennium is reported to use. They are
                            measured against similar names because real teams hedge the market away
                    crowd   the best 100 of all, alike or not, equal money: many weak ideas averaged, as WorldQuant describes
Checks              The same as for Skud's team: double costs, luck, SPY, eras. Three new recipes are tried, so luck must be p <= 0.33%.
                    The result shown is for "five".
Switching           Skud changes recipe only if a new one is steadier (return for its bumpiness, or Sharpe) than "one" in both 2009 to 2015 and 2016 to
                    2022, and its gain over similar names is larger too. If several are, the one with the smallest p.
Hidden years        Not opened here. Teams share a single look at them, and that belongs to the recipe Skud uses.
"""
import math

import numpy as np

from skud import agents as A, checks, engine as E, run, team as T
from skud.store import Store
from skud.strategy import weights

from .insiders import publish

POOL, CROWD, HALF, OUT, NEED = 800, 100, .05, .075, .01 / 3
NAMES = {"one": "One team of 8", "five": "Five teams", "cut": "Five, cutting losers", "crowd": "A crowd of 100"}


def best(leads, upto, n):
    past = leads[:, :upto]
    sd = past.std(1)
    score = np.where(sd > 0, past.mean(1) / np.where(sd > 0, sd, 1) * math.sqrt(upto), -9)
    return [int(i) for i in np.argsort(-score)[:n] if score[i] > 0]


def cutting(ahead, starts):
    """Share of its money a team keeps, decided at each close from its gain over similar names so far that year."""
    keep = np.ones(len(ahead))
    for a, b in zip(starts, [*starts[1:], len(ahead)]):
        value, top, k = 1.0, 1.0, 1.0
        for t in range(a, b):
            value *= 1 + ahead[t]
            top = max(top, value)
            k = min(k, 0.0 if value <= top * (1 - OUT) else 0.5 if value <= top * (1 - HALF) else 1.0)
            keep[t] = k
    return keep


def books(specs, islands, m):
    """{recipe: weights}, {recipe: strategies used per year}, first day traded."""
    leads = np.array([T.lead(weights(s, m), m)[1] for s in specs], np.float32)
    start, days = T.FIRST * E.YEAR, len(m.returns)
    starts, kinds = list(range(start, days, E.YEAR)), sorted(set(islands))
    share, used = {}, {"one": [], "five": [], "crowd": []}                       # share[book][strategy] = [(first day, last day, share of that book)]
    def put(book, chosen, a):
        for i in chosen:
            share.setdefault(i, []).append((book, a, 1 / len(chosen)))
    for a in starts:
        one, crowd = T.pick(leads, a), best(leads, a, CROWD)
        put("one", one, a)
        put("crowd", crowd, a)
        n = 0
        for k in kinds:
            mine = np.flatnonzero(np.array(islands) == k)
            got = [int(mine[i]) for i in T.pick(leads[mine], a)]
            put(k, got, a)
            n += len(got)
        for k, v in zip(used, (len(one), n, len(crowd))):
            used[k].append(v)
    W = {b: np.zeros(m.returns.shape) for b in ["one", "crowd", *kinds]}
    for i, rows in share.items():
        w = weights(specs[i], m)
        for book, a, part in rows:
            W[book][a:a + E.YEAR] += part * w[a:a + E.YEAR]
    out = {"one": W["one"], "five": sum(W[k] for k in kinds) / len(kinds), "crowd": W["crowd"],
           "cut": sum(W[k] * cutting(T.lead(W[k], m)[1], starts)[:, None] for k in kinds) / len(kinds)}
    return out, {**{k: float(np.mean(v)) for k, v in used.items()}, "cut": float(np.mean(used["five"]))}, start


def judge(W, m, a):
    x, ahead = (v[a:] for v in T.lead(W, m))
    x = x + E.idle(E.daily(W, m.returns)[1], m.cash)[a:]
    z = float(ahead.mean() / ahead.std() * math.sqrt(len(ahead)))
    two = E.stats(E.daily(W, m.returns, 2 * E.COST)[0][a:])["yearly"]
    ok, said = checks.beats_spy(x, m.yardstick()[a:], m.cash[a:])
    good = int(sum(q.mean() > 0 for q in np.array_split(ahead, 4)))
    half = int(np.searchsorted(m.prices.index[a:], np.datetime64("2016-01-01")))
    return {"checks": [{"check": "costs", "ok": bool(two > 0), "got": two}, {"check": "luck", "ok": bool(checks.tail(z) <= NEED), "got": checks.tail(z), "z": z},
                       {"check": "spy", "ok": ok, **said}, {"check": "eras", "ok": good >= 3, "got": good}],
            "stats": E.stats(x), "halves": [float(E.sharpe(x[:half])), float(E.sharpe(x[half:]))], "ahead": float(ahead.mean() * E.YEAR)}, x


def better(new, old):
    return all(n > o for n, o in zip(new["halves"], old["halves"])) and new["ahead"] > old["ahead"]


def main():
    m = run.prices(False)
    if m.name != A.FULL:
        raise SystemExit("The older prices are missing, so this would not be the same test.")
    pool = A.unbred(A.history(Store(), m))[:POOL]
    r = m.research()
    W, used, a = books([p["spec"] for p in pool], [p["island"] for p in pool], r)
    got = {k: judge(w, r, a) for k, w in W.items()}
    res = {k: v[0] for k, v in got.items()}
    ready = sorted((k for k in res if k != "one" and better(res[k], res["one"])), key=lambda k: res[k]["checks"][1]["got"])
    spy, x = r.yardstick()[a:], got["five"][1]
    pts = np.linspace(0, len(x) - 1, 90).astype(int)
    line = lambda v: [round(float(q), 4) for q in np.cumprod(1 + v)[pts]]
    said = {**res["five"], "spy": E.stats(spy), "unit": "strategies", "levels": {k: {"n": round(used[k]), "ahead": res[k]["ahead"]} for k in NAMES}, "recipes": res,
            "switch": ready[0] if ready else None, "ideas": len(pool), "from": str(r.prices.index[a].date()), "line": line(x), "spy_line": line(spy)}
    publish("teams", "Five teams instead of one", list(NAMES.values()), "Gain over similar names per year, after fees", lambda opened: {**said, "sealed": opened})


if __name__ == "__main__":
    main()
