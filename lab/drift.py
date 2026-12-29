"""When stocks and bonds have drifted apart, do the funds that must put their mix right push up the one that fell behind, on any day of the month?

Written down on 29 December 2026, before any of this was run on real prices. Nothing below may be changed after seeing a result.

Why it might work   Many big funds promise to hold a fixed mix, say 60% stocks and 40% bonds, and act once it has strayed too far. Then they must sell the one that did well and buy the other, whatever they think of the price. Harvey, Mazzoleni and
                    Melone, "The Unintended Consequences of Rebalancing" (NBER 33554, 2025): from 1997 to 2023 stocks beat bonds by about 0.2% more than usual on the day after stocks had become unusually light in such a mix. The push grows for
                    about four days and is given back within two months. They reckon it costs the funds $16 billion a year.
Why it might not    It is public, and others can trade first. The authors find nothing from 1961 to 1997 and most of the gain in troubled times. Their rule bets on one AND against the other, and buys at once. Ours only buys, and a day later. A repeat on a
                    blog (Quant Returns) agrees but counts no costs. The study covers our research years, so a pass there mainly says that funds anybody can buy catch it. Only the hidden years say something new.
Not the same as     monthend.py, which only acts in the last days of a month (the study's other signal). To see whether this adds anything, the days outside that window are shown on their own.
Signal              A made-up fund starts at 60% SPY and 40% IEF (government bonds of 7 to 10 years) and drifts with their prices. Whenever a close finds it at least D away from 60%, it goes back to 60%. The signal is how far from 60% it was at that
                    close, before going back, averaged over 26 such funds with D from 0 to 2.5% in steps of 0.1%, as in the study.
Trade               All the money in SPY once the signal is below -0.25%, all of it in IEF once it is above +0.25%. In between, keep what is held. Decided at a close, bought at the NEXT one. Before the first signal the money is in bills.
Where the 0.25%     The study changes its bet a little every day, which costs too much here. The gap was chosen on made-up prices only (40 histories each, with the study's effect built in): it kept nearly all of the gain and cut the costs by
comes from          almost two thirds. No real price was looked at.
Costs               0.05% each way, for both funds at every switch.
Checks              costs (double), luck (the whole history of switches moved together by a random stretch, with the bar in ranked.py), SPY, eras. 2003 to 2022.
Hidden years        2023 on, opened once and only on a pass: p <= 1% and the SPY rule again. Four years are few, so even a real effect can miss that.
Also shown          SPY's turns and IEF's turns alone, the days outside the last five of a month, and plain catching up without any fund: always whichever did worse over the last five days. If that does as well, it isn't about the mix.
Could it pass?      Asked beforehand on made-up prices: on 40 new histories 95 times in 100 at the study's strength, 40 at half of it, and never with no effect at all.

Prices: Tiingo, never saved. Bill rates: US Treasury.
"""
import os

import numpy as np
import pandas as pd

from skud import bills

from . import clock as C, ranked, timing as T
from .insiders import publish

START, COST, LATE, MIX, GAP, DAYS, END = "2003-01-02", .0005, .01, .6, .0025, 5, 5
FAR = np.arange(26) / 1000


def drift(close):
    """How far the share of stocks is from 60% at each close, averaged over the made-up funds. close: columns spy and ief."""
    r, w, out = close.pct_change().fillna(0).to_numpy(), np.full(len(FAR), MIX), np.zeros(len(close))
    for t, (s, b) in enumerate(r):
        w = w * (1 + s) / (w * (1 + s) + (1 - w) * (1 + b))
        out[t] = (w - MIX).mean()
        w = np.where(np.abs(w - MIX) >= FAR, MIX, w)
    return pd.Series(out, close.index)


def held(stocks, bonds):
    """Holds what was last called for. Called for at one close, bought at the next, so it earns from the day after that."""
    call = pd.Series(np.where(stocks, 1.0, np.where(bonds, -1.0, np.nan)), stocks.index).ffill().shift(2).fillna(0)
    return pd.DataFrame({"spy": (call > 0).astype(float), "ief": (call < 0).astype(float)})


def books(close):
    """{name: days held} for the rule and for what is only shown."""
    d, n = drift(close), close.pct_change(DAYS)
    main, plain = held(d < -GAP, d > GAP), held(n.spy < n.ief, n.spy > n.ief)
    month = pd.Series(range(len(close)), close.index).groupby(close.index.to_period("M"))
    left = month.transform("size") - month.cumcount() - 1                                       # only for showing, so the newest month's missing days don't matter
    only = lambda k: main * [float(c == k) for c in main.columns]
    return {"main": main, "stocks": only("spy"), "bonds": only("ief"), "away": main.mul((left >= END).astype(float), axis=0), "plain": plain}


def main():
    key, rates, need = os.environ["TIINGO_KEY"].strip(), bills.rates(), ranked.bar("drift")
    close = pd.concat({k: T.tiingo(k, key, "2002-07-30") for k in ("spy", "ief")}, axis=1).dropna()
    show = books(close)
    publish("drift", "When the mix has drifted", ["The one that fell behind", "Only when it was stocks", "Only when it was bonds", "Outside the end of the month", "Worse over five days instead"], "What it made until the next switch, compared with usual",
            lambda o: {**C.judge(show["main"], close, close["spy"], START, None, o, cost=COST, cash=rates, late=LATE, need=need), "unit": "spells", "levels": {k: C.seen(p, close, START) for k, p in show.items()}})


if __name__ == "__main__":
    main()
