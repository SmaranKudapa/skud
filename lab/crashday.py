"""Buying the worst stocks of a day on which nearly everything fell.

Written down on 24 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Source              "Hard to Fool: A Bounded LLM Research Loop for Quantitative Finance, and What Two Dozen Campaigns Found" (arXiv 2611.06607, 2026). Of two dozen automatic searches only two results held up. One was that the
                    losers of a day when the whole market crashed come back.
Why it might work   On such days people sell what they must, not what they want to. Whoever has cash gets paid for taking it off their hands.
Why it might not    There are few such days, they come together, and some losers fell for a reason.
Signal              The average stock on the list lost 2.5% or more in one day.
Trade               Buy the 50 that lost most that day at the next close and hold five days. If another such day comes meanwhile, half the money moves to its losers, and so on. In between, the money sits in government bills.
Also shown          The 50 that held up best on the same days, and the 50 biggest losers of every ordinary day.
Everything else     As in ranked.py.
"""
import numpy as np

from . import ranked

CRASH, HOLD, PICK = -.025, 5, 50


def make(years, y):
    c = years[y]["close"]
    r = c.pct_change(fill_method=None).clip(-.9, 3).to_numpy(float)
    enough = np.isfinite(r).sum(1) >= 4 * PICK
    crash = enough & (np.nan_to_num(np.nanmean(np.where(enough[:, None], r, 0), 1)) <= CRASH)
    a, b = ranked.span(c.index, y)

    def book(best):
        W = np.zeros(r.shape)
        for t in range(a, b):
            if crash[t]:
                ok = np.flatnonzero(np.isfinite(r[t]))
                held = np.zeros(r.shape[1])
                held[ok[np.argsort(-r[t, ok] if best else r[t, ok], kind="stable")[:PICK]]] = 1 / PICK
                share = .5 if W[t].any() else 1.0
                W[t:t + HOLD] = W[t:t + HOLD] * (1 - share) + held * share
        return W
    calm = np.where(crash[:, None], np.nan, r)
    return {"losers": book(False), "firm": book(True), "ordinary": ranked.layers(calm, a, b, HOLD, best=False)}


if __name__ == "__main__":
    ranked.run("crashday", "The worst stocks of a crash day", {"losers": "Losers of a crash day", "firm": "The ones that held up", "ordinary": "Losers of ordinary days"}, make)
