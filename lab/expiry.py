"""Do stocks rise in the week when monthly options run out?

Written down on 23 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Why it might work   Dealers who sold options hold stock bets to protect themselves, and must unwind them as the options run out on the third Friday.
                    Stivers and Sun (2013) found big companies did better in those weeks.
Why it might not    Their data end in 2008, and options now run out every day.
Signal              The week of the third Friday of the month. Known years ahead.
Trade               Buy SPY at the last close before that week, sell at the close of the third Friday (or the day before, if that Friday is a holiday).
                    Costs 0.1% each way.
Checks              costs, luck (each week moved by up to 10 days at random, p <= 1%), SPY, eras. 2003 to 2022.
Hidden years        2023 on, opened once and only on a pass: p <= 1% and the SPY rule again.
Also shown          The week after.

Prices: Tiingo, never saved. Bill rates: US Treasury.
"""
import os

import pandas as pd

from skud import bills

from . import clock as C, timing as T
from .insiders import publish

START, REACH, LATE = "2003-01-02", 10, .01


def week(days, later=0):
    """1 on every trading day of the week with the third Friday, or of a week that many weeks later."""
    monday = days - pd.to_timedelta(days.dayofweek, unit="D") - pd.Timedelta(weeks=later)
    friday = monday + pd.Timedelta(days=4)
    return pd.DataFrame({"spy": ((friday.day >= 15) & (friday.day <= 21)).astype(float)}, days)


def main():
    spy, rates = T.tiingo("spy", os.environ["TIINGO_KEY"].strip(), "2002-01-01"), bills.rates()
    now_, after, close = week(spy.index), week(spy.index, 1), spy.to_frame("spy")
    publish("expiry", "The week options run out", ["That week", "The week after"], "What SPY did, compared with a usual week",
            lambda o: {**C.judge(now_, close, spy, START, REACH, o, cash=rates, late=LATE), "unit": "weeks", "levels": {"week": C.seen(now_, close, START), "after": C.seen(after, close, START)}})


if __name__ == "__main__":
    main()
