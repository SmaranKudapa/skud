"""Do funds of tax-free bonds that nobody can create or hand back jump in January, once the selling for the taxes is over?

Written down on 31 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Why it might work   These closed-end funds belong almost only to private people who pay tax. Whoever has a loss sells before New Year, whatever the price. A normal fund would be emptied by traders who hand shares back at the value of the bonds, but
                    here that isn't possible, so the price falls below the value and comes back when the selling stops. Starks, Yong and Zheng (2006) found it from 1990 to 2000. Carrion and Zhang (2024) looked again at 605 funds up to 2019: with the bond
                    index taken out, January was 2.07% better than other months in the first study's years, 2.04% from 2001 to 2019 (3.6 standard errors, worked out from their p) and 2.12% from 2007 to 2019. Known since 2006 and not smaller since.
                    The ordinary funds that can hand shares back had 0.10%, nothing. The gain is too small in dollars for large firms.
Why it might not    The study's years are most of ours, so a pass there mainly says that somebody who pays our costs can have it. Its returns seem to leave out payouts, and many funds pay January's money in late December, so perhaps 0.2% of the 2.04%
                    isn't there. Prices at the last close of the year may be the price of a seller in a hurry (hence our higher costs). It is one case a year.
Not the same as     december.py (single stocks down for the year, six Januaries) and the fund mill's "tax clock" (ordinary funds). Nothing here has used closed-end funds before.
Funds               40 closed-end funds of tax-free bonds, all launched before 2001, written down from memory by size and fund house, with those that were merged away since. None was left out for its results. A name without prices is left out and counted.
                    A fund counts in a month if it had at least 200 closes in the 250 trading days before, one of them in the last five, and if its days moved with the average of the others (correlation 0.15 or more), because old names are given to new companies.
Trade               Buy equal parts at the last close of December, sell at the last close of January. The calendar is known years ahead. The rest of the year the money earns what short government bills pay.
Costs               0.15% each way, three times the lab's rule: these funds cost 10 to 15 dollars and the gap between buyers and sellers is a cent or two.
The gain            The funds' month, less bills, less b times what an ordinary fund of long tax-free bonds (VWLTX, or AFTEX if that has no old prices) made over bills. b comes from the months February to December of 2001 to 2022, one number for all years.
Luck                For each year (with at least six months known) one of its months is drawn by chance, 20,000 times. p is how often the average month drawn was as good as the average January. Before costs, as in clock.py.
Checks              costs (the average January's gain is still above nothing at double costs), luck (the lab's shared bar), SPY, eras (3 of 4). The Januaries of 2001 to 2022, 22 cases. A January needs 15 funds.
Hidden years        January 2023 on, opened once and only on a pass: p <= 10%, ahead after costs, and the SPY rule. The bar is wider than usual because there are only four or five cases, and it comes on top of the first.
Not blind           While looking for the study's follow-ups we saw a data firm's monthly notes: the discounts of all closed-end funds hardly moved in January 2021, those of tax-free funds hardly moved in January 2023, and those of bond funds shrank in January 2024.
                    The idea was chosen before that, and the notes speak rather against it.
Also shown          Bought one trading day later. December (nothing expected). The half of the funds that fell most in the year before, and the other half (the losers should do better). MUB, an ordinary fund, since 2008 (nothing expected).
Could it pass?      Asked beforehand. A January's gain swings about 2.4% (worked out from the study's p). On made-up years with rare large swings: at 1.5% (the 2.04%, less 0.2% for the payouts, less a fifth because studies shrink) it
                    passes the luck check 48 times in 100, at 1.0% 15 times, at 1.84% 70 times. The hidden years alone pass 49 times in 100 at 1.5%.

Prices: Tiingo, never saved. Bill rates: US Treasury.
"""
import os
import time
import urllib.error

import numpy as np
import pandas as pd

from skud import bills, checks, engine as E

from . import ranked, timing as T
from .insiders import publish

FUNDS = ("mvf myd myn myi mqy mqt miy mpa bkn mvt mua mhd muc muj nuv nny npp nma nqm nqs nqu npi npm nio nad nxp nac nan "
         "vkq vmo vgm vki vcv evn leo dsm mfm ktf pmm sbi").split()
BONDS, ORDINARY = ("vwltx", "aftex"), "mub"
FIRST, SEALED, COST, LEAST, TRIES, LATE = 2001, 2023, .0015, 15, 20000, .10
LABELS = {"january": "January", "later": "January, bought a day later", "december": "December", "losers": "January, last year's losers", "winners": "January, the other half", "ordinary": "January, an ordinary fund"}


