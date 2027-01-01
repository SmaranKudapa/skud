"""Strong industries stay strong in America. Do they in forty other countries, in the years after the study?

Written down on 1 January 2027, before this rule was run on any year of these countries. Only counts of companies, sizes of moves without their direction, and results of random picks had been looked at.
Nothing below may be changed after seeing a result.

Source      Giannikos and Ji, "Industry Momentum at the End of the 20th Century" (International Journal of Business and Economics, 2007; abstract and search summaries read, not the whole paper): 1970 to 2000, the fifth of
            industries that did best in six months beat the worst fifth in the next six, by 0.40% a month in the US and 0.49% in 37 other countries, before costs. Every year asked here comes after that study.
Who loses   Owners who react slowly: news about an industry reaches its smaller and less watched companies late, and people sell what has just risen. Fewer people watch industries outside America.
Why not     Everybody has known it since 1999 (Moskowitz and Grinblatt). In the US its lead since 2000 is about a quarter of what it was (site/centurymill.json). Hwang and Rubesam say that strength among US stocks is gone since 2000.
Not blind   A review of 2023 (Pacific-Basin Finance Journal, summary read) finds strength in single stocks alive outside the US after 2000, and ten rules here have seen US industries in the same years. Oil or technology rise everywhere at
            once, so what the SAME rule made in the US in the same months is taken out, and what is left must count too. We found no study of industries in these countries in these years.
Data        Jensen, Kelly and Pedersen, Global Factor Data (jkpfactors.com, free, no key, CC BY-NC 4.0): monthly gains in dollars of the 11 GICS sectors in each country since July 1999, big companies weighing more but capped. Dead
            companies are in it, and a company's sector is the one it had then. All countries but the US. They revise the past now and then. Never saved here.
Counts      A sector counts if it had 5 companies or more in each of the six months, a country if it has 6 such sectors, a month if it has 5 such countries.
Signal      A sector's gain over six months.
Trade       The two best sectors of each country (about a fifth). Decided at the end of a month, bought a WHOLE MONTH later, since these data have no days and prices of small companies lag. Held six months, a sixth of the money
            each month. Every country gets the same.
Measured    What the two made more than all sectors of their country that counted, averaged over countries. What that owes to moving more or less with the average of all countries is taken out. Costs 0.05% a side, as everywhere here.
            Real costs of sectors in small countries are higher, and most can't be bought in a small account.
Known years Up to 2022. To go on, all of:
            costs  still ahead at double costs.
            luck   at most the bar all stock ideas share (ranked.bar), months remembering the last five. AND what is left after taking out the US result of the same month: at most 5%.
            eras   ahead in 3 of 4 stretches.
Hidden      January 2023 on, opened once and only on a pass: what is left after the US at most 5% luck, and ahead at normal costs. Three years, so a no there proves little.
What follows, fixed now
            Pass: "seen in other countries too", and world funds of sectors that anybody can buy are followed on paper from then on. No such fund is called good because of this test.
            Luck above 30% in known years: lab/ideas-stocks.md says that it wasn't found there, and nobody tries other windows on these countries.
Not judged  Money against SPY.
Also shown  The two worst. Rich and poorer countries. A year instead of six months. The same two sectors for the whole world outside America, which is the form one could buy.
Power       Asked beforehand with this very judge, on the real months up to 2022 in shuffled order, so that no pattern over time was left. 260 histories with nothing built in: 1 passed the bar of 0.2%, 2.7 in 100 reached 5%.
            With a lead built in, 45 histories each: 1.6% a year before costs passed all checks 80 times in 100, 0.8% 7 times. The study's best fifth should be about 2.9% ahead of the average (half the distance to the worst). At half of
            that, 1.5%, it passes roughly 6 times in 10. The hidden years alone, at that size: about 1 time in 3.
"""
import io
import json
import urllib.parse
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

from skud import checks

from . import fundmill, ranked
from .hub import WHO
from .insiders import SEALED, publish

