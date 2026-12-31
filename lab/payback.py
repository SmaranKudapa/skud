"""After the end of the month, does the one that had done better get its own back?

Written down on 31 December 2026, before this rule was run on any year. Nothing below may be changed after seeing a result.

Where from  Shaking the end-of-the-month trade (monthend_shake.py, years up to 2022 only) showed that the one bought there, the month's loser, then falls behind: 0.25% in the next month's first four days and 0.29% in its days 5 to 8. That is what the
            study says a push without news must do. So this idea was found on the years up to 2022, and they can't prove it. The hidden years can: nobody here has looked at the days AFTER a month's end there.
Not known   What the shake didn't show: how the OTHER one does, the month's winner, which is what somebody who can only buy would hold.
Signal      As in monthend.py: at the sixth-last close of a month, stocks and long government bonds are 2% or more apart since the month began.
Trade       At the month's last close buy the one that had done BETTER by the time of the signal. Sell at the 8th close of the next month. 0.05% each way. The rest of the time the money earns what short government bills pay.
Known years 1987 to 2022, VFINX and VUSTX, the bond fund's interest spread over the days in which it was earned (monthend_old.py). To go on: costs (double), luck at most 1%, ahead in 3 of 4 stretches.
            Luck: the same rule ending at a random other time of the month, as in monthend.py, so that "buy what rose" on any day is taken out.
Hidden      January 2023 on, SPY and TLT, opened once and only on a pass: luck at most 5% and ahead at double costs. No comparison with SPY's money, which a trade of eight days a month can't win. It is shown.
Also shown  Both trades together, for reading only: the loser for the last four days, the winner for the next eight, bills in between.
Power       Hidden years: about 33 trades. If the winner is 0.6% ahead and swings 3%, one chance in three. A no there proves little, a yes means something.

Prices: Tiingo, never saved. Bill rates: US Treasury.
"""
import os

import numpy as np
import pandas as pd

from skud import bills, engine as E

from . import clock as C, monthend as M, monthend_old as O, stale, timing as T
from .insiders import publish

START, HOLD, COST, NEED, LATE = "1987-01-02", 8, .0005, .01, .05


def table(close, start, end):
    """One row a month: gain of the trade less the fund's usual, really (first column) and with everything moved 5 to 16 trading days later. 0 if the two were less than 2% apart."""
    r, P = close.pct_change().fillna(0), close.to_numpy()
    inside = (close.index >= start) & (close.index < end)
    x = np.vstack([np.zeros(2), np.cumsum((r - r[inside].mean()).to_numpy(), 0)])
    month, out, when = close.index.to_period("M"), [], []
    last = [i for i in range(len(month) - 1) if month[i] != month[i + 1]]
    for a, b in zip(last, last[1:]):
        if b - a < 15 or b + 16 + HOLD >= len(close) or not (inside[a + 1] and inside[b + 16 + HOLD]):
            continue
        row = []
        for later in [0, *range(5, 17)]:
            z = b + later                                                                          # the close of buying. The signal is five closes earlier
            g = P[z - 5] / P[a + later] - 1
            j = int(g[1] > g[0])
            row.append(x[z + 1 + HOLD, j] - x[z + 1, j] if abs(g[0] - g[1]) >= M.GAP else 0.0)
        out.append(row)
        when.append(b)
    return np.array(out), when


def luck(g, tries=20000, seed=0):
    pick = np.random.default_rng(seed).integers(1, g.shape[1], (tries, len(g)))
    return float((1 + (g[np.arange(len(g)), pick].sum(1) >= g[:, 0].sum()).sum()) / (1 + tries))


def days_held(close, both=False):
    h = pd.DataFrame(0.0, close.index, close.columns)
    month, P = close.index.to_period("M"), close.to_numpy()
    last = [i for i in range(len(month) - 1) if month[i] != month[i + 1]]
    for a, b in zip(last, last[1:]):
        if b - a < 15:
            continue
        g = P[b - 5] / P[a] - 1
        if abs(g[0] - g[1]) >= M.GAP:
            h.iloc[b + 1:b + 1 + HOLD, int(g[1] > g[0])] = 1
            if both:
                h.iloc[b - 3:b + 1, int(g[0] > g[1])] = 1
    return h


def money(close, start, end, cash, both=False):
    h, r = days_held(close, both), close.pct_change().fillna(0)
    k = (close.index >= start) & (close.index < end)
    pos, idle = h[k].to_numpy(), bills.daily(cash, close.index[k])
    x = (pos * r[k].to_numpy()).sum(1) - np.abs(np.diff(pos, axis=0, prepend=0)).sum(1) * COST + idle * (1 - pos.sum(1))
    return x, r[k].iloc[:, 0].to_numpy()


def judge(close, start, end, cash, limit):
    g, _ = table(close, start, end)
    done, p = g[g[:, 0] != 0, 0], luck(g)
    two, parts = float(done.mean() - 4 * COST), int(sum(k.mean() > 0 for k in np.array_split(g[:, 0], 4)))
    own, spy = money(close, start, end, cash)
    return {"checks": [{"check": "costs", "ok": two > 0, "got": two}, {"check": "luck", "ok": p <= limit, "got": p, "need": limit}, {"check": "eras", "ok": parts >= 3, "got": parts}], "stats": E.stats(own), "spy": E.stats(spy),
            "levels": {"all": {"n": len(done), "ahead": float(done.mean())}}, "z": float(done.mean() / done.std() * len(done) ** .5)}


def experiment(old, new, cash, opened=None):
    """old: VFINX and VUSTX, new: SPY and TLT, both with columns spy and tlt."""
    res = judge(old, pd.Timestamp(START), C.SEALED, cash, NEED)
    res |= {"unit": "months", "from": START, "sealed": opened}
    if all(c["ok"] for c in res["checks"]) and opened is None:
        s = judge(new, C.SEALED, new.index[-1], cash, LATE)
        res["sealed"] = {**s, "ok": bool(s["checks"][0]["ok"] and s["checks"][1]["ok"])}
        for name, c, a, b in (("1987 to 2022", old, pd.Timestamp(START), C.SEALED), ("since 2023", new, C.SEALED, new.index[-1])):
            x, spy = money(c, a, b, cash, True)
            print(f"::notice::BOTH TRADES {name}: a year {E.stats(x)['yearly']:.3f}, worst fall {E.stats(x)['worst_drop']:.3f}, for its risk {E.stats(x)['sharpe']:.2f} | stocks alone {E.stats(spy)['yearly']:.3f}, {E.stats(spy)['worst_drop']:.3f}, {E.stats(spy)['sharpe']:.2f}")
    return res


def main():
    key = os.environ["TIINGO_KEY"].strip()
    old = pd.concat({"spy": T.tiingo("vfinx", key, "1986-01-01"), "tlt": (1 + stale.split(O.fetch("vustx", key))[1]).cumprod()}, axis=1).dropna()
    new = pd.concat({k: T.tiingo(k, key, "2022-01-01") for k in ("spy", "tlt")}, axis=1).dropna()
    publish("payback", "After the end of the month", ["The month's winner, eight days"], "What the one that had done better then made in eight days, compared with usual", lambda opened: experiment(old[old.index < "2023-03-01"], new, bills.rates(), opened))


if __name__ == "__main__":
    main()