def counted(close, t):
    """Names that may be bought at row t, by what was known then."""
    c = close.iloc[max(t - 250, 0):t + 1]
    c = c.loc[:, (c.notna().sum() >= 200) & c.iloc[-5:].notna().any()]
    v = c.to_numpy(float)
    r = v[1:] / v[:-1] - 1
    r[~(np.abs(r) < .5)] = np.nan
    total, n, out = np.nansum(r, axis=1), np.isfinite(r).sum(axis=1), []
    for k, name in enumerate(c.columns):
        ok = np.isfinite(r[:, k]) & (n > 1)
        x = r[ok, k]
        rest = (total[ok] - x) / (n[ok] - 1)
        if len(x) > 100 and x.std() > 0 and rest.std() > 0 and np.corrcoef(x, rest)[0, 1] >= .15:
            out.append(name)
    return out


def path(close, names, a, b):
    """What one dollar in equal parts of the names became, from row a to row b. A fund that stops being traded stays at its last price."""
    c = close[names].iloc[max(a - 5, 0):b + 1].ffill().iloc[-(b + 1 - a):]
    return (c / c.iloc[0]).mean(axis=1).to_numpy()


def ends(days):
    """{(year, month): (row of the last close before it, row of its last close)} for months that are over."""
    m = days.to_period("M")
    last = {k: i for i, k in enumerate(m)}
    return {(k.year, k.month): (last[k - 1], i) for k, i in last.items() if k - 1 in last and k < m[-1]}


def table(close, bond, idle):
    """One row a month: the funds, the bonds and the bills. And {(year, month): daily path} for the months of the main trade."""
    rows, paths = [], {}
    for (y, m), (a, b) in ends(close.index).items():
        if y < FIRST:
            continue
        names = counted(close, a)
        if len(names) < LEAST:
            continue
        p, cash = path(close, names, a, b), float(np.prod(1 + idle[a + 1:b + 1]) - 1)
        row = {"y": y, "m": m, "n": len(names), "funds": p[-1] - 1 - cash, "bonds": float(bond.iloc[b] / bond.iloc[a] - 1) - cash}
        if m == 1:
            paths[y] = (a, b, p)
            year = close[names].iloc[max(a - 251, 0):a + 1]
            fell = (year.ffill().iloc[-1] / year.bfill().iloc[0]).sort_values(kind="stable").index
            half = len(fell) // 2
            row |= {"later": path(close, names, a + 1, b)[-1] - 1 - cash, "bonds_later": float(bond.iloc[b] / bond.iloc[a + 1] - 1) - cash, "losers": path(close, list(fell[:half]), a, b)[-1] - 1 - cash, "winners": path(close, list(fell[half:]), a, b)[-1] - 1 - cash}
        rows.append(row)
    return pd.DataFrame(rows), paths


def tie(t):
    """How strongly the funds move with the bonds, from February to December of the research years."""
    k = t[(t.m > 1) & (t.y < SEALED)]
    return float(np.cov(k.funds, k.bonds)[0, 1] / k.bonds.var())


def luck(t, seed=0):
    """p, and the average January less the average month. t: months with a column gain. A year counts with January and at least five other months."""
    g, real, fake, usual = np.random.default_rng(seed), [], np.zeros(TRIES), []
    for _, k in t.groupby("y"):
        if (k.m == 1).any() and len(k) >= 6:
            x = k.gain.to_numpy()
            real.append(float(k.gain[k.m == 1].iloc[0]))
            usual.append(x.mean())
            fake += x[g.integers(0, len(x), TRIES)]
    return float((1 + (fake >= sum(real) - 1e-12).sum()) / (1 + TRIES)), float(np.mean(real) - np.mean(usual))


