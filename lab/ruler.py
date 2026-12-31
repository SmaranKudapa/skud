"""Is Skud's own measuring stick straight? A test of the tests, not of an idea.

Written down on 31 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Why now     Of 26 strategies that passed every research check and had their sealed years opened, not one passed. They had looked 3.6 standard errors better than luck, and came out at -0.3 on average. And strategies made at random look too good: those that choose among ten broad
            funds score 1.7 on average, and one in four is above 2.3, where luck alone allows one in a hundred. Luck can't do that, so the stick is suspected.
Suspicion   The luck check (engine.shuffled) hands a strategy's positions to random names of the same kind. But a strategy that may only buy ten hand-picked funds (SPY, QQQ ...) is compared with ALL funds of that kind. So the list, made by us with hindsight, is counted as skill.
            Second suspicion: always holding calm or strong things for eighteen years looks like skill, although no decision was made.
Three sticks
  now       as it is today
  list      random names only from the strategy's own list
  choices   the lead over holding the strategy's own average mix all the time (every name with its average weight), after costs. Only decisions count, a steady taste earns nothing. Its score is mean / standard error.
Part 1      Blind strategies: names are ranked by made-up noise that knows nothing. 120 for each list, with days held and number of picks drawn at random. A straight stick gives a score of 0 on average and lets 5% above 1.64.
Part 2      Foresight: 700 of Skud's own random strategies (never bred from results, drawn by their fingerprint), scored on 2005 to 2013 and again on 2014 to 2022. Which stick's early score says most about the later years? Both later scores ("list" and "choices") are shown.
Decision, fixed now
  "list" replaces "now" in the checks if, in any list, more than 10% of blind strategies are above 1.64 on the old stick, and no list is above 10% on the new one.
  "choices" is only shown, unless its foresight is at least 0.10 better (rank correlation with the later "choices" score) than that of "list". Then it is added as a second bar, in a change of its own.
The sealed years (2023 on) are not read here at all.

Prices: Alpaca and Tiingo, never saved.
"""
import json
import math
import sys

import numpy as np

from skud import engine as E, market
from skud.store import ROOT, now
from skud.strategy import weights

BLIND, OWN, DRAWS, SPLIT, HIGH = 120, 700, 200, "2014-01-01", 1.64
LISTS = ["all", *market.POOLS]


def inside(names, pool):
    """Which names a strategy may buy."""
    return np.array([pool == "all" or n in market.POOLS[pool] for n in names])


def listed(groups, names, pool):
    """The kinds, split again into what is on the strategy's list and what isn't."""
    return np.asarray(groups) * 2 + inside(names, pool)


def score(x, held, turn, R, seed, groups):
    null, _ = E.shuffled(held, turn, R, DRAWS, seed, groups=groups)
    return float((E.sharpe(x) - null.mean()) / null.std()) if null.std() > 0 else 0.0


def choices(x, held, R):
    d = x - (held.mean(0) * R).sum(1)
    return float(d.mean() / d.std() * math.sqrt(len(d))) if d.std() > 0 else 0.0


def sticks(W, m, pool, seed, a=0, b=None):
    """The three scores on the days from a to b."""
    x, held, turn = E.daily(W, m.returns)
    x, held, turn, R = x[a:b], held[a:b], turn[a:b], m.control[a:b]
    if (held.sum(1) > 0).sum() < 250:
        return None
    return {"now": score(x, held, turn, R, seed, m.groups), "list": score(x, held, turn, R, seed, listed(m.groups, list(m.prices.columns), pool)), "choices": choices(x, held, R)}


def blind(m, pool, g):
    """Weights from noise. The noise changes slowly for some and quickly for others, like real scores do."""
    T, N = m.returns.shape
    ok = np.isfinite(m.prices.to_numpy()) & inside(m.prices.columns, pool)
    hold, top, keep = int(g.choice([1, 3, 5, 10, 21, 42])), int(g.choice([2, 3, 5, 8])), float(g.choice([0, .9, .99]))
    W, s = np.zeros((T, N)), g.standard_normal(N)
    for t in range(0, T, hold):
        s = keep * s + math.sqrt(1 - keep ** 2) * g.standard_normal(N)
        c = np.flatnonzero(ok[t])
        W[t:t + hold, c[np.argsort(-s[c])[:top]]] = 1 / top
    return W


def told(rows, k):
    z = np.array([r[k] for r in rows])
    return {"n": len(z), "mean": round(float(z.mean()), 2), "spread": round(float(z.std()), 2), "high": round(float((z > HIGH).mean()), 3)}


def ranks(x):
    return np.argsort(np.argsort(x)).astype(float)


def foresight(rows):
    out = {}
    for k in ("now", "list", "choices"):
        early = np.array([r["early"][k] for r in rows])
        out[k] = {"top": round(float(np.mean(early[early >= np.quantile(early, .9)])), 2)}
        for later in ("list", "choices"):
            z = np.array([r["late"][later] for r in rows])
            out[k][later] = {"tie": round(float(np.corrcoef(ranks(early), ranks(z))[0, 1]), 3), "best tenth later": round(float(z[early >= np.quantile(early, .9)].mean()), 2), "all later": round(float(z.mean()), 2)}
    return out


def study(m, specs, many=BLIND, say=print):
    m = m.research()
    g, part1 = np.random.default_rng(31), {}
    for pool in LISTS:
        rows = [r for i in range(many) if (r := sticks(blind(m, pool, g), m, pool, 1000 + i))]
        part1[pool] = {k: told(rows, k) for k in ("now", "list", "choices")}
        say(pool, part1[pool], flush=True)
    cut, rows = int(m.prices.index.searchsorted(np.datetime64(SPLIT))), []
    for i, s in enumerate(specs):
        W = weights(s, m)
        a, b = sticks(W, m, s["pool"], i, 0, cut), sticks(W, m, s["pool"], i, cut)
        if a and b:
            rows.append({"early": a, "late": b})
        if i % 50 == 49:
            say(i + 1, "of", len(specs), flush=True)
    part2 = foresight(rows)
    crooked = [p for p, v in part1.items() if v["now"]["high"] > .10]
    bent = [p for p, v in part1.items() if v["list"]["high"] > .10]
    return {"at": now(), "blind": part1, "own": len(rows), "foresight": part2, "crooked": crooked, "still": bent, "change": bool(crooked) and not bent,
            "second": part2["choices"]["choices"]["tie"] - part2["list"]["choices"]["tie"] >= .10}


def mine(path=ROOT / "data" / "attempts.jsonl"):
    """Skud's own strategies that owe nothing to earlier results, in an order that means nothing."""
    seen = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        if r["from"] == "random" and r["spec"].get("pool") in LISTS:
            seen[r["id"]] = r["spec"]
    return [seen[i] for i in sorted(seen)[:OWN]]


def main():
    out = study(market.alpaca(), mine())
    (ROOT / "data" / "ruler.json").write_text(json.dumps(out, indent=1))
    (ROOT / "site" / "ruler.json").write_text(json.dumps(out))
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
