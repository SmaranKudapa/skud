"""For ideas about WHEN to hold a fund, such as the week after a debt auction.

Is it luck? Whether the days held did better than the others, measured against how much such days swing.
"""
import numpy as np
import pandas as pd

from skud import bills, checks, engine as E

COST, SEALED = 0.001, pd.Timestamp("2023-01-01")


def spells(pos):
    """(first row, last row + 1, column) of every unbroken stretch of holding."""
    out = []
    for c in range(pos.shape[1]):
        edge = np.diff(np.concatenate([[0], (pos[:, c] > 0).astype(int), [0]]))
        out += [(a, b, c) for a, b in zip(np.flatnonzero(edge == 1), np.flatnonzero(edge == -1))]
    return np.array(out, int).reshape(-1, 3)


def luck(pos, x):
    """p of the gain, from every day's (position less its average) x (return less its average) and how much that swings.
    Until 31 December 2026 the same days were moved to other times instead. Blind rules that hold in wild weeks or on busy days (a Fed day swings twice as much as its neighbours) passed 6 to 11 times too often that way."""
    d = ((pos - pos.mean(0)) * (x - x.mean(0))).sum(1)
    return float(checks.tail(d.mean() / d.std() * np.sqrt(len(d)))) if d.std() > 0 else 1.0


def judge(pos, close, spy, start, reach=None, opened=None, cost=COST, cash=None, late=.05, need=.01, strict=False):
    """pos: 1 on the days whose return is earned. close: the funds' prices. spy: closes. cash: rates from skud.bills, paid on idle money. reach isn't used any more.
    late: how small p must be in the hidden years. need: the same for the research years. New experiments pass ranked.bar(id).
    strict: tests written from the evening of 31 December 2026 on pass True, and are judged by the harder fundmill.luck."""
    from .fundmill import luck as harder
    days = close.dropna().index.intersection(spy.index)
    days = days[days >= start]
    r, s, p = close.loc[days].pct_change().fillna(0), spy[days].pct_change().fillna(0), pos.reindex(days).fillna(0)

    def test(keep, limit):
        a, b, m = p[keep].to_numpy(float), r[keep].to_numpy(), s[keep].to_numpy()
        x = b - b.mean(0)
        gain, fee = (a * x).sum(1), np.abs(np.diff(a, axis=0, prepend=0)).sum(1) * cost
        idle = None if cash is None else bills.daily(cash, days[keep])
        own, q = (a * b).sum(1) - fee, (harder if strict else luck)(a, x)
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
