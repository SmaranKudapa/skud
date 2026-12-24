"""Day trading QQQ: do the first five minutes say where the day will go?

Written down on 23 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Why it might work   "Can Day Trading Really Be Profitable?" (Zarattini and Aziz, 2023) reported large gains for this rule from 2016 to 2023. It is
                    probably the best-known day trading rule there is.
Why it might not    Its authors counted no slippage. A replication on five markets found the pattern real but gone after costs.
Signal              QQQ rose in the first five minutes of the day: buy. It fell: bet on a fall. This one test bets both ways because the published
                    rule does. No move, no trade.
Trade               At the opening price of 9:35. Out if it reaches the other end of those five minutes, or at ten times that distance in profit, or at
                    the close. If one minute touches both, the loss counts. All the money, no borrowing. Costs 0.01% each way.
Checks              costs, luck (each day's sign drawn at random, p <= 1%), SPY, eras. 2016 to 2022.
Hidden years        2023 on, opened once and only on a pass: p <= 1% and the SPY rule again.
Also shown          The same on SPY.

Prices: Alpaca, minute by minute.
"""
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from skud.alpaca import keys, sign_in

from . import insiders as L, minutes as M

FIRST, TIMES = 5, 10


def days_results(t):
    O, H, L_, C = (t[k].to_numpy() for k in "ohlc")
    gross, turn = np.zeros(len(C)), np.zeros(len(C))
    for d in range(len(C)):
        side = np.sign(C[d, FIRST - 1] - O[d, 0])
        if not side:
            continue
        paid, stop = O[d, FIRST], L_[d, :FIRST].min() if side > 0 else H[d, :FIRST].max()
        risk = side * (paid - stop)
        if risk <= 0:
            continue                                                                        # it opened beyond the stop already
        goal, out = paid + side * TIMES * risk, C[d, -1]
        worst, best = (L_[d, FIRST:], H[d, FIRST:]) if side > 0 else (H[d, FIRST:], L_[d, FIRST:])
        hit, won = side * (worst - stop) <= 0, side * (best - goal) >= 0
        a, b = (int(np.argmax(k)) if k.any() else 999 for k in (hit, won))
        if a <= b and a < 999:
            first = O[d, FIRST + a]
            out = first if side * (first - stop) < 0 else stop                              # jumped past the stop: the worse price
        elif b < 999:
            out = goal
        gross[d], turn[d] = side * (out / paid - 1), 2
    return pd.Series(gross, t["c"].index), pd.Series(turn, t["c"].index)


def main():
    last = pd.Timestamp(datetime.now(timezone.utc).date())
    t = M.load(["SPY", "QQQ"], last)
    spy = L.spy_returns(*sign_in(*keys()), last)
    r = {s: days_results(t[s]) for s in t}
    L.publish("opening", "The first five minutes", ["QQQ", "SPY"], "Average result of a day with a trade, after costs",
              lambda o: {**M.judge(*r["QQQ"], spy, o), "unit": "days", "levels": {s: M.seen(*r[s]) for s in ("QQQ", "SPY")}})


if __name__ == "__main__":
    main()