ID, HOME = "sectorsabroad", "https://data.jkpfactors.com/public/"
COST, OWN, LATE = .0005, .05, .05
LOOK, HELD, WAIT, PICK, FIRMS, SECTORS, LANDS = 6, 6, 1, 2, 5, 6, 5
RICH = set("aus aut bel can che deu dnk esp fin fra gbr hkg irl isr ita jpn nld nor nzl prt sgp swe".split())             # MSCI's developed markets
NAMES = {"best": "The two strongest", "worst": "The two weakest", "rich": "Strongest, rich countries", "poorer": "Strongest, poorer countries", "year": "Strongest over a year", "world": "The same two everywhere"}


def get(path):
    with urllib.request.urlopen(urllib.request.Request(HOME + urllib.parse.quote(path), headers=WHO), timeout=120) as f:
        return f.read()


def read(raw):
    """One country: gains (months down, sectors across) and how many companies stood behind each."""
    z = zipfile.ZipFile(io.BytesIO(raw))
    d = pd.read_csv(z.open(z.namelist()[0]), dtype={"gics": str})
    d["date"] = pd.to_datetime(d.date).dt.to_period("M")
    return d.pivot(index="date", columns="gics", values="ret"), d.pivot(index="date", columns="gics", values="n")


def load():
    names = sorted(c for c in json.loads(get("availability.json"))["industry"] if len(c) == 3)
    with ThreadPoolExecutor(4) as pool:
        return dict(zip(names, pool.map(lambda c: read(get(f"industry/[{c}]_[gics]_[monthly]_[vw_cap].zip")), names)))


def same_shape(lands):
    """Every country on the same months and sectors, so that they can be averaged."""
    months = pd.period_range(min(r.index[0] for r, _ in lands.values()), max(r.index[-1] for r, _ in lands.values()), freq="M")
    sectors = sorted({s for r, _ in lands.values() for s in r})
    return {c: (r.reindex(index=months, columns=sectors), n.reindex(index=months, columns=sectors).fillna(0)) for c, (r, n) in lands.items()}


def lead(r, n, look=LOOK, best=True):
    """One country, month by month: what the picks made more than all its sectors that counted (nan if there were none), and the picks' weights."""
    R = r.to_numpy(float)
    gain = np.log1p(r.clip(lower=-.999)).rolling(look, min_periods=look).sum().to_numpy()
    there = np.isfinite(gain) & (n.rolling(look, min_periods=look).min() >= FIRMS).to_numpy()
    W, base, parts = np.zeros(R.shape), np.zeros(R.shape), np.zeros(len(R))
    for t in range(len(R)):
        k = np.flatnonzero(there[t])
        if len(k) < SECTORS:
            continue
        pick = k[np.argsort(-gain[t, k] if best else gain[t, k], kind="stable")[:PICK]]
        on = slice(t + 1 + WAIT, t + 1 + WAIT + HELD)
        W[on, pick] += 1 / PICK
        base[on, k] += 1 / len(k)
        parts[on] += 1
    some = np.maximum(parts, 1)[:, None]
    W, base = W / some, base / some
    known = np.where(np.isfinite(R) & (base > 0), base, 0)
    usual = np.where(known.sum(1) > 0, (known * np.nan_to_num(R)).sum(1) / np.maximum(known.sum(1), 1e-12), np.nan)
    usual[parts == 0] = np.nan
    return np.nansum(W * (np.where(np.isfinite(R), R, usual[:, None]) - usual[:, None]), 1) + 0 * usual, W, usual


def together(lands, **how):
    """All countries in equal parts: lead, fee and the average of all sectors, for months with enough countries."""
    got = [lead(r, n, **how) for r, n in lands.values()]
    L, M = np.array([g[0] for g in got]), np.array([g[2] for g in got])
    fee = np.array([np.abs(np.diff(g[1], axis=0, prepend=0)).sum(1) * COST for g in got])
    on = np.isfinite(L)
    count = np.maximum(on.sum(0), 1)
    d = pd.DataFrame({"lead": np.where(on, L, 0).sum(0) / count, "fee": np.where(on, fee, 0).sum(0) / count, "market": np.where(on, M, 0).sum(0) / count, "lands": on.sum(0)}, next(iter(lands.values()))[0].index)
    return d[d.lands >= LANDS]


