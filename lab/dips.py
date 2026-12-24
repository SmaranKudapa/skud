"""Buying sharp dips in big funds, and does waiting a day to buy ruin it?

Written down on 23 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Why it might work   In a rising market, people who must sell fast push prices down for a day or two and they spring back. The rule is from Connors and
                    Alvarez (2008) and is one of the most repeated short-term rules since.
Why it might not    It is old and famous, and the bounce may be over before you can buy.
Signal              A fund closes above its 200-day average, below its 5-day average, and its 2-day RSI (how one-sided the last moves were) is under 10.
                    Ten big funds: SPY, QQQ, IWM, DIA, XLF, XLE, XLV, EEM, GLD, TLT.
Trade               Buy at the next morning's opening price. Sell at the opening price after it closes back above its 5-day average. At most three
                    funds at once, a third of the money each. Costs 0.05% each way, the same as Skud's own strategies.
Checks              costs, luck (all trades moved together to other times, p <= 1%), SPY, eras. 2003 to 2022.
Hidden years        2023 on, opened once and only on a pass: p <= 1% and the SPY rule again.
Also shown          The same trades bought and sold at the next close, which is how Skud's own strategies trade. That shows what the wait costs.

Prices: Tiingo, never saved. Bill rates: US Treasury.
"""
import json
import os
import urllib.request

import numpy as np
import pandas as pd

from skud import bills

from . import clock as C
from .insiders import publish

FUNDS, SLOTS, COST, START, LATE = ["spy", "qqq", "iwm", "dia", "xlf", "xle", "xlv", "eem", "gld", "tlt"], 3, 0.0005, "2003-01-02", .01


def both(symbol, key, start="2001-06-01"):
    """(adjusted opens, adjusted closes)."""
    r = urllib.request.Request(f"https://api.tiingo.com/tiingo/daily/{symbol}/prices?startDate={start}&columns=date,adjOpen,adjClose", headers={"Authorization": f"Token {key}"})
    with urllib.request.urlopen(r, timeout=120) as f:
        d = pd.DataFrame(json.load(f))
    i = pd.to_datetime(d.date.str[:10])
    return pd.Series(d.adjOpen.to_numpy(float), i), pd.Series(d.adjClose.to_numpy(float), i)


def rsi(c, n=2):
    d = c.diff()
    up, down = d.clip(lower=0).ewm(alpha=1 / n, adjust=False).mean(), (-d).clip(lower=0).ewm(alpha=1 / n, adjust=False).mean()
    return 100 * up / (up + down).replace(0, np.nan)


def book(close):
    """Share of the money in each fund from one opening to the next, by the day of the first opening."""
    five = close.rolling(5).mean()
    buy = ((close > close.rolling(200).mean()) & (close < five) & (rsi(close) < 10)).to_numpy()
    sell, W, held = (close > five).to_numpy(), np.zeros(close.shape), []
    for t in range(1, len(close)):                                                              # at the opening of day t, knowing the close of t - 1
        held = [j for j in held if not sell[t - 1, j]]
        for j in np.flatnonzero(buy[t - 1]):
            if j not in held and len(held) < SLOTS:
                held.append(j)
        W[t, held] = 1 / SLOTS
    return pd.DataFrame(W, close.index, close.columns)


def main():
    key, rates = os.environ["TIINGO_KEY"].strip(), bills.rates()
    got = {s: both(s, key) for s in FUNDS}
    o, c = (pd.DataFrame({s: got[s][k] for s in FUNDS}) for k in (0, 1))
    whole = c["spy"].notna()
    o, c = o[whole].ffill().bfill(), c[whole]                                                   # GLD and EEM start later: flat until then, and never bought
    W = book(c).shift(1).fillna(0)                                                              # row t: what is earned between the openings of t - 1 and t
    late = book(c).shift(1).fillna(0)                                                           # bought at the close of that day instead of its opening
    publish("dips", "Buying sharp dips in big funds", ["Bought next morning", "Bought a day later"], "Average gain per trade, compared with usual",
            lambda op: {**C.judge(W, o, o["spy"], START, None, op, COST, rates, LATE), "unit": "trades", "levels": {"open": C.seen(W, o, START), "close": C.seen(late, c.ffill().bfill(), START)}})


if __name__ == "__main__":
    main()
