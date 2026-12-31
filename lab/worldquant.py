"""The 101 trading formulas WorldQuant let out, blended into one strategy.

Written down on 24 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Source              Kakushadze, "101 Formulaic Alphas", 2015 (arXiv 1601.00991). The code is ours, written from the paper's definitions.
Why it might work   They were real signals at a real fund, each weak, hardly moving together. Averaging many weak signals is what such funds do.
Why it might not    They were made public in 2015, and many need trading within minutes and betting against stocks, which Skud does not do.
Stocks              The 1,000 most traded US companies, as the list stood at the start of each year, the dead ones included (skud/big.py).
Signal              Every formula ranks the 1,000 stocks each day. A stock's score is its average rank over all formulas, each counting the same.
                    No formula is dropped, weighted or turned round after seeing results.
Trade               Each day a fifth of the money goes into the 50 best scores, bought at the NEXT day's close and held five days. 0.05% each way.
Compared with       The average stock on the list that is about as jumpy: the same tenth by 60-day jumpiness, that day.
Checks              costs (double), luck (daily gain over similar stocks, p <= 1%), SPY, eras (3 of 4). 2017 to 2022. The list needs a year before it.
Hidden years        2023 on, opened once and only on a pass: p <= 1% and the SPY rule again.
Also shown          The same 50 bought at once, at the very close that gave the signal, which shows what the wait costs. And the 50 worst scores.
Simplified          No. 56 needs company size and is left out. Where a formula compares a stock with its industry, it is compared with the whole list,
                    because the free data has no industries. "adv" is average shares traded: several formulas compare it with shares.
"""
import math

import numpy as np
import pandas as pd

from skud import big, bills, checks, engine as E

from .fundmill import swing
from .insiders import SEALED, publish

PICK, HOLD, LATE = 50, 5, .01


# ---------- the paper's building blocks, on tables of days by stocks

def lag(x, d):
    out = np.full(x.shape, np.nan)
    out[d:] = x[:-d] if d else x
    return out


def _over(x, d, fn):
    """Walks back over the last d days, newest first. Any gap in the window leaves a gap."""
    d = int(d)
    out = fn(None, x.astype(float), 0, d)
    for k in range(1, d):
        out = fn(out, lag(x, k), k, d)
    return out


total = lambda x, d: _over(x, d, lambda a, b, k, n: b if a is None else a + b)
mean = lambda x, d: total(x, d) / int(d)
delta = lambda x, d: x - lag(x, int(d))
low_ = lambda x, d: _over(x, d, lambda a, b, k, n: b if a is None else np.minimum(a, b))
high_ = lambda x, d: _over(x, d, lambda a, b, k, n: b if a is None else np.maximum(a, b))
product = lambda x, d: _over(x, d, lambda a, b, k, n: b if a is None else a * b)
fade = lambda x, d: _over(x, d, lambda a, b, k, n: (n - k) * b if a is None else a + (n - k) * b) / (int(d) * (int(d) + 1) / 2)      # newest counts most


def place(x, d):
    """Where today's value ranks among the last d days, 0 to 1."""
    y = _over(x, d, lambda a, b, k, n: np.where(np.isfinite(b), 1.0, np.nan) if a is None else a + np.where(np.isfinite(b), b < x, np.nan) + .5 * (b == x))
    return y / int(d)


def when(x, d, best=np.fmax):
    """Which day of the last d held the highest value: d is today, 1 the oldest."""
    top, at = x.astype(float), np.where(np.isfinite(x), float(int(d)), np.nan)
    for k in range(1, int(d)):
        b = lag(x, k)
        newer = (b > top) if best is np.fmax else (b < top)
        at, top = np.where(newer, int(d) - k, at), np.where(newer, b, top)
    return np.where(np.isfinite(total(x, d)), at, np.nan)


def _together(x, y, d):
    """Sums of (x - its average) times (y - its average) over the last d days, worked out window by window: running totals would let rounding
    in the last decimals, and with it later prices, settle ties."""
    ok = np.isfinite(x) & np.isfinite(y)
    x, y = np.where(ok, x, np.nan), np.where(ok, y, np.nan)
    a, b = mean(x, d), mean(y, d)
    out = np.zeros(x.shape)
    for k in range(int(d)):
        out += (lag(x, k) - a) * (lag(y, k) - b)
    return np.where(np.abs(out) > 1e-18 * int(d) * (np.abs(a) + 1e-9) * (np.abs(b) + 1e-9), out, np.where(np.isfinite(out), 0.0, np.nan))


