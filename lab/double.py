"""Does it pay to hold double-speed Nasdaq while the market is rising, and step aside when it isn't?

Written down on 23 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Why it might work   Big falls tend to come once a market is already below its long-run average. "Leverage for the Long Run" (Gayed and Bilello, 2016)
                    found that borrowing only above it beat holding on. With Nasdaq funds it is one of the most popular rules online.
Why it might not    The Nasdaq was the great winner of these years, which nobody knew beforehand, and sideways markets make the rule buy high and
                    sell low again and again.
Signal              QQQ closes above its 200-day average.
Trade               Decided at the close, done at the next one. Hold QLD, which moves about twice as much as QQQ each day; otherwise short government
                    bills. Costs 0.1% each way.
Checks              costs, luck (the same in and out at other times, p <= 1%, so just holding a winner proves nothing), SPY, eras. July 2006 to 2022.
Hidden years        2023 on, opened once and only on a pass: p <= 1% and the SPY rule again.
Also shown          What the rule added a year over simply holding the same fund: for QLD, for SSO (twice SPY, using SPY's average), and for TQQQ (three
                    times QQQ, from 2010).

Prices: Tiingo, never saved. Bill rates: US Treasury.
"""
import os

import numpy as np
import pandas as pd

from skud import bills, engine as E

from . import clock as C, timing as T
from .insiders import publish

START, AVERAGE, LATE = "2006-07-03", 200, .01
FUNDS = {"qld": "qqq", "sso": "spy", "tqqq": "qqq"}


def rising(index, days):
    """1 on days whose return is earned."""
    return pd.Series(T.position(index > index.rolling(AVERAGE).mean(), days), days)


def added(pos, fund, rates):
    d = pos.index[(pos.index >= START) & (pos.index < C.SEALED)].intersection(fund.dropna().index)
    r, p = fund[d].pct_change().fillna(0).to_numpy(), pos[d].to_numpy()
    own = p * r + (1 - p) * bills.daily(rates, d) - np.abs(np.diff(p, prepend=0)) * C.COST
    return {"n": len(d), "ahead": E.stats(own)["yearly"] - E.stats(r)["yearly"], "yearly": E.stats(own)["yearly"], "holding": E.stats(r)["yearly"], "drop": E.stats(own)["worst_drop"], "holding_drop": E.stats(r)["worst_drop"]}


def main():
    key, rates = os.environ["TIINGO_KEY"].strip(), bills.rates()
    p = {s: T.tiingo(s, key, "2003-01-01") for s in ("spy", "qqq", *FUNDS)}
    pos = {f: rising(p[i], p[f].index) for f, i in FUNDS.items()}
    publish("double", "Double-speed Nasdaq, only while rising", ["Nasdaq, double", "S&P 500, double", "Nasdaq, triple"], "What stepping aside added a year over just holding the same fund",
            lambda o: {**C.judge(pos["qld"].to_frame("qld"), p["qld"].to_frame("qld"), p["spy"], START, None, o, cash=rates, late=LATE), "unit": "days", "levels": {f: added(pos[f], p[f], rates) for f in FUNDS}})


if __name__ == "__main__":
    main()
