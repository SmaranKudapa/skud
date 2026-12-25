"""Stocks that are bid up every night and sold every day.

Written down on 24 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Source              Akbas, Boehmer, Jiang and Koch, "Overnight returns, daytime reversals, and future stock returns", Journal of Financial Economics, 2022. Also Lou, Polk and Skouras (2019, and a new paper on the whole
                    market in 2026): different people trade at night and by day, and their tug of war lasts for months.
Why it might work   Day traders who sell against every rise at the open may push too hard. Stocks with unusually many such days did better the month after.
Why it might not    It is public since 2022, and part of it was betting against the other end.
Signal              A day counts if the stock opened above the last close and then closed below its open. Score: the share of such days in the last 21, divided by the share in the 250 days before those (at least 120).
Trade               Each day 1/21 of the money goes into the 50 highest scores, held 21 days.
Also shown          The 50 lowest scores, and the same score for the opposite day: opened lower and then rose.
Everything else     As in ranked.py.
"""
import numpy as np
import pandas as pd

from . import ranked


def often(day):
    """The share of the last 21 days on which it happened, against the share before."""
    now, before = day.rolling(21, min_periods=18).mean(), day.shift(21).rolling(250, min_periods=120).mean()
    return (now / before.where(before > 0)).to_numpy(float)


def make(years, y):
    o, c = years[y]["open"], years[y]["close"]
    night, daytime = o / c.shift(1) - 1, c / o - 1
    known = night.notna() & daytime.notna()
    war = ((night > 0) & (daytime < 0)).astype(float).where(known)
    other = ((night < 0) & (daytime > 0)).astype(float).where(known)
    a, b = ranked.span(c.index, y)
    s = often(war)
    return {"best": ranked.layers(s, a, b, 21), "worst": ranked.layers(s, a, b, 21, best=False), "other": ranked.layers(often(other), a, b, 21)}


if __name__ == "__main__":
    ranked.run("tugofwar", "Bid up at night, sold by day", {"best": "Far more often than usual", "worst": "Far less often", "other": "The other way round"}, make)
