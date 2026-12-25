"""Minute prices for day trading rules, from Alpaca since 2016, and how a day trading rule is judged.

Every trade ends the day it starts. Is it luck? Each day's result is kept in size but its sign is drawn at random, thousands of times. That asks
whether the rule knows which way the day will go. Trading pays 0.01% each way, about ten times the gap between the buying and the selling price
of SPY, to allow for slower fills. No interest is counted on the money, which is needed again every morning.
"""
import numpy as np
import pandas as pd

from skud import checks, engine as E
from skud.alpaca import bars, fetch, keys, sign_in

from .insiders import CACHE

COST, SEALED, TRIES, LATE = 0.0001, pd.Timestamp("2023-01-01"), 20000, .01


def load(symbols, last):
    """{symbol: {field: table of days by minute}}. Only full regular days, 9:30 to 15:59 New York time."""
    CACHE.mkdir(exist_ok=True)
    host, rows = None, {s: [] for s in symbols}
    for month in pd.period_range("2016-01", last, freq="M"):
        f = CACHE / f"minutes-{'-'.join(symbols)}-{month}.pkl"
        if f.exists() and month < last.to_period("M"):
            got = pd.read_pickle(f)
        else:
            host = host or sign_in(*keys())
            end = min(month.end_time, last - pd.Timedelta(days=1))
            if end < month.start_time:
                continue
            raw, _ = bars(fetch, *host, symbols=",".join(symbols), timeframe="1Min", start=str(month.start_time.date()), end=str(end.date()), adjustment="split")
            got = {}
            for s, v in raw.items():
                d = pd.DataFrame(v)[["t", "o", "h", "l", "c", "v", "vw"]]
                t = pd.to_datetime(d.pop("t"), utc=True).dt.tz_convert("America/New_York")
                d["day"], d["m"] = t.dt.tz_localize(None).dt.normalize(), t.dt.hour * 60 + t.dt.minute - 570
                got[s] = d[(d.m >= 0) & (d.m < 390)]
            pd.to_pickle(got, f)
        for s in symbols:
            rows[s].append(got[s])
    out = {}
    for s in symbols:
        d = pd.concat(rows[s])
        t = {k: d.pivot_table(index="day", columns="m", values=k, aggfunc="last").reindex(columns=range(390)) for k in "ohlcv"}
        t["w"] = d.pivot_table(index="day", columns="m", values="vw", aggfunc="last").reindex(columns=range(390))
        whole = t["c"].notna().sum(axis=1) >= 380                                                # leaves out half days
        c = t["c"][whole].ffill(axis=1).bfill(axis=1)
        out[s] = {"c": c, **{k: t[k][whole].fillna(c) for k in "ohlw"}, "v": t["v"][whole].fillna(0)}
    return out


def judge(gross, turn, spy, opened=None, COST=COST, need=.01):
    """gross: each day's result before costs. turn: how much was bought and sold that day, 2 for one round trip. spy: daily returns."""
    days = gross.index.intersection(spy.index)

    def test(keep, limit):
        g, t, m = gross[days][keep].to_numpy(), turn[days][keep].to_numpy(), spy[days][keep].to_numpy()
        flips = np.random.default_rng(0).choice([-1.0, 1.0], (TRIES // 10, len(g)))
        fake = np.concatenate([np.random.default_rng(k).choice([-1.0, 1.0], flips.shape) @ g for k in range(10)])
        p, own = float((1 + (fake >= g.sum()).sum()) / (1 + len(fake))), g - t * COST
        ok, said = checks.beats_spy(own, m)
        two, good = E.stats(g - 2 * t * COST)["yearly"], int(sum(q.mean() > 0 for q in np.array_split(own, 4)))
        return {"checks": [{"check": "costs", "ok": bool(two > 0), "got": two}, {"check": "luck", "ok": bool(p <= limit), "got": p, "need": limit}, {"check": "spy", "ok": ok, **said},
                           {"check": "eras", "ok": good >= 3, "got": good}], "stats": E.stats(own), "spy": E.stats(m)}
    res = {**test(days < SEALED, need), "sealed": opened, "from": str(days[0].date())}
    if all(c["ok"] for c in res["checks"]) and opened is None:
        r = test(days >= SEALED, min(LATE, need))
        res["sealed"] = {**r, "ok": bool(r["checks"][1]["ok"] and r["checks"][2]["ok"])}
    return res


def seen(gross, turn, COST=COST):
    """For looking only: the average result of a day with a trade, after costs, before the hidden years."""
    on = (turn > 0) & (turn.index < SEALED)
    return {"n": int(on.sum()), "ahead": float((gross - turn * COST)[on].mean()) if on.any() else 0.0}
