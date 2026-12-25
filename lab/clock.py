"""For ideas about WHEN to hold a fund, such as the week after a debt auction.

Is it luck? The same days in the market, moved. For things that happen every month, each spell is moved on its own by a few days at random.
For things that come and go, all of them are moved together by the same random stretch, so that clusters stay clusters.
"""
import numpy as np
import pandas as pd

from skud import bills, checks, engine as E

COST, SEALED, TRIES = 0.001, pd.Timestamp("2023-01-01"), 20000


def spells(pos):
    """(first row, last row + 1, column) of every unbroken stretch of holding."""
    out = []
    for c in range(pos.shape[1]):
        edge = np.diff(np.concatenate([[0], (pos[:, c] > 0).astype(int), [0]]))
        out += [(a, b, c) for a, b in zip(np.flatnonzero(edge == 1), np.flatnonzero(edge == -1))]
    return np.array(out, int).reshape(-1, 3)


def luck(pos, x, reach=None, seed=0):
    """p of the gain. x: returns less each fund's own average. reach: how far single spells may move, or None to move all together."""
    gain, n = float((pos * x).sum()), len(x)
    if reach is None:
        fake = np.array([float((np.roll(pos, k, axis=0) * x).sum()) for k in range(125, n - 125)])
    else:
        s, g = spells(pos), np.random.default_rng(seed)
        total = np.vstack([np.zeros(x.shape[1]), np.cumsum(x, 0)])
        low, high = np.maximum(-s[:, 0], -reach), np.minimum(n - s[:, 1], reach)
        move = g.integers(low, high + 1, (TRIES, len(s)))
        fake = (total[s[:, 1] + move, s[:, 2]] - total[s[:, 0] + move, s[:, 2]]).sum(1)
    return float((1 + (fake >= gain - 1e-12).sum()) / (1 + len(fake)))


def judge(pos, close, spy, start, reach=None, opened=None, cost=COST, cash=None, late=.05, need=.01):
    """pos: 1 on the days whose return is earned. close: the funds' prices. spy: closes. cash: rates from skud.bills, paid on idle money.
    late: how small p must be in the hidden years. need: the same for the research years. New experiments pass ranked.bar(id)."""
    days = close.dropna().index.intersection(spy.index)
    days = days[days >= start]
    r, s, p = close.loc[days].pct_change().fillna(0), spy[days].pct_change().fillna(0), pos.reindex(days).fillna(0)

    def test(keep, limit):
        a, b, m = p[keep].to_numpy(float), r[keep].to_numpy(), s[keep].to_numpy()
        x = b - b.mean(0)
        gain, fee = (a * x).sum(1), np.abs(np.diff(a, axis=0, prepend=0)).sum(1) * cost
        idle = None if cash is None else bills.daily(cash, days[keep])
        own, q = (a * b).sum(1) - fee, luck(a, x, reach)
        own = own if idle is None else own + idle * np.maximum(1 - a.sum(1), 0)
        ok, said = checks.beats_spy(own, m, idle)
        two, good = E.stats(own - fee)["yearly"], int(sum(k.mean() > 0 for k in np.array_split(gain, 4)))
        return {"checks": [{"check": "costs", "ok": bool(two > 0), "got": two}, {"check": "luck", "ok": bool(q <= limit), "got": q, "need": limit}, {"check": "spy", "ok": ok, **said},
                           {"check": "eras", "ok": good >= 3, "got": good}], "stats": E.stats(own), "spy": E.stats(m), "held": float(a.sum(1).mean())}
    res = {**test(days < SEALED, need), "sealed": opened, "from": str(days[0].date())}
    if all(c["ok"] for c in res["checks"]) and opened is None:
        t = test(days >= SEALED, late)
        res["sealed"] = {**t, "ok": bool(t["checks"][1]["ok"] and t["checks"][2]["ok"])}
    return res


def seen(pos, close, start):
    """For looking only: the average gain of each spell, less what the fund usually makes in as many days. Hidden years left out."""
    days = close.dropna().index
    days = days[(days >= start) & (days < SEALED)]
    r = close.loc[days].pct_change().fillna(0).to_numpy()
    x, p = r - r.mean(0), pos.reindex(days).fillna(0).to_numpy(float)
    got = [x[a:b, c].sum() for a, b, c in spells(p)]
    return {"n": len(got), "ahead": float(np.mean(got)) if got else 0.0}


def window(days, at, first, last, column):
    """Holds from `first` to `last` trading days after each date in `at` (0 is the day itself, or the first trading day after it)."""
    p = pd.DataFrame(0.0, days, [column])
    for i in days.searchsorted(pd.DatetimeIndex(at)):
        if i < len(days):
            p.iloc[max(i + first, 0):max(i + last + 1, 0)] = 1
    return p
