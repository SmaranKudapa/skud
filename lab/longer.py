"""Do funds that copy a bond index push up long government bonds in the last days of every month?

Written down on 25 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Why it might work   A bond gets shorter every day, so a bond index does too, until it is put together afresh at the last close of the month: short bonds leave, new long ones join. Whoever has to match the index must then buy long bonds, at
                    any price. Hartley and Schwarz, "Predictable End-of-Month Treasury Returns" (2019): from 1990 to 2018 the 10-year bond made about 0.25% more than cash in the last three days of a month, in every stretch of five years. Soebhag,
                    Verwijmeren and Martinetti, "Buying Duration" (October 2026): the last day alone earns many times a usual day, more when the index has to stretch further, and part of it is given back afterwards.
Why it might not    The dates are known to everybody. The first study's prices are worked out from a curve, before costs, and overlap with most of our research years, so a pass there mainly says that a fund anybody can buy catches it.
Not the same as     monthend.py, which buys bonds only in months when they fell behind stocks (pension funds), or auctions.py (after new debt is sold, mostly mid-month). But monthend.py has already shown that long bonds did well at the end of 111 of
                    these months. So the other months are shown on their own below.
Trade               Buy TLT, a fund of long government bonds, at the fourth-last close of every month and sell at the last one: three days. The calendar is known years ahead. Idle money earns what short government bills pay.
Costs               0.05% each way, the lab's rule for new tests. auctions.py and monthend.py used 0.1%.
Checks              costs (double), luck (each spell moved by up to 10 days at random, with the bar in ranked.py), SPY, eras. 2003 to 2022.
Hidden years        2023 on, opened once and only on a pass: p <= 1% and the SPY rule again.
Also shown          The first three days of the next month, when some of it should be given back. And only the months in which monthend.py did not buy bonds.
Could it pass?      Asked beforehand (power.py): at 0.3% a month before costs, 58 times in 100. At 0.4%, 89.

Prices: Tiingo, never saved. Bill rates: US Treasury.
"""
import os

import pandas as pd

from skud import bills

from . import clock as C, monthend, ranked, timing as T
from .insiders import publish

START, REACH, HOLD, COST, LATE = "2003-01-02", 10, 3, .0005, .01


def ends(days):
    """(1 on the last three trading days of every month, 1 on the first three). The newest month isn't over, so its end is left out."""
    s = pd.Series(range(len(days)), days)
    month = s.groupby(days.to_period("M"))
    left, gone = month.transform("size") - month.cumcount() - 1, month.cumcount()
    over = days.to_period("M") < days[-1].to_period("M")
    return ((left < HOLD) & over).astype(float).to_frame("tlt"), (gone < HOLD).astype(float).to_frame("tlt")


def others(last, both):
    """Leaves out the months in which monthend.py bought bonds. both: closes of spy and tlt."""
    m = both.index.to_period("M")
    bought = set(m[monthend.holding(both)["bonds"]["tlt"].to_numpy() > 0])
    return last.mul((~last.index.to_period("M").isin(bought)).astype(float), axis=0)


def main():
    key, rates, need = os.environ["TIINGO_KEY"].strip(), bills.rates(), ranked.bar("longer")
    both = pd.concat({k: T.tiingo(k, key, "2002-06-01") for k in ("spy", "tlt")}, axis=1).dropna()
    tlt, (last, first) = both[["tlt"]], ends(both.index)
    show = {"last": last, "first": first, "others": others(last, both)}
    publish("longer", "Bond funds at the end of the month", ["The last three days", "The first three days after", "Last three, bonds not behind"], "What long government bonds did, compared with usual",
            lambda o: {**C.judge(last, tlt, both["spy"], START, REACH, o, cost=COST, cash=rates, late=LATE, need=need), "unit": "months", "levels": {k: C.seen(p, tlt, START) for k, p in show.items()}})


if __name__ == "__main__":
    main()
