"""Everything the last month of daily moves can say, learned from the past.

Written down on 24 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Source              Cakici, Fieberg, Neszveda, Bianchi and Zaremba, "A Unified Framework for Anomalies based on Daily Returns", January 2026. Many known patterns (last month's losers bounce, stocks with one wild
                    day disappoint) read the same 21 daily moves in their own way. They let the data choose how to weigh them, by when each move came and by how big it was, and report it still works after 2000.
Why it might not    They also bet against stocks, which Skud does not, much of it sits in small companies, and it needs a lot of trading.
Learning            For each year: a straight-line fit (ridge, penalty a tenth of the number of rows) of the next 21 days' gain on 42 numbers: the last 21 daily moves in order of time, and the same 21 in order of
                    size. All compared with that day's average stock and scaled by how far stocks differed that day. Fitted on every fifth day of all earlier years' lists and this list's days before the year began,
                    using only days whose next 21 were over by then.
Trade               Each day 1/21 of the money goes into the 50 highest forecasts, held 21 days.
Also shown          The 50 lowest forecasts, and the 50 biggest losers of the month, which needs no learning.
Everything else     As in ranked.py.
"""
import numpy as np
import pandas as pd

from . import ranked

N = 21


def inputs(c):
    """(days x stocks x 42 numbers, next month's gain, last month's gain)."""
    r = c.pct_change(fill_method=None).clip(-.5, .5).to_numpy(float)
    r = r - np.nanmean(r, 1, keepdims=True)
    last = np.stack([np.vstack([np.full((k, r.shape[1]), np.nan), r[:len(r) - k]]) for k in range(N)], 2)
    size = np.sort(last, 2)
    X = np.concatenate([last, size], 2)
    X = X - np.nanmean(X, 1, keepdims=True)
    X = np.clip(X / np.nanstd(X, 1, keepdims=True), -5, 5)
    p = c.to_numpy(float)
    ahead = np.full(p.shape, np.nan)
    ahead[:-N - 1] = p[N + 1:] / p[1:-N] - 1                                                 # bought at the next close
    ahead = np.clip(ahead - np.nanmean(ahead, 1, keepdims=True), -.5, .5)
    month = np.full(p.shape, np.nan)
    month[N:] = p[N:] / p[:-N] - 1
    return X, ahead, month


def fit(sets):
    """sets: [(inputs, gains)]. Adds up what is needed, so nothing big is kept."""
    A, b, n = np.zeros((2 * N, 2 * N)), np.zeros(2 * N), 0
    for X, y in sets:
        ok = np.isfinite(X).all(2) & np.isfinite(y)
        x, g = X[ok], y[ok]
        A, b, n = A + x.T @ x, b + x.T @ g, n + len(g)
    return np.linalg.solve(A + .1 * n * np.eye(2 * N), b)


def make(years, y):
    import warnings
    warnings.simplefilter("ignore", RuntimeWarning)                                           # days on which nobody has 21 moves yet
    start, sets = pd.Timestamp(y, 1, 1), []
    for z in range(min(years), y + 1):
        c = years[z]["close"]
        c = c[c.index < start]                                                                # the target of a late day would need later prices, and is empty then
        c = c[c.index < pd.Timestamp(z + 1, 1, 1)]
        X, g, _ = inputs(c)
        sets.append((X[::5], g[::5]))
    w, c = fit(sets), years[y]["close"]
    X, _, month = inputs(c)
    score, (a, b) = X @ w, ranked.span(c.index, y)
    return {"best": ranked.layers(score, a, b, N), "worst": ranked.layers(score, a, b, N, best=False), "losers": ranked.layers(month, a, b, N, best=False)}


if __name__ == "__main__":
    ranked.run("lastmonth", "Reading the last month day by day", {"best": "50 best forecasts", "worst": "50 worst", "losers": "50 biggest losers"}, make)
