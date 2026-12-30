"""Attacks on the first rule that passed all three steps of a mill, to see whether it breaks.   python -m lab.stress

Written down on 30 December 2026, after "Strong for a year, not for two, repair 1" passed the century mill and before any of the numbers below was seen. The marks to reach are fixed here:
  years      ahead in at least 4 of the 5 five-year stretches since 2000, and still ahead without its three best years
  halves     the rule has two parts, fresh strength after good years and calm after bad ones. Both are measured alone. If one does it all, that is said
  moment     the rule changes sides about once in two years, so a few lucky changes could make it. The same changes, moved to 500 other times, must do as well in at most 5 of 100 cases
  neighbours 24 near relatives (other windows, numbers held, days held): at least 20 ahead since 2000, and the middle one with at least half the lead
  delay      bought one day and one week later: at least half the lead is left. Costs of 0.2% each way instead of 0.05%: still ahead
  maps       the same companies sorted into 30, 17 and 12 industries: ahead since 2000 in all three
  funds      32 funds of industries that really existed, from 2008: ahead of holding all of them, at least one standard error, and more than SPY
  factor     what is left of the lead since 2000 once the known strength of single companies (French's momentum factor) is taken out. Told, not judged
These years have been used, so nothing here is new proof. It can only take the rule down. New proof comes from new months.

Returns: Kenneth R. French, Data Library. Funds: Tiingo, private cache. Only totals are saved.
"""
import json
import os
import re

import numpy as np
import pandas as pd

from skud import bills, checks
from skud.store import ROOT, now

from . import centurymill as C, fundmill as F, pickmill as P

OUT = ROOT / "data" / "stress.json"
GOOD = "less(0 * r, total(m, {g}))"
FRESH, CALM = "rank(rank(total(r - m, {a})) - rank(lag(total(r - m, {b}), {a})))", "rank(-spread(r, {s}))"
RULE = f"{FRESH} * {GOOD} + {CALM} * (1 - {GOOD})"
USUAL = {"a": 250, "b": 250, "s": 120, "g": 250}
FROM, END = pd.Timestamp("2000-01-01"), pd.Timestamp("2100-01-01")
FUNDS = "xle xlf xlk xlv xlp xlu xly xli xlb smh igv xbi ibb xhb itb xrt kre kbe kie iyt gdx vnq xme xop xes ihi ihf ihe ita iyz iai pho".split()


def rule(text=RULE, best=8, hold=21, **k):
    return {"name": "x", "best": str(best), "hold": str(hold), "rule": text.format(**(USUAL | k))}


class World:
    """Daily returns of some groups, the bill rate and the market."""
    def __init__(self, r, idle, whole):
        self.r, self.idle, self.whole = r, idle, whole
        grown = (1 + r.fillna(0)).cumprod().where(r.notna())
        self.own = {k: pd.DataFrame({x: grown[k] for x in "ohlc"}) for k in r}

    def held(self, x):
        return P.held({**x, "funds": list(self.r)}, self.own)

    def lead(self, p, first=FROM, last=END, fee=1.0):
        """As in pickmill.look, from ready positions."""
        k = (p.index >= first) & (p.index < last)
        full, cost = p.sum(axis=1)[k], (p.diff().abs().sum(axis=1) * F.COST * fee)[k]
        q, i = self.r[k], self.idle[k]
        usual, mine = q.mean(axis=1).fillna(i) - i, (p[k] * q.fillna(0)).sum(axis=1) + (1 - full) * i - i
        d = pd.DataFrame({"usual": usual, "mine": mine, "fee": cost, "own": mine + i - cost})[full > .99]
        b = float(np.cov(d.mine, d.usual)[0, 1] / d.usual.var())
        return d.assign(extra=d.mine - b * d.usual)

    def look(self, x, **k):
        return P.seen(self.lead(self.held(x), **k))


def short(s):
    return {k: s[k] for k in ("ahead", "z")}


def years(d):
    x = (d.extra - d.fee) * 252
    five = {f"{y}": round(float(x[(x.index.year >= y) & (x.index.year < y + 5)].mean()), 4) for y in range(2000, 2025, 5) if ((x.index.year >= y) & (x.index.year < y + 5)).any()}
    by = x.groupby(x.index.year).sum()
    left = x[~x.index.year.isin(by.sort_values().index[-3:])]
    return {"stretches": five, "best years": [int(y) for y in by.sort_values().index[-3:]], "without them": round(float(left.mean()), 4), "years ahead": f"{int((by > 0).sum())} of {len(by)}", "ok": bool(sum(v > 0 for v in five.values()) >= 4 and left.mean() > 0)}


def moments(w, n=500, seed=0):
    """Both parts are held as they are. Only the days on which the rule stands on one or the other are moved, all by the same number of days, round the end."""
    a, b = w.held(rule(FRESH)), w.held(rule(CALM))
    m = w.r.mean(axis=1)
    good = (m.rolling(250).sum() > 0).astype(float).rolling(21).mean().shift(2)
    k = a.index >= FROM
    a, b, good = a[k], b[k], good[k].to_numpy()
    small = World.__new__(World)
    small.r, small.idle, small.whole = w.r[k], w.idle[k], w.whole[k]
    lead = lambda g: P.seen(small.lead(a.mul(g, axis=0) + b.mul(1 - g, axis=0)))["ahead"]
    real, g = lead(good), np.random.default_rng(seed)
    moved = np.array([lead(np.roll(good, int(s))) for s in g.integers(250, len(good) - 250, n)])
    return {"real": real, "moved, middle": round(float(np.median(moved)), 4), "as good": round(float((moved >= real).mean()), 3), "changes": int((np.diff((good > .5).astype(int)) != 0).sum()), "good times": round(float(good.mean()), 2), "ok": bool((moved >= real).mean() <= .05)}


