"""Hold the stock market all year, and step into bonds for the last four days of a month in which bonds fell behind.

Written down on 31 December 2026, before this rule was run on any year. Nothing below may be changed after seeing a result.

Why         The end-of-the-month trade (monthend.py) held up in three separate stretches of years, but alone it is invested four days a month and can't earn what stocks earn. Somebody who owns stocks anyway needs only half of it: when stocks are
            the ones that fell behind, he already holds what is bought. When bonds did, funds with a fixed mix sell stocks and buy bonds, and he can do the same for four days. What he gains is what bonds do more than stocks in those days.
Rule        Always in stocks. At the sixth-last close of a month stocks are 2% or more ahead of long government bonds since the month began: sell the stocks at the next close, buy the bonds, and go back at the month's last close. The numbers are
            those of monthend.py. Four trades of 0.05% each time.
Known years 1987 to 2022, VFINX and VUSTX, the bond fund's interest spread over the days in which it was earned (monthend_old.py). To go on, all of: ahead of stocks at double costs, luck at most the lab's shared bar (ranked.py), more money than stocks alone AND
            a return for risk at least 5% higher (checks.beats_spy, "alone"), ahead in 3 of 4 stretches.
Luck        The same rule ending at a random other time of the month, as in monthend.py, so that "buy what fell" on any day is taken out.
Hidden      January 2023 on, SPY and TLT, opened once and only on a pass: luck at most 5%, and more money than SPY after costs.
Not blind   We know that the month's loser did better than usual in the hidden years as well (monthend.py, stocks and bonds together). We don't know how the two halves divide, or what stocks did in the days in which bonds were bought. The study
            (Harvey, Mazzoleni and Melone, 2025) covers 1997 to 2023. So a pass is weaker than it looks, and only new months can prove it.
Power       Hidden years: about 28 swaps. If one gains 0.6% and swings 2.5%, one chance in three.
Also shown  The gain before 1997 and since. What each side did on its own in those days.

Prices: Tiingo, never saved.
"""
import os

import numpy as np
import pandas as pd

from skud import checks, engine as E

from . import clock as C, monthend as M, monthend_old as O, payback as P, ranked, stale, timing as T
from .insiders import publish

START, MIDDLE, COST, LATE = "1987-01-02", "1997-01-01", .0005, .05


def table(close, start, end):
    """One row a month: what bonds made more than stocks from the fifth-last to the last close, really (first column) and with everything moved 5 to 16 trading days later. 0 if there was no swap. And the two sides on their own."""
    r, Q = close.pct_change().fillna(0), close.to_numpy()
    inside = (close.index >= start) & (close.index < end)
    x = np.vstack([np.zeros(2), np.cumsum((r - r[inside].mean()).to_numpy(), 0)])
    month, out, sides = close.index.to_period("M"), [], []
    last = [i for i in range(len(month) - 1) if month[i] != month[i + 1]]
    for a, b in zip(last, last[1:]):
        if b - a < 15 or b + 16 >= len(close) or not (inside[a + 1] and inside[b + 16]):
            continue
        row = []
        for later in [0, *range(5, 17)]:
            z = b + later                                                                          # the last day held. The signal is five closes earlier
            g = Q[z - 5] / Q[a + later] - 1
            go = g[0] - g[1] >= M.GAP
            made = x[z + 1] - x[z - 3]
            row.append(made[1] - made[0] if go else 0.0)
            if later == 0 and go:
                sides.append(made)
        out.append(row)
    return np.array(out), np.array(sides)


def money(close, start, end, cost=COST):
    """Daily results of the rule and of stocks alone."""
    r, Q, month = close.pct_change().fillna(0), close.to_numpy(), close.index.to_period("M")
    bonds = np.zeros(len(close))
    last = [i for i in range(len(month) - 1) if month[i] != month[i + 1]]
    for a, b in zip(last, last[1:]):
        g = Q[b - 5] / Q[a] - 1
        if b - a >= 15 and g[0] - g[1] >= M.GAP:
            bonds[b - 3:b + 1] = 1
    k = (close.index >= start) & (close.index < end)
    p, r = bonds[k], r[k].to_numpy()
    return p * r[:, 1] + (1 - p) * r[:, 0] - 2 * cost * np.abs(np.diff(p, prepend=0)), r[:, 0]


def judge(close, start, end, limit):
    g, sides = table(close, start, end)
    done, p = g[g[:, 0] != 0, 0], P.luck(g)
    own, spy = money(close, start, end)
    ok, said = checks.beats_spy(own, spy)
    two, parts = E.stats(money(close, start, end, 2 * COST)[0])["yearly"] - E.stats(spy)["yearly"], int(sum(k.mean() > 0 for k in np.array_split(g[:, 0], 4)))
    return {"checks": [{"check": "costs", "ok": bool(two > 0), "got": two}, {"check": "luck", "ok": bool(p <= limit), "got": p, "z": float(done.mean() / done.std() * len(done) ** .5), "need": limit},
                       {"check": "spy", "ok": bool(ok and said["how"] == "alone"), **said}, {"check": "eras", "ok": parts >= 3, "got": parts}], "stats": E.stats(own), "spy": E.stats(spy),
            "levels": {"all": {"n": len(done), "ahead": float(done.mean())}, "bonds": {"n": len(done), "ahead": float(sides[:, 1].mean())}, "stocks": {"n": len(done), "ahead": float(sides[:, 0].mean())}}}


def experiment(old, new, need, opened=None):
    a, z = pd.Timestamp(START), C.SEALED
    res = judge(old, a, z, need)
    for name, s, e in (("early", a, pd.Timestamp(MIDDLE)), ("late", pd.Timestamp(MIDDLE), z)):
        g = table(old, s, e)[0][:, 0]
        res["levels"][name] = {"n": int((g != 0).sum()), "ahead": float(g[g != 0].mean())}
    line = lambda q: [round(float(k), 4) for k in np.cumprod(1 + q)[np.linspace(0, len(q) - 1, 90).astype(int)]]
    own, spy = money(old, a, z)
    res |= {"unit": "swaps", "from": START, "sealed": opened, "line": line(own), "spy_line": line(spy)}
    if all(c["ok"] for c in res["checks"]) and opened is None:
        s = judge(new, z, new.index[-1], LATE)
        res["sealed"] = {**s, "ok": bool(s["checks"][1]["ok"] and s["stats"]["yearly"] > s["spy"]["yearly"])}
    return res


def main():
    key = os.environ["TIINGO_KEY"].strip()
    old = pd.concat({"spy": T.tiingo("vfinx", key, "1986-01-01"), "tlt": (1 + stale.split(O.fetch("vustx", key))[1]).cumprod()}, axis=1).dropna()
    new = pd.concat({k: T.tiingo(k, key, "2022-01-01") for k in ("spy", "tlt")}, axis=1).dropna()
    publish("swap", "Stocks, but bonds at some month-ends", ["What bonds made more than stocks", "Bonds, compared with usual", "Stocks, compared with usual", "Up to 1996", "From 1997"], "What a swap of four days brought, before costs",
            lambda opened: experiment(old[old.index < "2023-03-01"], new, ranked.bar("swap"), opened))


if __name__ == "__main__":
    main()