def spread(x, d):
    return np.sqrt(np.maximum(_together(x, x, d), 0) / (int(d) - 1))


def cov(x, y, d):
    """Rounded, like corr below: ranks tie often, and a tie must not be settled by the last decimal."""
    return np.round(_together(x, y, d) / (int(d) - 1), 10)


def corr(x, y, d):
    d = max(int(d), 2)
    ok = np.isfinite(x) & np.isfinite(y)
    x, y = np.where(ok, x, np.nan), np.where(ok, y, np.nan)
    s = np.sqrt(np.maximum(_together(x, x, d) * _together(y, y, d), 0))
    return np.where(s > 0, np.round(np.clip(_together(x, y, d) / np.where(s > 0, s, 1), -1, 1), 7), np.where(np.isfinite(s), 0.0, np.nan))      # a flat line goes along with nothing


def rank(x):
    return pd.DataFrame(np.where(np.isfinite(x), x, np.nan)).rank(axis=1, pct=True).to_numpy()


def scale(x):
    return x / np.nansum(np.abs(x), 1, keepdims=True)


def alone(x):
    """Less that day's average: stands in for taking out the industry."""
    return x - np.nanmean(x, 1, keepdims=True)


def less(a, b):
    return np.where(np.isfinite(a) & np.isfinite(b), (a < b).astype(float), np.nan)


def pick(test, yes, no, *needs):
    """yes where the test holds, else no, and a gap where anything needed is missing."""
    out = np.where(test, yes, no).astype(float)
    for x in needs:
        out[~np.isfinite(x)] = np.nan
    return out


def power(a, b):
    return np.sign(a) * np.abs(a) ** b


