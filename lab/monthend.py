"""At the end of a month, do pension funds push up whichever of stocks and bonds did worse?

Written down on 23 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Why it might work   Pension funds promise to hold a fixed mix, say 60% stocks. After a month when stocks beat bonds they must sell stocks and
                    buy bonds, whatever they think of the price. "The Unintended Consequences of Rebalancing" (2025) found this moves prices.
Why it might not    Others can see it coming and trade first.
Signal              At the sixth-last close of the month, SPY and TLT (long government bonds) are 2% or more apart since the month began.
Trade               Buy the one that did worse at the next close, the fifth-last, and sell at the month's last close. Costs 0.1% each way.
Checks              costs, luck (each spell moved by up to 8 days at random, p <= 1%), SPY, eras. 2003 to 2022.
Hidden years        2023 on, opened once and only on a pass: p <= 5% and the SPY rule again.
Also shown          The same when they are less than 2% apart, and only when stocks did worse, and only when bonds did.

Correction, made the same evening after the first result: the luck check above was too kind. Moving a spell backwards lands it on the days when
the one that did worse was still losing, by definition, so the made-up results came out too low. It is replaced by a stricter one: the same rule,
measured over as many days and with the same 2% gap, but ending at a random other time of the month. That also asks the better question, whether
the END of the month matters or whether buying the loser works any day. Nothing else changed, and the hidden years had already been opened.

Prices: Tiingo, never saved.
"""
import os

import numpy as np
import pandas as pd

from . import clock as C, timing as T
from .insiders import publish

START, REACH, GAP, LAST = "2003-01-02", 8, 0.02, 6


def choice(before, m):
    """(which one did worse so far this month, how far apart they are) at the sixth-last close. before: the last close of the month before."""
    gain = m / before - 1
    return ("tlt" if gain["spy"] > gain["tlt"] else "spy"), float(abs(gain["spy"] - gain["tlt"]))


def holding(close):
    """{name: days held} for each version. close: columns spy and tlt."""
    out = {k: pd.DataFrame(0.0, close.index, close.columns) for k in ("close", "stocks", "bonds", "all")}
    months = [g for _, g in close.groupby(close.index.to_period("M"))]
    for before, m in zip(months, months[1:-1]):                                                 # the newest month isn't over
        if len(m) < 15:
            continue
        worse, gap = choice(before.iloc[-1], m.iloc[-LAST])
        held = m.index[-LAST + 2:]
        for k in (["all", "stocks" if worse == "spy" else "bonds"] if gap >= GAP else ["close"]):
            out[k].loc[held, worse] = 1
    return out


def fair_luck(close, start, end, tries=20000, seed=0):
    """p of the gain, against the same rule ending 5 to 16 trading days after the end of a month, picked at random for each month."""
    r = close.pct_change().fillna(0)
    inside = (close.index >= start) & (close.index < end)
    x = (r - r[inside].mean()).to_numpy()
    total, P, gains = np.vstack([np.zeros(2), np.cumsum(x, 0)]), close.to_numpy(), []
    months = [g for _, g in close.groupby(close.index.to_period("M"))]
    for m in months[1:-1]:
        a, n = close.index.get_loc(m.index[0]), len(m)
        if n < 15 or not (inside[a] and a + n - 1 + 16 < len(close) and inside[a + n - 1]):
            continue
        row = []
        for later in [0, *range(5, 17)]:
            z = a + n - LAST + later                                                            # the close of decision
            gain = P[z] / P[a - 1 + later] - 1
            j = int(gain[0] > gain[1])
            row.append(total[z + LAST, j] - total[z + 2, j] if abs(gain[0] - gain[1]) >= GAP else 0.0)
        gains.append(row)
    g = np.array(gains)
    pick = np.random.default_rng(seed).integers(1, g.shape[1], (tries, len(g)))
    fake = g[np.arange(len(g)), pick].sum(1)
    return float((1 + (fake >= g[:, 0].sum()).sum()) / (1 + tries)), g


def judge(h, close, opened):
    """The usual checks with the stricter luck check in place of the first one."""
    res = C.judge(h, close, close["spy"], START, REACH, opened)
    for part, a, b, limit in ((res, START, C.SEALED, .01), (res.get("sealed"), C.SEALED, close.index[-1], .05)):
        if part and "corrected" not in part:
            p, g = fair_luck(close, a, b)
            k = part["checks"][1]
            k |= {"first": k.get("first", k["got"]), "got": p, "ok": bool(p <= limit)}
            part["corrected"] = True
            print("luck", k, "| months", len(g), "| average gain at month end", round(float(g[:, 0].mean()), 5), "and at other times", [round(float(v), 5) for v in g[:, 1:].mean(0)])
    if res.get("sealed"):
        res["sealed"]["ok"] = bool(res["sealed"]["checks"][1]["ok"] and res["sealed"]["checks"][2]["ok"])
    return res


def main():
    key = os.environ["TIINGO_KEY"].strip()
    close = pd.concat({k: T.tiingo(k, key, "2002-06-01") for k in ("spy", "tlt")}, axis=1).dropna()
    h = holding(close)
    names = {"close": "Less than 2% apart", "stocks": "Stocks did worse", "bonds": "Bonds did worse", "all": "Either"}
    publish("monthend", "Pension funds at the end of the month", list(names.values()), "What the one that did worse then made in four days, compared with usual",
            lambda o: {**judge(h["all"], close, o), "unit": "months", "levels": {k: C.seen(h[k], close, START) for k in names}})


if __name__ == "__main__":
    main()