def experiment(close, bond, spy, cash, need, opened=None, ordinary=None):
    """close: the funds' closes. bond, spy, ordinary: closes. cash: rates from skud.bills."""
    days = close.index.intersection(bond.dropna().index).intersection(spy.dropna().index)

    def judge(t, paths, b, first, last, limit):
        """first, last: years, the last one not included."""
        k = t[(t.y >= first) & (t.y < last)].copy()
        k["gain"] = k.funds - b * k.bonds
        jan = k[k.m == 1]
        p, _ = luck(k)
        inside = (days.year >= first) & (days.year < last)
        own = np.r_[bills.daily(cash, days)]
        for y in jan.y:
            a, z, q = paths[y]
            own[a + 1:z + 1] = q[1:] / q[:-1] - 1
            own[a + 1] -= COST
            own[z] -= COST
        own, m, idle = own[inside], spy.reindex(days).pct_change().fillna(0).to_numpy()[inside], bills.daily(cash, days)[inside]
        ok, said = checks.beats_spy(own, m, idle)
        two, parts = float(jan.gain.mean() - 4 * COST), int(sum(x.mean() > 0 for x in np.array_split(jan.gain.to_numpy(), 4) if len(x)))
        z = float(jan.gain.mean() / jan.gain.std() * len(jan) ** .5) if len(jan) > 1 and jan.gain.std() > 0 else 0.0
        c = [{"check": "costs", "ok": bool(two > 0), "got": two}, {"check": "luck", "ok": bool(p <= limit), "got": p, "z": z, "need": limit}, {"check": "spy", "ok": ok, **said}, {"check": "eras", "ok": parts >= 3, "got": parts}]
        return {"checks": c, "stats": E.stats(own), "spy": E.stats(m), "z": z, "cases": len(jan)}, own, m, jan

    early = days[days.year < SEALED]
    early = early.append(days[days.year >= SEALED][:1])                                           # one more day, so that December 2022 counts as over. Its price is not used
    t, paths = table(close.loc[early], bond[early], bills.daily(cash, early))
    b = tie(t)
    res, own, m, jan = judge(t, paths, b, FIRST, SEALED, need)
    say = lambda x: {"n": int(len(x)), "ahead": float(x.mean()) if len(x) else 0.0}
    dec = t[t.m == 12]
    res |= {"unit": "Januaries", "from": f"{int(jan.y.min())}-01-01", "tie": round(b, 2), "funds": [int(jan.n.min()), int(jan.n.max())], "sealed": opened,
            "levels": {"january": say(jan.gain), "later": say(jan.later - b * jan.bonds_later), "december": say(dec.funds - b * dec.bonds), "losers": say(jan.losers - b * jan.bonds), "winners": say(jan.winners - b * jan.bonds)}}
    if ordinary is not None:
        o, rows = ordinary.reindex(early).ffill(), []
        for y, (a, z, _) in paths.items():
            if pd.notna(o.iloc[a]):
                rows.append(o.iloc[z] / o.iloc[a] - bond[early].iloc[z] / bond[early].iloc[a])
        res["levels"]["ordinary"] = say(pd.Series(rows, dtype=float))
    line = lambda q: [round(float(k), 4) for k in np.cumprod(1 + q)[np.linspace(0, len(q) - 1, 90).astype(int)]]
    res |= {"line": line(own), "spy_line": line(m)}
    if all(k["ok"] for k in res["checks"]) and opened is None:
        t, paths = table(close.loc[days], bond[days], bills.daily(cash, days))
        r, *_ , jan = judge(t, paths, b, SEALED, 2100, LATE)
        res["sealed"] = {**r, "ok": bool(r["checks"][1]["ok"] and r["checks"][2]["ok"] and jan.gain.mean() > 2 * COST)}
    return res


def fetch(symbol, key):
    """A free account gets 50 requests an hour and other tests ask too, so a refusal is waited out. None if the name isn't known."""
    for _ in range(12):
        try:
            got = T.tiingo(symbol, key, "2000-01-01")
            return got if len(got) else None
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            if e.code != 429:
                raise
        except KeyError:
            return None
        time.sleep(900)
    raise SystemExit("Tiingo stayed busy for three hours. Trying again with the next run.")


def main():
    key = os.environ["TIINGO_KEY"].strip()
    got = {s: fetch(s, key) for s in FUNDS}
    print("CHECK no prices for", [s for s, x in got.items() if x is None], "| from", {s: str(x.index[0])[:10] for s, x in got.items() if x is not None}, flush=True)
    bond = next((x for x in (fetch(s, key) for s in BONDS) if x is not None and x.index[0] < pd.Timestamp("2000-12-20")), None)
    if bond is None:
        raise SystemExit("No old prices for a fund of tax-free bonds.")
    spy, mub = fetch("spy", key), fetch(ORDINARY, key)
    close = pd.DataFrame({s: x for s, x in got.items() if x is not None}).reindex(spy.index)
    publish("januaryfunds", "Closed-end bond funds in January", list(LABELS.values()), "What a January brought, less what the bonds explain", lambda o: experiment(close, bond, spy, bills.rates(), ranked.bar("januaryfunds"), o, mub))


if __name__ == "__main__":
    main()