def formulas(o, h, l, c, v, w):
    """Yields (number, table), one at a time. o h l c v w: open, high, low, close, shares traded, average price paid."""
    r, mid, kept = c / lag(c, 1) - 1, (h + l) / 2, {}
    rng = np.where(h > l, h - l, np.nan)
    inside = ((c - l) - (h - c)) / rng

    def adv(d):
        return kept.setdefault(d, mean(v, d)) if d in kept else kept.setdefault(d, mean(v, d))
    ro, rh, rl, rc, rv, rw = map(rank, (o, h, l, c, v, w))
    m, d1 = np.minimum, delta(c, 1)
    bend = (lag(c, 20) - lag(c, 10)) / 10 - (lag(c, 10) - c) / 10
    yield 1, rank(when(power(pick(r < 0, spread(r, 20), c, r), 2), 5)) - .5
    yield 2, -corr(rank(delta(np.log(v), 2)), rank((c - o) / o), 6)
    yield 3, -corr(ro, rv, 10)
    yield 4, -place(rl, 9)
    yield 5, rank(o - mean(w, 10)) * -np.abs(rank(c - w))
    yield 6, -corr(o, v, 10)
    d7 = delta(c, 7)
    yield 7, pick(adv(20) < v, -place(np.abs(d7), 60) * np.sign(d7), -1, adv(20), d7)
    x = total(o, 5) * total(r, 5)
    yield 8, -rank(x - lag(x, 10))
    yield 9, pick((low_(d1, 5) > 0) | (high_(d1, 5) < 0), d1, -d1, low_(d1, 5))
    yield 10, rank(pick((low_(d1, 4) > 0) | (high_(d1, 4) < 0), d1, -d1, low_(d1, 4)))
    yield 11, (rank(high_(w - c, 3)) + rank(low_(w - c, 3))) * rank(delta(v, 3))
    yield 12, np.sign(delta(v, 1)) * -d1
    yield 13, -rank(cov(rc, rv, 5))
    yield 14, -rank(delta(r, 3)) * corr(o, v, 10)
    yield 15, -total(rank(corr(rh, rv, 3)), 3)
    yield 16, -rank(cov(rh, rv, 5))
    yield 17, -rank(place(c, 10)) * rank(delta(d1, 1)) * rank(place(v / adv(20), 5))
    yield 18, -rank(spread(np.abs(c - o), 5) + (c - o) + corr(c, o, 10))
    yield 19, -np.sign((c - lag(c, 7)) + d7) * (1 + rank(1 + total(r, 250)))
    yield 20, -rank(o - lag(h, 1)) * rank(o - lag(c, 1)) * rank(o - lag(l, 1))
    a, s, b = mean(c, 8), spread(c, 8), mean(c, 2)
    yield 21, pick(a + s < b, -1, pick(b < a - s, 1, pick(v / adv(20) >= 1, 1, -1)), a, adv(20))
    yield 22, -delta(corr(h, v, 5), 5) * rank(spread(c, 20))
    yield 23, pick(mean(h, 20) < h, -delta(h, 2), 0, mean(h, 20))
    x = delta(mean(c, 100), 100) / lag(c, 100)
    yield 24, pick(x <= .05, -(c - low_(c, 100)), -delta(c, 3), x)
    yield 25, rank(-r * adv(20) * w * (h - c))
    yield 26, -high_(corr(place(v, 5), place(h, 5), 5), 3)
    x = rank(mean(corr(rv, rw, 6), 2))
    yield 27, pick(x > .5, -1, 1, x)
    yield 28, scale(corr(adv(20), l, 5) + mid - c)
    x = rank(rank(-rank(delta(c - 1, 5))))
    yield 29, low_(rank(rank(scale(np.log(low_(x, 2))))), 5) + place(lag(-r, 6), 5)
    x = np.sign(d1) + np.sign(lag(d1, 1)) + np.sign(lag(d1, 2))
    yield 30, (1 - rank(x)) * total(v, 5) / total(v, 20)
    yield 31, rank(fade(-rank(rank(delta(c, 10))), 10)) + rank(-delta(c, 3)) + np.sign(corr(adv(20), l, 12))
    yield 32, scale(mean(c, 7) - c) + 20 * scale(corr(w, lag(c, 5), 230))
    yield 33, rank(-(1 - o / c))
    yield 34, rank((1 - rank(spread(r, 2) / spread(r, 5))) + (1 - rank(d1)))
    yield 35, place(v, 32) * (1 - place(c + h - l, 16)) * (1 - place(r, 32))
    yield 36, (2.21 * rank(corr(c - o, lag(v, 1), 15)) + .7 * rank(o - c) + .73 * rank(place(lag(-r, 6), 5)) + rank(np.abs(corr(w, adv(20), 6)))
               + .6 * rank((mean(c, 200) - o) * (c - o)))
    yield 37, rank(corr(lag(o - c, 1), c, 200)) + rank(o - c)
    yield 38, -rank(place(c, 10)) * rank(c / o)
    yield 39, -rank(d7 * (1 - rank(fade(v / adv(20), 9)))) * (1 + rank(total(r, 250)))
    yield 40, -rank(spread(h, 10)) * corr(h, v, 10)
    yield 41, np.sqrt(h * l) - w
    yield 42, rank(w - c) / rank(w + c)
    yield 43, place(v / adv(20), 20) * place(-d7, 8)
    yield 44, -corr(h, rv, 5)
    yield 45, -rank(mean(lag(c, 5), 20)) * corr(c, v, 2) * rank(corr(total(c, 5), total(c, 20), 2))
    yield 46, pick(bend > .25, -1, pick(bend < 0, 1, -d1), bend)
    yield 47, rank(1 / c) * v / adv(20) * h * rank(h - c) / mean(h, 5) - rank(w - lag(w, 5))
    yield 48, alone(corr(d1, lag(d1, 1), 250) * d1 / c) / total((d1 / lag(c, 1)) ** 2, 250)
    yield 49, pick(bend < -.1, 1, -d1, bend)
    yield 50, -high_(rank(corr(rv, rw, 5)), 5)
    yield 51, pick(bend < -.05, 1, -d1, bend)
    yield 52, (lag(low_(l, 5), 5) - low_(l, 5)) * rank((total(r, 240) - total(r, 20)) / 220) * place(v, 5)
    yield 53, -delta(((c - l) - (h - c)) / np.where(c > l, c - l, np.nan), 9)
    yield 54, -((l - c) * o ** 5) / (-rng * c ** 5)
    x = high_(h, 12) - low_(l, 12)
    yield 55, -corr(rank((c - low_(l, 12)) / np.where(x > 0, x, np.nan)), rv, 6)
    yield 57, -(c - w) / fade(rank(when(c, 30)), 2)
    yield 58, -place(fade(corr(alone(w), v, 3), 7), 5)
    yield 59, -place(fade(corr(alone(w), v, 4), 16), 8)
    yield 60, -(2 * scale(rank(inside * v)) - scale(rank(when(c, 10))))
    yield 61, less(rank(w - low_(w, 16)), rank(corr(w, adv(180), 17)))
    yield 62, -less(rank(corr(w, total(adv(20), 22), 9)), rank(less(ro + ro, rank(mid) + rh)))
    yield 63, -(rank(fade(delta(alone(c), 2), 8)) - rank(fade(corr(.318108 * w + .681892 * o, total(adv(180), 37), 13), 12)))
    yield 64, -less(rank(corr(total(.178404 * o + .821596 * l, 12), total(adv(120), 12), 16)), rank(delta(.178404 * mid + .821596 * w, 3)))
    yield 65, -less(rank(corr(.00817205 * o + .99182795 * w, total(adv(60), 8), 6)), rank(o - low_(o, 13)))
    x = o - mid
    yield 66, -(rank(fade(delta(w, 3), 7)) + place(fade((l - w) / np.where(x != 0, x, np.nan), 11), 6))
    yield 67, -rank(h - low_(h, 2)) ** rank(corr(alone(w), alone(adv(20)), 6))
    yield 68, -less(place(corr(rh, rank(adv(15)), 8), 13), rank(delta(.518371 * c + .481629 * l, 1)))
    yield 69, -rank(high_(delta(alone(w), 2), 4)) ** place(corr(.490655 * c + .509345 * w, adv(20), 4), 9)
    yield 70, -rank(delta(w, 1)) ** place(corr(alone(c), adv(50), 17), 17)
    yield 71, np.maximum(place(fade(corr(place(c, 3), place(adv(180), 12), 18), 4), 15), place(fade(rank(l + o - 2 * w) ** 2, 16), 4))
    yield 72, rank(fade(corr(mid, adv(40), 8), 10)) / rank(fade(corr(place(w, 3), place(v, 18), 6), 2))
    x = .147155 * o + .852845 * l
    yield 73, -np.maximum(rank(fade(delta(w, 4), 2)), place(fade(-delta(x, 2) / x, 3), 16))
    yield 74, -less(rank(corr(c, total(adv(30), 37), 15)), rank(corr(rank(.0261661 * h + .9738339 * w), rv, 11)))
    yield 75, less(rank(corr(w, v, 4)), rank(corr(rl, rank(adv(50)), 12)))
    yield 76, -np.maximum(rank(fade(delta(w, 1), 11)), place(fade(place(corr(alone(l), adv(81), 8), 19), 17), 19))
    yield 77, m(rank(fade(mid + h - (w + h), 20)), rank(fade(corr(mid, adv(40), 3), 5)))
    yield 78, rank(corr(total(.352233 * l + .647767 * w, 19), total(adv(40), 19), 6)) ** rank(corr(rw, rv, 5))
    yield 79, less(rank(delta(alone(.60733 * c + .39267 * o), 1)), rank(corr(place(w, 3), place(adv(150), 9), 14)))
    yield 80, -rank(np.sign(delta(alone(.868128 * o + .131872 * h), 4))) ** place(corr(h, adv(10), 5), 5)
    yield 81, -less(rank(np.log(product(rank(rank(corr(w, total(adv(10), 49), 8)) ** 4), 14))), rank(corr(rw, rv, 5)))
    yield 82, -m(rank(fade(delta(o, 1), 14)), place(fade(corr(alone(v), o, 17), 6), 13))
    x = (h - l) / mean(c, 5)
    yield 83, rank(lag(x, 2)) * rank(rv) * (w - c) / np.where(x > 0, x, np.nan)
    yield 84, power(place(w - high_(w, 15), 20), np.clip(delta(c, 4), -50, 50))
    yield 85, rank(corr(.876703 * h + .123297 * c, adv(30), 9)) ** rank(corr(place(mid, 3), place(v, 10), 7))
    yield 86, -less(place(corr(c, total(adv(20), 14), 6), 20), rank(c - w))
    yield 87, -np.maximum(rank(fade(delta(.369701 * c + .630299 * w, 1), 2)), place(fade(np.abs(corr(alone(adv(81)), c, 13)), 4), 14))
    yield 88, m(rank(fade((ro + rl) - (rh + rc), 8)), place(fade(corr(place(c, 8), place(adv(60), 20), 8), 6), 2))
    yield 89, place(fade(corr(l, adv(10), 6), 5), 3) - place(fade(delta(alone(w), 3), 10), 15)
    yield 90, -rank(c - high_(c, 4)) ** place(corr(alone(adv(40)), l, 5), 3)
    yield 91, -(place(fade(fade(corr(alone(c), v, 9), 16), 3), 4) - rank(fade(corr(w, adv(30), 4), 2)))
    yield 92, m(place(fade(less(mid + c, l + o), 14), 18), place(fade(corr(rl, rank(adv(30)), 7), 6), 6))
    yield 93, place(fade(corr(alone(w), adv(81), 17), 19), 7) / rank(fade(delta(.524434 * c + .475566 * w, 2), 16))
    yield 94, -rank(w - low_(w, 11)) ** place(corr(place(w, 19), place(adv(60), 4), 18), 2)
    yield 95, less(rank(o - low_(o, 12)), place(rank(corr(total(mid, 19), total(adv(40), 19), 12)) ** 5, 11))
    yield 96, -np.maximum(place(fade(corr(rw, rv, 3), 4), 8), place(fade(when(corr(place(c, 7), place(adv(60), 4), 3), 12), 14), 13))
    yield 97, -(rank(fade(delta(alone(.721001 * l + .278999 * w), 3), 20)) - place(fade(place(corr(place(l, 7), place(adv(60), 17), 4), 18), 15), 6))
    yield 98, rank(fade(corr(w, total(adv(5), 26), 4), 7)) - rank(fade(place(when(corr(ro, rank(adv(15)), 20), 8, np.fmin), 6), 8))
    yield 99, -less(rank(corr(total(mid, 19), total(adv(60), 19), 8)), rank(corr(l, v, 6)))
    yield 100, -(1.5 * scale(alone(alone(rank(inside * v)))) - scale(alone(corr(c, rank(adv(20)), 5) - rank(when(c, 30, np.fmin))))) * v / adv(20)
    yield 101, (c - o) / ((h - l) + .001)


