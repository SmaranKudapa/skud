"""When worried people look up recessions, has the market already fallen too far?

Written down on 23 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Why it might work   A study of Google searches for words like "recession" ("The Sum of All FEARS", Da, Engelberg and Gao, 2015) found stocks dip as
                    worried searches jump and win it back within days. Wikipedia readers may show the same.
Why it might not    That study ends in 2011, and real trouble also makes people read about recessions.
Measure             Readers of 14 Wikipedia pages about hard times, each against the median of the same weekday in the 8 weeks before. The middle
                    page counts, so a school project about one of them doesn't matter.
Signal              The reading is among the highest 5% of the last 365 days.
Trade               Counts come out the day after. Decide at that day's close, buy SPY at the next, hold 5 trading days after the last such reading.
                    Costs 0.1% each way.
Checks              costs, luck (all readings moved together to other dates, p <= 1%), SPY, eras. September 2016 to 2022.
Hidden years        2023 on, opened once and only on a pass: p <= 5% and the SPY rule again.
Also shown          The same after the calmest 5% of days.

Page views: Wikimedia. Prices: Tiingo, never saved.
"""
import os
import time

import pandas as pd

from . import clock as C, timing as T
from .attention import views
from .insiders import publish

PAGES = ["Recession", "Great Recession", "Economic depression", "Financial crisis", "Stock market crash", "Unemployment", "Unemployment benefits", "Bankruptcy", "Layoff", "Foreclosure",
         "Bank run", "Economic collapse", "Market trend", "List of stock market crashes and bear markets"]
START, HOLD, TOP = "2016-09-15", 5, 0.95


def reading(v):
    """How much more these pages are read than usual, as one number a day."""
    usual = v.groupby(v.index.day_of_week, group_keys=False).apply(lambda g: g.shift(1).rolling(8, min_periods=6).median()).sort_index()
    return (v / usual).median(axis=1).dropna()


def holding(flag, days, hold=HOLD):
    """flag: True on days with an extreme reading. Known a day later, bought at the close after that."""
    known = flag.astype(float)
    known.index += pd.Timedelta(days=1)
    at = pd.Series(0.0, days)
    i = days.searchsorted(known.index[known > 0])                                              # the first close that could know
    at.iloc[i[i < len(days)]] = 1
    return at.rolling(hold, min_periods=1).max().shift(2).fillna(0).to_frame("spy")


def main():
    last, got = pd.Timestamp.now(tz="UTC").tz_localize(None).normalize() - pd.Timedelta(days=1), {}
    for p in PAGES:
        s = views(p.replace(" ", "_"), last)
        if s is not None:
            got[p] = pd.Series(s)
        time.sleep(1)
    v = pd.DataFrame(got)
    v.index = pd.to_datetime(v.index)
    r = reading(v.sort_index())
    rank = r.rolling("365D", min_periods=300).rank(pct=True).dropna()
    print(v.shape[1], "pages,", r.index[0].date(), "to", r.index[-1].date(), "| highest readings", {str(k.date()): round(float(x), 2) for k, x in r[:"2022"].nlargest(6).items()})
    spy = T.tiingo("spy", os.environ["TIINGO_KEY"].strip(), "2015-01-01")
    worried, calm, close = holding(rank > TOP, spy.index), holding(rank <= 1 - TOP, spy.index), spy.to_frame("spy")
    publish("fear", "Reading up on recessions", ["Few readers", "Many readers"], "What SPY did in the days after, compared with usual",
            lambda o: {**C.judge(worried, close, spy, START, None, o), "unit": "spells", "levels": {"calm": C.seen(calm, close, START), "worried": C.seen(worried, close, START)}})


if __name__ == "__main__":
    main()
