"""The team: several decent strategies sharing one pot of money, tested and traded as one.

A single strategy has to be brilliant to stand out from luck. Ten decent ones that earn at different times are steadier together, so a
smaller edge shows. The trap is choosing the best of hundreds and then admiring them on the same years, which looks brilliant even when
there is nothing there. So the recipe is tested the way it would have been used:

  stand at the start of a year, pick the team using earlier years only, trade it for that year, move on a year, repeat.

Only ideas that were random or published can take part in that test. The rest were bred from results on these same years, so they have
already seen the answers. The recipe is fixed here, before any result: MOST members, no two alike, equal money.

The test is run when the pool of ideas has doubled, not every day, because each try is another chance to pass by luck.
"""
import math

import numpy as np

from . import engine as E
from .strategy import weights

MOST, ALIKE, FIRST, NEED = 8, 0.5, 4, 0.01
SIZES = [200, 400, 800, 1600]


def lead(W, m, kind=None):
    """Each day's gain over the average of the same kinds of names, after costs. It is zero on average if picking adds nothing.
    kind: what each name is compared with, if not all of its kind. See usual()."""
    x, held, _ = E.daily(W, m.returns)
    return x, x - (held * (m.kind if kind is None else kind)).sum(1)


def usual(s, m):
    """For a strategy that may only buy from one of our lists: the average of the names of the same kind ON that list. We picked the lists knowing how
    their names had done, and compared with all names that hindsight counted as skill: teams of blind strategies passed at 1% in 18% of cases (31 December 2026)."""
    from .checks import listed
    groups, out = np.asarray(listed(s, m)), np.zeros_like(m.returns)
    if np.array_equal(groups, m.groups):
        return m.kind
    alive = np.where(np.isfinite(m.prices.pct_change(fill_method=None).to_numpy()), m.returns, np.nan)
    for q in np.unique(groups):
        cols = np.flatnonzero(groups == q)
        n = np.isfinite(alive[:, cols]).sum(1)
        out[:, cols] = (np.nansum(alive[:, cols], 1) / np.maximum(n, 1))[:, None]
    return out


def pick(leads, upto):
    """The strongest so far, skipping any that move with one already in. leads: one row per idea."""
    past = leads[:, :upto]
    sd = past.std(1)
    score = np.where(sd > 0, past.mean(1) / np.where(sd > 0, sd, 1) * math.sqrt(upto), -9)
    team = []
    for i in np.argsort(-score):
        if len(team) == MOST or score[i] <= 1:
            break
        if all(np.corrcoef(past[i], past[j])[0, 1] < ALIKE for j in team):
            team.append(int(i))
    return team


def together(specs, m):
    return sum(weights(s, m) for s in specs) / len(specs)


def walk(specs, m, whole=False):
    """Trades the recipe year by year without hindsight. m must be Market.research(). Returns (weights, first day traded, leads), and with `whole`
    the team's own daily lead, every member compared with its own list."""
    kinds = {p: usual(s, m) for p, s in {s.get("pool", "all"): s for s in specs}.items()}
    leads = np.array([lead(weights(s, m), m, kinds[s.get("pool", "all")])[1] for s in specs], np.float32)
    W, start, known, parts = np.zeros(m.returns.shape), FIRST * E.YEAR, {}, {}
    for a in range(start, len(W), E.YEAR):
        team = pick(leads, a)
        for i in team:
            if i not in known:
                known[i] = weights(specs[i], m)
            part = parts.setdefault(specs[i].get("pool", "all"), np.zeros(W.shape))
            part[a:a + E.YEAR] += known[i][a:a + E.YEAR] / len(team)
    W = sum(parts.values(), W)
    ahead = E.daily(W, m.returns)[0]
    for p, part in parts.items():
        ahead = ahead - (E.daily(part, m.returns)[1] * kinds[p]).sum(1)
    return (W, start, leads, ahead) if whole else (W, start, leads)