def blend(t):
    """The average rank over all formulas, for each stock and day, and how many formulas could be worked out."""
    x = {k: t[k].to_numpy(float) for k in t}
    x["volume"] = np.where(x["volume"] > 0, x["volume"], np.nan)
    x["vwap"] = np.where((x["vwap"] >= x["low"] * .999) & (x["vwap"] <= x["high"] * 1.001), x["vwap"], (x["high"] + x["low"] + x["close"]) / 3)
    s, n = np.zeros(x["close"].shape), np.zeros(x["close"].shape)
    with np.errstate(all="ignore"):
        for _, a in formulas(*(x[k] for k in ("open", "high", "low", "close", "volume", "vwap"))):
            q = rank(np.where(np.isfinite(a), a, np.nan))
            s, n = s + np.nan_to_num(q), n + np.isfinite(q)
    return np.where(n >= 60, s / np.maximum(n, 1), np.nan), n


# ---------- trading it

def similar(R, jumpy):
    """Each stock's comparison: the average that day of the stocks about as jumpy, by what was known two days earlier."""
    q = np.ceil(rank(lag(jumpy, 2)) * 10)
    out = np.full(R.shape, np.nan)
    for k in range(1, 11):
        out = np.where(q == k, np.nanmean(np.where((q == k) & np.isfinite(R), R, np.nan), 1, keepdims=True), out)
    return out


