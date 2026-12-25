"""Some stocks move first and others follow.

Written down on 24 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Source              Bennett, Cucuringu and Reinert, "Lead-lag detection and network clustering for multivariate time series", 2022, and Cartea, Cucuringu and Jin's work at Oxford on ranking stocks from leaders to followers. Funds
                    call this lead-lag, or statistical arbitrage on networks.
Why it might work   News reaches the stocks everybody watches first. The rest catch up later.
Why it might not    Much of the catching up happens within the day, and Skud buys a day after it sees something.
Leaders             Every 21 days, from the last 60 daily moves less the average stock's: for each pair, how much A's move goes along with B's the day after, less the other way round. A stock's score is its average over all others.
                    The top fifth lead and the bottom fifth follow.
Signal              Over the last five days the leaders did better than the average stock.
Trade               While that holds, own the 50 clearest followers in equal parts. Otherwise the money sits in government bills.
Also shown          The same followers in the weeks when the leaders did worse, and the 50 clearest leaders whenever the signal is on.
Everything else     As in ranked.py.
"""
import numpy as np

from . import ranked

LOOK, EVERY, PICK = 60, 21, 50


def lead(r):
    """r: days x stocks, no gaps. How much each stock leads the others, on average."""
    z = (r - r.mean(0)) / np.where(r.std(0) > 0, r.std(0), 1)
    A = z[:-1].T @ z[1:]
    return (A - A.T).mean(1) / (len(z) - 1)


def make(years, y):
    c = years[y]["close"]
    r = c.pct_change(fill_method=None).clip(-.5, .5).to_numpy(float)
    x = r - np.nanmean(np.where(np.isfinite(r).any(1, keepdims=True), r, 0), 1, keepdims=True)
    a, b = ranked.span(c.index, y)
    on, off, first = (np.zeros(r.shape) for _ in range(3))
    for s in range(a, b, EVERY):
        past = x[s - LOOK + 1:s + 1]
        ok = np.flatnonzero(np.isfinite(past).all(0)) if s >= LOOK else []
        if len(ok) < 5 * PICK:
            continue
        order = ok[np.argsort(-lead(past[:, ok]), kind="stable")]
        top = order[:len(order) // 5]
        for t in range(s, min(s + EVERY, b)):
            up = np.nansum(np.nanmean(x[t - 4:t + 1][:, top], 1)) > 0
            (on if up else off)[t, order[-PICK:]] = 1 / PICK
            if up:
                first[t, order[:PICK]] = 1 / PICK
    return {"followers": on, "after": off, "leaders": first}


if __name__ == "__main__":
    ranked.run("leaders", "Leaders and followers", {"followers": "Followers, leaders ahead", "after": "Followers, leaders behind", "leaders": "Leaders themselves"}, make)