def neighbours(w):
    out = {}
    for name, k in {"half a year of strength": {"a": 180}, "ten months": {"a": 210}, "older half year": {"b": 180}, "calm over 60 days": {"s": 60}, "calm over 200": {"s": 200}, "mood over 180": {"g": 180}, "mood over 210": {"g": 210}, "mood over 120": {"g": 120}}.items():
        for best, hold in ((8, 21), (5, 21), (12, 42)):
            out[f"{name}, {best} held {hold} days"] = w.look(rule(best=best, hold=hold, **k))["ahead"]
    return out


def main():
    f = C.read(C.fetch("F-F_Research_Data_Factors_daily_CSV.zip"))
    whole = f["mkt-rf"] + f.rf

    def world(name):
        r = C.read(C.fetch(name))
        r = r[r.index.isin(f.index)]
        return World(r, f.rf.reindex(r.index), whole.reindex(r.index))
    w, said = world("49_Industry_Portfolios_daily_CSV.zip"), {"at": now(), "rule": rule()["rule"]}
    p = w.held(rule())
    d = w.lead(p)
    base = P.seen(d)
    half = base["ahead"] / 2
    said["again"] = {**short(base), "own": round(float(d.own.mean() * 252), 4), "market": round(float(w.whole.reindex(d.index).mean() * 252), 4), "swings": round(float(d.own.std() * 252 ** .5), 3), "market swings": round(float(w.whole.reindex(d.index).std() * 252 ** .5), 3)}
    said["years"] = years(d)
    said["halves"] = {"fresh strength always": short(w.look(rule(FRESH))), "calm always": short(w.look(rule(CALM))), "strength of any age instead of fresh": short(w.look(rule(RULE.replace(FRESH, "rank(total(r - m, {a}))")))), "all industries instead of calm ones": None}
    good = (w.r.mean(axis=1).rolling(250).sum() > 0).astype(float).rolling(21).mean().shift(2).fillna(0)
    said["halves"]["all industries instead of calm ones"] = short(P.seen(w.lead(w.held(rule(FRESH)).mul(good, axis=0) + pd.DataFrame(1 / w.r.shape[1], p.index, p.columns).mul(1 - good, axis=0))))
    said["moment"] = moments(w)
    n = neighbours(w)
    v = sorted(n.values())
    said["neighbours"] = {"ahead": f"{sum(x > 0 for x in v)} of {len(v)}", "middle": round(float(np.median(v)), 4), "worst": [min(n, key=n.get), v[0]], "ok": bool(sum(x > 0 for x in v) >= 20 and np.median(v) >= half)}
    late = {k: short(P.seen(w.lead(p.shift(s).fillna(0)))) for k, s in (("a day later", 1), ("a week later", 5))}
    dear = w.lead(p, fee=4)
    said["delay"] = {**late, "four times the costs": short(P.seen(dear)), "ok": bool(min(x["ahead"] for x in late.values()) >= half and P.seen(dear)["ahead"] > 0)}
    said["maps"] = {}
    for k in (30, 17, 12):
        said["maps"][str(k)] = short(world(f"{k}_Industry_Portfolios_daily_CSV.zip").look(rule(best=max(2, round(k * 8 / 49)))))
    said["maps"]["ok"] = bool(all(x["ahead"] > 0 for x in said["maps"].values()))
    try:
        u = C.read(C.fetch("F-F_Momentum_Factor_daily_CSV.zip")).iloc[:, 0].reindex(d.index)
        x = np.column_stack([np.ones(len(d)), u.fillna(0)])
        y = (d.extra - d.fee).to_numpy()
        c, *_ = np.linalg.lstsq(x, y, rcond=None)
        e = y - x @ c
        said["factor"] = {"tie": round(float(c[1]), 2), "ahead": round(float(c[0] * 252), 4), "z": round(float(c[0] / (e.std() / np.sqrt(len(y)))), 2)}
    except Exception as e:
        said["factor"] = repr(e)[:80]
    key = os.environ["TIINGO_KEY"].strip()
    own = {s: F.prices(s, key, 30)["c"] for s in ["spy", *FUNDS]}
    days = own["spy"].index
    r = pd.DataFrame({s: own[s].reindex(days).pct_change(fill_method=None) for s in FUNDS})
    spy = own["spy"].pct_change()
    z = World(r, pd.Series(bills.daily(bills.rates(), days), days), spy)
    said["funds"] = {"known in 2008": int(r.loc["2008-01"].notna().all().sum())}
    for name, x in {"the rule": rule(best=5), "fresh strength always": rule(FRESH, best=5), "calm always": rule(CALM, best=5)}.items():
        d = z.lead(z.held(x), first=pd.Timestamp("2008-07-01"))
        ok, _ = checks.beats_spy(d.own.to_numpy(), spy.reindex(d.index).to_numpy(), z.idle.reindex(d.index).to_numpy())
        said["funds"][name] = {**short(P.seen(d)), "own": round(float(d.own.mean() * 252), 4), "spy": round(float(spy.reindex(d.index).mean() * 252), 4), "beats spy": ok}
        if name == "the rule":
            said["funds"]["stretches"] = years(d)["stretches"]
            said["funds"]["ok"] = bool(P.seen(d)["z"] >= 1 and ok)
    said["held"] = {k: bool(v["ok"]) for k, v in said.items() if isinstance(v, dict) and "ok" in v}
    OUT.write_text(json.dumps(said, indent=1), encoding="utf-8")
    print("::notice::STRESS", json.dumps(said))


if __name__ == "__main__":
    main()