def book(score, first, last, best=True):
    """Weights at each close: a fifth of the money in each of the last five days' picks. Only picks made on days first to last."""
    W = np.zeros(score.shape)
    for t in range(first, last):
        ok = np.flatnonzero(np.isfinite(score[t]))
        if len(ok) >= 4 * PICK:
            W[t:t + HOLD, ok[np.argsort(-score[t, ok] if best else score[t, ok], kind="stable")[:PICK]]] += 1 / PICK / HOLD
    return W


def run(t, y, score, delay=2, best=True):
    """(days, own return after costs, cost, gain over similar stocks, share invested) for the picks made in year y."""
    c = t["close"]
    first, last = c.index.searchsorted(pd.Timestamp(y, 1, 1)), c.index.searchsorted(pd.Timestamp(y + 1, 1, 1))
    return daily(c, book(score, first, last, best), y, delay)


def daily(c, W, y, delay=2):
    """The same for any weights decided at each close."""
    R = c.pct_change(fill_method=None).clip(-.9, 3).to_numpy(float)
    like = similar(R, c.pct_change(fill_method=None).rolling(60, min_periods=40).std().to_numpy())
    held = np.zeros(W.shape)
    held[delay:] = W[:-delay]
    fee = np.abs(np.diff(held, axis=0, prepend=0)).sum(1) * E.COST
    live = np.isfinite(R) & np.isfinite(like)
    return pd.DataFrame({"own": np.nansum(held * np.nan_to_num(R), 1), "fee": fee, "lead": (held * np.where(live, np.nan_to_num(R) - np.nan_to_num(like), 0)).sum(1), "in": held.sum(1),
                         "market": np.nan_to_num(np.nanmean(np.where(live, R, np.nan), 1))}, c.index)


