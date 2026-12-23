"""Do stocks do better around a new moon than around a full moon?

Written down on 23 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Why it might work   Two studies (Dichev and Janes; Yuan, Zheng and Zhu, about 2003 to 2006) found stock returns around new moons to be about twice
                    those around full moons, in many countries, and put it down to mood.
Why it might not    There is no good reason for it. If this passes, it says more about the tests than about the moon.
Signal              The day is closer to a new moon than to a full moon. Dates come from the average lunar month, right to within a day.
Trade               Hold SPY on those days and cash on the others. Costs 0.1% each way.
Checks              costs, luck (each spell moved by up to 10 days at random, p <= 1%), SPY, eras. 2003 to 2022.
Hidden years        2023 on, opened once and only on a pass: p <= 5% and the SPY rule again.
Also shown          The days around full moons.

Prices: Tiingo, never saved.
"""
import os

import numpy as np
import pandas as pd

from . import clock as C, timing as T
from .insiders import publish

START, REACH, MONTH, NEW = "2003-01-02", 10, 29.530588, pd.Timestamp("2000-01-06 18:14")


def new(days):
    """1 on days closer to a new moon than to a full one. Taken at 21:00 UTC, about when US trading ends."""
    age = ((days + pd.Timedelta(hours=21) - NEW) / pd.Timedelta(days=1)).to_numpy() % MONTH
    return pd.DataFrame({"spy": (np.minimum(age, MONTH - age) < MONTH / 4).astype(float)}, days)


def main():
    spy = T.tiingo("spy", os.environ["TIINGO_KEY"].strip(), "2002-01-01")
    pos, close = new(spy.index), spy.to_frame("spy")
    publish("moon", "New moon, full moon", ["Around full moons", "Around new moons"], "What SPY did in each half of the lunar month, compared with usual",
            lambda o: {**C.judge(pos, close, spy, START, REACH, o), "unit": "moons", "levels": {"full": C.seen(1 - pos, close, START), "new": C.seen(pos, close, START)}})


if __name__ == "__main__":
    main()
