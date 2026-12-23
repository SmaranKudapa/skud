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

Prices: Tiingo, never saved.
"""
import os

import pandas as pd

from . import clock as C, timing as T
from .insiders import publish

START, REACH, GAP, LAST = "2003-01-02", 8, 0.02, 6


def holding(close):
    """{name: days held} for each version. close: columns spy and tlt."""
    out = {k: pd.DataFrame(0.0, close.index, close.columns) for k in ("close", "stocks", "bonds", "all")}
    months = [g for _, g in close.groupby(close.index.to_period("M"))]
    for before, m in zip(months, months[1:-1]):                                                 # the newest month isn't over
        if len(m) < 15:
            continue
        gain = m.iloc[-LAST] / before.iloc[-1] - 1
        gap, worse = gain["spy"] - gain["tlt"], "tlt" if gain["spy"] > gain["tlt"] else "spy"
        held = m.index[-LAST + 2:]
        for k in (["all", "stocks" if worse == "spy" else "bonds"] if abs(gap) >= GAP else ["close"]):
            out[k].loc[held, worse] = 1
    return out


def main():
    key = os.environ["TIINGO_KEY"].strip()
    close = pd.concat({k: T.tiingo(k, key, "2002-06-01") for k in ("spy", "tlt")}, axis=1).dropna()
    h = holding(close)
    names = {"close": "Less than 2% apart", "stocks": "Stocks did worse", "bonds": "Bonds did worse", "all": "Either"}
    publish("monthend", "Pension funds at the end of the month", list(names.values()), "What the one that did worse then made in four days, compared with usual",
            lambda o: {**C.judge(h["all"], close, close["spy"], START, REACH, o), "unit": "months", "levels": {k: C.seen(h[k], close, START) for k in names}})


if __name__ == "__main__":
    main()