def join(parts):
    """Years overlap by a few days, while the old year's last picks run out."""
    d = pd.concat(parts)
    by = d.groupby(d.index)
    return by.sum().assign(market=by.market.mean()) if "market" in d else by.sum()


def clean(d):
    """The daily lead before costs, without what it owes to moving more or less with the market than the stocks it is compared with. Those are only as jumpy, not as tied to the
    market: a blind taste for names that move with it passed at 1% in 13% of cases on made-up prices (31 December 2026)."""
    if "market" not in d or len(d) < 250 or not d.market.var() > 0:
        return d.lead
    return d.lead - float(np.cov(d.lead, d.market)[0, 1] / d.market.var()) * d.market


def judge(d, spy, cash, p, strict=False):
    """strict, for tests written from the evening of 31 December 2026 on: the lead is counted with its memory of the last days (fundmill.swing). Blind tastes for small, cheap or rising companies passed at 1% in 3.4% of cases
    on real days since 1927 without it and 2.4% with it, and 0.8% on days since 2001."""
    idle = bills.daily(cash, d.index)
    x = (d.own - d.fee + idle * np.maximum(1 - d["in"], 0)).to_numpy()
    lead = (clean(d) - d.fee).to_numpy()
    s = spy.reindex(d.index).fillna(0).to_numpy()
    z = float(lead.mean() / (swing(lead) if strict else lead.std()) * math.sqrt(len(lead)))
    ok, said = checks.beats_spy(x, s, idle)
    two, good = E.stats(x - d.fee.to_numpy())["yearly"], int(sum(q.mean() > 0 for q in np.array_split(lead, 4)))
    return {"checks": [{"check": "costs", "ok": bool(two > 0), "got": two}, {"check": "luck", "ok": bool(checks.tail(z) <= p), "got": checks.tail(z), "z": z},
                       {"check": "spy", "ok": ok, **said}, {"check": "eras", "ok": good >= 3, "got": good}],
            "stats": E.stats(x), "spy": E.stats(s), "ahead": float(lead.mean() * E.YEAR)}, x, s


def experiment(years, spy, cash, opened=None):
    def whole(keep, **how):
        return join([run(t, y, scores[y], **how) for y, t in years.items() if keep(y)])
    early = {y: t for y, t in years.items() if y < SEALED.year}
    scores = {}
    for y, t in early.items():
        cut = {k: v[v.index < SEALED] for k, v in t.items()}
        scores[y], n = blend(cut)
        years = {**years, y: cut}
        on = cut["close"].index.year == y
        print(y, cut["close"].shape[1], "stocks,", round(float(np.isfinite(scores[y][on]).mean()), 3), "scored, by", round(float(n[on].mean()), 1), "formulas", flush=True)
    before = lambda y: y < SEALED.year
    span = lambda d: d[d.index >= pd.Timestamp(min(years), 1, 1)]
    top, now_, worst = span(whole(before)), span(whole(before, delay=1)), span(whole(before, best=False))
    res, x, s = judge(top, spy, cash, .01)
    pts = np.linspace(0, len(x) - 1, 90).astype(int)
    line = lambda q: [round(float(k), 4) for k in np.cumprod(1 + q)[pts]]
    per = lambda d: {"n": len(d), "ahead": float((d.lead).mean() * E.YEAR)}
    res |= {"levels": {"best": per(top), "now": per(now_), "worst": per(worst)}, "unit": "days", "fees": float(top.fee.mean() * E.YEAR), "from": str(top.index[0].date()),
            "line": line(x), "spy_line": line(s), "sealed": opened}
    if all(k["ok"] for k in res["checks"]) and opened is None:
        for y in years:
            if y >= SEALED.year:
                scores[y] = blend(years[y])[0]
        late = whole(lambda y: y >= SEALED.year)
        r, _, _ = judge(late[late.index >= SEALED], spy, cash, LATE)
        res["sealed"] = {**r, "ok": bool(r["checks"][1]["ok"] and r["checks"][2]["ok"])}
    return res


def main():
    years, spy = big.years()
    publish("worldquant", "WorldQuant's formulas, blended", ["50 best", "50 best, no wait", "50 worst"], "Gain over similar stocks per year, before fees",
            lambda opened: experiment(years, spy, bills.rates(), opened))


if __name__ == "__main__":
    main()
