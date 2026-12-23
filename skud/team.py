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


def lead(W, m):
    """Each day's gain over the average of the same kinds of names, after costs. It is zero on average if picking adds nothing."""
    x, held, _ = E.daily(W, m.returns)
    return x, x - (held * m.kind).sum(1)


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


def walk(specs, m):
    """Trades the recipe year by year without hindsight. m must be Market.research(). Returns (weights, first day traded, leads)."""
    leads = np.array([lead(weights(s, m), m)[1] for s in specs], np.float32)
    W, start, known = np.zeros(m.returns.shape), FIRST * E.YEAR, {}
    for a in range(start, len(W), E.YEAR):
        team = pick(leads, a)
        for i in team:
            if i not in known:
                known[i] = weights(specs[i], m)
            W[a:a + E.YEAR] += known[i][a:a + E.YEAR] / len(team)
    return W, start, leads
