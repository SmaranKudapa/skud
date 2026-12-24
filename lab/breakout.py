"""Day trading SPY: does it keep going once it leaves its usual range for that time of day?

Written down on 23 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Why it might work   "Beat the Market" (Zarattini, Aziz and Barbon, 2024) reported 19.6% a year from 2007 to early 2024 for this rule, which is now
                    taught all over social media.
Why it might not    Several people have repeated it on the time since, and most found that little or nothing is left.
Usual range         For each minute of the day, how far SPY has been from its open on average over the last 14 days. The band runs from the higher
                    of today's open and yesterday's close plus that, down to the lower of the two less that.
Signal              Looked at every half hour from 10:00 to 15:30. Above the band, buy. Below it, bet on a fall. This one test bets both ways because
                    the published rule does.
Out                 At a half hour when it is back inside the band or on the wrong side of the day's average price, and always at the close.
Trade               At the next minute's opening price, with all the money and no borrowing (the authors borrow up to 4 times). Costs 0.01% each way.
Checks              costs, luck (each day's sign drawn at random, p <= 1%), SPY, eras. 2016 to 2022.
Hidden years        2023 on, opened once and only on a pass: p <= 1% and the SPY rule again.
Also shown          The same on QQQ.

Prices: Alpaca, minute by minute.
"""
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from skud.alpaca import keys, sign_in

from . import insiders as L, minutes as M

BACK, LOOKS = 14, list(range(30, 361, 30))                                                      # 10:00 to 15:30, in minutes after 9:30


def days_results(t):
    """(each day's result before costs, how much was traded)."""
    O, C, W, V = (t[k].to_numpy() for k in ("o", "c", "w", "v"))
    start = O[:, 0]
    move = np.abs(C / start[:, None] - 1)
    usual = pd.DataFrame(move).rolling(BACK).mean().shift(1).to_numpy()
    before = np.r_[np.nan, C[:-1, -1]]
    high, low = np.maximum(start, before)[:, None] * (1 + usual), np.minimum(start, before)[:, None] * (1 - usual)
    average = np.cumsum(W * V, 1) / np.maximum(np.cumsum(V, 1), 1)
    gross, turn = np.zeros(len(C)), np.zeros(len(C))
    for d in range(BACK, len(C)):
        side, paid = 0, 0.0
        for m in LOOKS:
            c = C[d, m - 1]                                                                 # the last finished minute
            up, down = c > high[d, m - 1] and c > average[d, m - 1], c < low[d, m - 1] and c < average[d, m - 1]
            want = 1 if up else -1 if down else 0
            if want != side:
                price = O[d, m]
                if side:
                    gross[d] += side * (price / paid - 1)
                    turn[d] += 1
                if want:
                    paid = price
                    turn[d] += 1
                side = want
        if side:
            gross[d] += side * (C[d, -1] / paid - 1)
            turn[d] += 1
    return pd.Series(gross, t["c"].index), pd.Series(turn, t["c"].index)


def main():
    last = pd.Timestamp(datetime.now(timezone.utc).date())
    t = M.load(["SPY", "QQQ"], last)
    spy = L.spy_returns(*sign_in(*keys()), last)
    r = {s: days_results(t[s]) for s in t}
    print({s: (len(v[0]), str(v[0].index[0].date()), str(v[0].index[-1].date())) for s, v in r.items()})
    L.publish("breakout", "Day trading breakouts", ["SPY", "QQQ"], "Average result of a day with a trade, after costs",
              lambda o: {**M.judge(*r["SPY"], spy, o), "unit": "days", "levels": {s: M.seen(*r[s]) for s in ("SPY", "QQQ")}})


if __name__ == "__main__":
    main()
