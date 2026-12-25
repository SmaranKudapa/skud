"""Does it pay to insure other people's stocks, by selling a put option on the S&P 500 every month?

Written down on 25 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Why it might work   People pay to be protected from a crash, usually more than the protection turns out to be worth. Who sells it collects the difference, most months. Studied since Whaley (2002) and in Cboe's own indices.
Why it might not    It loses exactly when everything else does, and the premium is known to everybody. Cboe's fact sheet (2025): less money than the index since 2007, with a smaller swing. So hardly more than a calmer way of holding some of the market.
Trade               Cboe's PutWrite index (PUT): every month sell a one-month put at today's level, with all the money kept in short government bills. The index does the arithmetic, from real option prices.
Costs               0.1% of the money a month, for spreads and fees. The index itself has none.
Checks              costs (double). Luck: what is left of each month after taking out bills and its share of SPY's moves (a straight line through the research years) gets a random sign, 20,000 times, with the bar in ranked.py. SPY. Eras.
                    From 20 June 2007, when Cboe began to publish the index. Everything before that was worked out afterwards. To 2022.
Hidden years        2023 on, opened once and only on a pass: p <= 5% and the SPY rule again.
Also shown          Selling calls on stock one owns (BXM), selling a put and buying a cheaper one below it (the iron condor index CNDR does so on both sides). (The put index before 2007 was meant to be shown too, but its file has almost no days from then.)

Index values: Cboe, free. SPY: Tiingo. Neither is saved.
"""
import io
import os
import urllib.request

import numpy as np
import pandas as pd

from skud import bills, checks, engine as E

from . import ranked, timing as T
from .insiders import publish

START, SEALED, COST = pd.Timestamp("2007-06-20"), pd.Timestamp("2023-01-01"), .001


def index(name):
    u = f"https://cdn.cboe.com/api/global/us_indices/daily_prices/{name}_History.csv"
    with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 skud"}), timeout=60) as r:
        d = pd.read_csv(io.BytesIO(r.read()), index_col=0)
    d.index = pd.to_datetime(d.index)
    return d.iloc[:, 0].sort_index()


def left_over(x, m, cash):
    """Each month's gain that neither bills nor SPY explain. x, m: daily returns. Gives (the months, the share of SPY)."""
    k = pd.DataFrame({"x": x, "m": m, "c": cash}).groupby(x.index.to_period("M")).apply(lambda d: (1 + d).prod() - 1)
    a, b = k.x - k.c, k.m - k.c
    beta = float(np.cov(a, b)[0, 1] / b.var())
    return a - beta * b, beta


def luck(v, tries=20000):
    v = np.asarray(v)
    s = np.random.default_rng(0).choice([-1., 1.], (tries, len(v)))
    return float((1 + ((s * v).mean(1) >= v.mean()).sum()) / (1 + tries))


def judge(x, m, cash, need, opened=None):
    """x: the index's daily returns before costs. m: SPY's."""
    fee = pd.Series(np.r_[0, np.diff(x.index.month) != 0].astype(float), x.index) * COST

    def test(keep, limit):
        a, s, c = (x - fee)[keep], m[keep], cash[keep]
        rest, beta = left_over(a, s, c)
        ok, said = checks.beats_spy(a.to_numpy(), s.to_numpy(), c.to_numpy())
        two, p, good = float(left_over(a - fee[keep], s, c)[0].mean() * 12), luck(rest), int(sum(k.mean() > 0 for k in np.array_split(rest.to_numpy(), 4)))
        return {"checks": [{"check": "costs", "ok": two > 0, "got": two}, {"check": "luck", "ok": p <= limit, "got": p, "need": limit}, {"check": "spy", "ok": ok, **said}, {"check": "eras", "ok": good >= 3, "got": good}],
                "stats": E.stats(a.to_numpy()), "spy": E.stats(s.to_numpy()), "beta": beta}
    res = {**test(x.index < SEALED, need), "sealed": opened, "from": str(x.index[0].date())}
    if opened is None and all(c["ok"] for c in res["checks"]):
        t = test(x.index >= SEALED, .05)
        res["sealed"] = {**t, "ok": bool(t["checks"][1]["ok"] and t["checks"][2]["ok"])}
    return res


def main():
    spy, rates = T.tiingo("spy", os.environ["TIINGO_KEY"].strip(), "1993-02-01"), bills.rates()

    def rows(name, a, b):
        d = pd.concat({"x": index(name), "m": spy}, axis=1).dropna().pct_change().dropna()
        d = d[(d.index >= a) & (d.index < b)]
        return d.x, d.m, pd.Series(bills.daily(rates, d.index), d.index)

    def see(name, a=START, b=SEALED):
        v = left_over(*rows(name, a, b))[0]
        return {"n": len(v), "ahead": float(v.mean() * 12)}
    show = {"0": see("PUT"), "1": see("BXM"), "2": see("CNDR")}
    x, m, cash = rows("PUT", START, pd.Timestamp("2100-01-01"))
    publish("insurance", "Insuring other people's stocks", ["Selling puts", "Selling calls on stock you own", "Selling both, with a net"],
            "Gain a year that SPY's own moves don't explain", lambda o: {**judge(x, m, cash, ranked.bar("insurance"), o), "unit": "months", "levels": show})


if __name__ == "__main__":
    main()