def one_world(lands):
    """A sector's gain is its average over all countries in which it has enough companies, and the number of companies is their sum."""
    R, N = np.array([r.to_numpy(float) for r, _ in lands.values()]), np.array([n.to_numpy(float) for _, n in lands.values()])
    ok = np.isfinite(R) & (N >= FIRMS)
    first = next(iter(lands.values()))[0]
    r = np.where(ok.any(0), np.where(ok, R, 0).sum(0) / np.maximum(ok.sum(0), 1), np.nan)
    return pd.DataFrame(r, first.index, first.columns), pd.DataFrame(np.where(ok, N, 0).sum(0), first.index, first.columns)


def without(x, *others):
    """What is left of x, its own average included, after taking out what it owes to the others."""
    A = np.column_stack([np.ones(len(x)), *others])
    return x - A[:, 1:] @ np.linalg.lstsq(A, x, rcond=None)[0][1:]


def score(x):
    return float(x.mean() / fundmill.swing(x) * len(x) ** .5)


def judge(d, us, need):
    """need: for the lead itself. None in hidden time, where only what is left after the US counts."""
    net = (d.lead - d.fee).to_numpy()
    clean = without(net, d.market.to_numpy())
    own = without(net, d.market.to_numpy(), us.reindex(d.index).fillna(0).to_numpy())
    z, p, mine = score(clean), float(checks.tail(score(clean))), float(checks.tail(score(own)))
    left = float((d.lead - (2 if need else 1) * d.fee).mean() * 12)
    good = int(sum(k.mean() > 0 for k in np.array_split(clean, 4)))
    return {"checks": [{"check": "costs", "ok": left > 0, "got": left}, {"check": "luck", "ok": bool(mine <= OWN and p <= need) if need else mine <= LATE, "got": p if need else mine, "z": z, "need": need or LATE, "own part": mine},
                       {"check": "eras", "ok": good >= 3, "got": good}],
            "z": z, "ahead": float(clean.mean() * 12), "own": float(own.mean() * 12), "fees": float(d.fee.mean() * 12), "months": len(d)}


def experiment(lands, need, opened=None):
    """Hidden months are cut off before anything is worked out."""
    def parts(upto):
        cut = same_shape({c: (r[r.index < upto], n[n.index < upto]) for c, (r, n) in lands.items() if (r.index < upto).any()})
        us = cut.pop("usa")
        gain = lead(*us)[0]
        return cut, pd.Series(gain, us[0].index)
    sealed = pd.Period(SEALED, "M")
    cut, us = parts(sealed)
    best = together(cut)
    w, W, usual = lead(*one_world(cut))
    rich, poor = {c: v for c, v in cut.items() if c in RICH}, {c: v for c, v in cut.items() if c not in RICH}
    every = {"best": best.lead, "worst": together(cut, best=False).lead, "rich": together(rich).lead, "poorer": together(poor).lead, "year": together(cut, look=12).lead, "world": pd.Series(w).dropna()}
    res = judge(best, us, need) | {"unit": "months", "from": str(best.index[0]), "lands": [int(best.lands.iloc[0]), int(best.lands.iloc[-1])], "levels": {k: {"n": len(x), "ahead": float(x.mean() * 12) if len(x) else 0.0} for k, x in every.items()}, "sealed": opened}
    if all(c["ok"] for c in res["checks"]) and opened is None:
        cut, us = parts(pd.Period("2100-01", "M"))
        late = together(cut)
        s = judge(late[late.index >= sealed], us, None)
        res["sealed"] = {**s, "ok": bool(s["checks"][0]["ok"] and s["checks"][1]["ok"])}
    return res


def main():
    lands = load()
    print("CHECK", len(lands), "countries, months", min(r.index[0] for r, _ in lands.values()), "to", max(r.index[-1] for r, _ in lands.values()))
    publish(ID, "Strong industries in forty other countries", list(NAMES.values()), "What the chosen sectors made more a year than all sectors of their country, before fees", lambda opened: experiment(lands, ranked.bar(ID), opened))


if __name__ == "__main__":
    main()
