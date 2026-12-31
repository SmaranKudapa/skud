"""For signals about one thing at one time of year, such as cold weather and natural gas.

Is it luck? The same signal is replayed with the years mixed up: last winter's cold spells on some other winter's prices, thousands of times.
Whatever the season does by itself is then the same on both sides, and only knowing THIS year's weather can make the difference.
"""
import json
import math
import urllib.request

import numpy as np
import pandas as pd

from skud import checks, engine as E

COST, SHUFFLES = 0.001, 20000


def tiingo(symbol, key, start="2004-01-01"):
    """Adjusted daily closes. They stay in memory: the prices are for internal use only."""
    r = urllib.request.Request(f"https://api.tiingo.com/tiingo/daily/{symbol}/prices?startDate={start}&columns=date,adjClose", headers={"Authorization": f"Token {key}"})
    with urllib.request.urlopen(r, timeout=120) as f:
        return pd.Series({pd.Timestamp(x["date"][:10]): x["adjClose"] for x in json.loads(f.read())}).sort_index()


def position(known, days):
    """known: a Series of True and False by the day each reading was public. Decided at that day's close, bought at the next one, so it
    earns from the day after that. Returns 0 or 1 for each day in days."""
    on = known.astype(float).reindex(known.index.union(days)).ffill().reindex(days).fillna(0)
    return on.shift(2).fillna(0).to_numpy()


def seasons(days, first, last):
    """Row numbers for each season. first, last: (month, day). A season that crosses New Year belongs to the year it starts in."""
    out, wraps = {}, first > last
    for y in range(days[0].year - 1, days[-1].year + 1):
        a, b = pd.Timestamp(y, *first), pd.Timestamp(y + wraps, *last)
        if a >= days[0] and b <= days[-1]:
            out[y] = np.flatnonzero((days >= a) & (days <= b))
    return out


def level(x):
    """Each season less what a straight line through the seasons' averages says."""
    y = np.arange(len(x)) - (len(x) - 1) / 2
    return x - (y * float(y @ x.mean(1)) / float(y @ y))[:, None]


def luck(pos, r, rows, seed=0, strict=False):
    """(p, edge a year of each season). Compares the signal with itself on the wrong years.
    strict, for tests written from the evening of 31 December 2026 on: what the signal and the price each did steadily over the years is taken out first. A price that fell for ten years and then rose, and a blind signal
    that grew more common with time, passed at 1% in 7% of cases without it."""
    n = min(len(k) for k in rows.values())
    P, R = np.array([pos[k[:n]] for k in rows.values()]), np.array([r[k[:n]] for k in rows.values()])
    M = P @ (R - R.mean()).T                                                                # M[a, b]: year a's signal on year b's prices
    A, B, size = P - P.mean(0), R - R.mean(0), len(M)
    if strict and size > 2:
        A, B = level(A), level(B)
    own, swing, g, at = A @ B.T, A ** 2 @ (B ** 2).T, np.random.default_rng(seed), np.arange(size)
    # Every mix is measured by its own swing. Without that, blind signals that are on in wild weeks passed 4 times too often (31 December 2026).
    real = np.trace(own) / math.sqrt(max(np.trace(swing), 1e-30))
    mixes = (g.permutation(size) for _ in range(SHUFFLES))
    fake = np.array([own[k, at].sum() / math.sqrt(max(swing[k, at].sum(), 1e-30)) for k in mixes])
    return float((1 + (fake >= real - 1e-12).sum()) / (1 + SHUFFLES)), np.diag(M) - M.mean(0)


def judge(known, price, spy, first, last, opened=None, sealed="2023-01-01", strict=False):
    """known: signal by day. price, spy: closes. Research is every whole season before the hidden years."""
    both = pd.concat([price, spy], axis=1, keys=["p", "s"]).dropna()
    r = both.pct_change().fillna(0)
    days = both.index
    pos, inside = position(known, days), seasons(days, first, last)
    season = np.zeros(len(days), bool)
    for k in inside.values():
        season[k] = True
    pos = pos * season

    def test(rows, limit):
        a, b = min(k[0] for k in rows.values()), max(k[-1] for k in rows.values()) + 1
        turn = np.abs(np.diff(pos[a:b], prepend=0))
        own = pos[a:b] * r.p.to_numpy()[a:b] - turn * COST
        p, by = luck(pos, r.p.to_numpy(), rows, strict=strict)
        ok, said = checks.beats_spy(own, r.s.to_numpy()[a:b])
        two = E.stats(own - turn * COST)["yearly"]
        parts = [float(q.mean()) if len(q) else 0.0 for q in np.array_split(by, 4)]
        return {"checks": [{"check": "costs", "ok": bool(two > 0), "got": two}, {"check": "luck", "ok": bool(p <= limit), "got": p}, {"check": "spy", "ok": ok, **said},
                           {"check": "eras", "ok": sum(q > 0 for q in parts) >= 3, "got": sum(q > 0 for q in parts)}],
                "stats": E.stats(own), "seasons": len(rows), "held": float(pos[a:b][season[a:b]].mean())}
    early = {y: k for y, k in inside.items() if days[k[-1]] < pd.Timestamp(sealed)}
    late = {y: k for y, k in inside.items() if days[k[0]] >= pd.Timestamp(sealed)}
    res = {**test(early, 0.01), "sealed": opened, "from": str(days[min(k[0] for k in early.values())].date())}
    if all(c["ok"] for c in res["checks"]) and opened is None and len(late) >= 2:
        s = test(late, 0.05)
        few = math.factorial(len(late))
        # With three or four hidden seasons there aren't enough ways to mix the years for a p of 5%, so being ahead must do instead.
        res["sealed"] = {**s, "ok": bool((s["checks"][1]["got"] <= max(0.05, 1.01 / few)) and s["checks"][2]["ok"])}
    return res


def after(reading, price, first, last, bands, ahead=10, sealed="2023-01-01"):
    """For looking only: the average move over the next `ahead` trading days when the reading was in each band, less the season's own average."""
    days = price.index[price.index < sealed]
    p = price[days]
    move = (p.shift(-1 - ahead) / p.shift(-1) - 1).to_numpy()
    now_ = reading.reindex(reading.index.union(days)).ffill().reindex(days).to_numpy()
    season = np.zeros(len(days), bool)
    for k in seasons(days, first, last).values():
        season[k] = True
    ok = season & np.isfinite(move) & np.isfinite(now_)
    out = {}
    for name, (lo, hi) in bands.items():
        q = ok & (now_ > lo) & (now_ <= hi)
        out[name] = {"n": int(q.sum()), "ahead": float(move[q].mean() - move[ok].mean()) if q.any() else 0.0}
    return out
