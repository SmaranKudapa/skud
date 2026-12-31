"""The end of the month in Japan and Europe: is whichever of shares and government bonds did worse pushed up there too?

Written down on 31 December 2026, before this rule was run on any year of these markets. Nothing below may be changed after seeing a result.

Why         The end-of-the-month trade is the one stock idea here that held in three separate stretches of years (monthend.py, monthend_old.py), all of them American. If the reason is right, funds that promise a fixed mix, it must be there wherever such
            funds are large: Japan's public pension fund is the largest in the world, and Europe's insurers and pension funds hold mostly bonds. If it is only there in America, that speaks for luck, or for something else than the reason given.
Not blind   Harvey, Mazzoleni and Melone (2025, read in part), whose study gave the idea, report that the AMERICAN gap between shares and bonds also foretells foreign share indexes, from 1997 to 2023. Nobody we found asks a market's OWN gap. So the months
            in which America's rule was quiet, or said the opposite, are shown apart: only they speak for a push of its own.
Markets     Japan from July 1990: all shares (Ken French's library, in dollars, payouts included, turned into yen with the Federal Reserve's daily rate) and a ten-year government bond, worked out from the finance ministry's daily yields.
            Europe from January 1999, when the euro began: all shares of its developed markets, Britain included (the same library, in euros) and a ten-year German government bond, from the Bundesbank's daily yields.
            A bond's day: bought at the evening's yield with that yield as its coupon, sold a day later at the new one.
Rule        That of monthend.py, unchanged. At the sixth-last close of a month the two are 2% or more apart since the month began: buy the one that did worse at the next close, sell at the month's last. Half the money for each market.
Measured    What the trade made less what the same thing usually makes in as many days.
Known years Up to 2022. To go on, all of: ahead at double costs (0.05% a side, so 0.2% a trade), luck at most 5%, ahead in 3 of 4 stretches.
            Luck: the same rule ending 5 to 16 trading days later, their average for each month, the same for both markets, so that "buy what fell" on any day is taken out. 5% and not the shared bar for the reason given in monthend_old.py: one
            fixed rule, found elsewhere, asked once in places that had no part in finding it.
Hidden      January 2023 on, opened once and only on a pass: luck at most 10%, ahead at normal costs. Few months, so a no there proves little.
What follows, fixed now
            Pass: "seen in other countries too", and both markets are followed on paper with funds anybody can buy. Known years between 5% and 30% luck: nothing is changed. Above 30%: the page of the American trade says that it wasn't found elsewhere.
Not judged  Money against SPY. This is a trade of four days, and it assumes that the currency is hedged for nothing and idle money earns nothing.
Also shown  Each market alone. Only months in which the American rule was quiet or pointed the other way. The bonds' last three days in ALL months: indexes grow longer at month-end there too (longer.py).
Power       (With the luck check as it was that morning. The straight one, monthend.straight, is a little harder.) Asked beforehand, on trades moved to other days only: 388 months, 67 and 62 in 100 with a gap, half of the money swings 1.4% a month. If a trade is worth 0.36% as in America before 2003, it passes the luck check 88 times in 100, at half of
            that 41 times. The hidden years alone: 42 and 23 times.

Everything is free and needs no key: Ken French's library, Federal Reserve (FRED), Japan's Ministry of Finance, Deutsche Bundesbank.
"""
import io
import urllib.request

import numpy as np
import pandas as pd

from skud import engine as E

from . import centurymill as L, clock as C, monthend as M, payback as P
from .hub import WHO
from .insiders import publish

COST, NEED, LATE, YEARS = .0005, .05, .10, 10
JAPAN = "https://www.mof.go.jp/english/policy/jgbs/reference/interest_rate/"
GERMANY = "https://api.statistiken.bundesbank.de/rest/data/BBSIS/D.I.ZST.ZI.EUR.S1311.B.A604.R10XX.R.A.A._Z._Z.A?format=csv&lang=en"
FRED = "https://fred.stlouisfed.org/graph/fredgraph.csv?id="
NAMES = {"all": "Japan and Europe", "japan": "Japan", "europe": "Europe", "own": "America's rule quiet or opposite", "bonds": "Bonds' last three days, all months"}


def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=WHO), timeout=120) as f:
        return f.read()


def shares(name):
    """Daily gains of all shares of a region, in dollars, payouts included."""
    d = L.read(L.fetch(name)).dropna()
    return d["mkt-rf"] + d["rf"]


def series(raw, skip=0):
    """day,number files. Whatever isn't a number is left out."""
    d = pd.read_csv(io.BytesIO(raw), skiprows=skip, header=None, usecols=[0, 1], names=["day", "x"], dtype=str)
    s = pd.Series(pd.to_numeric(d.x, errors="coerce").to_numpy(), pd.to_datetime(d.day, errors="coerce"))
    return s[s.index.notna()].dropna().sort_index()


def fred(name):
    return series(get(FRED + name), 1)


def germany():
    raw = get(GERMANY)
    return series(raw, next(i for i, x in enumerate(raw.decode("utf-8-sig").splitlines()) if x[:4].isdigit()))


def japan():
    """The ministry's long table and the one of the running month."""
    out = []
    for name in ("historical/jgbcme_all.csv", "jgbcme.csv"):
        d = pd.read_csv(io.BytesIO(get(JAPAN + name)), skiprows=1, dtype=str, encoding="latin-1")
        s = pd.Series(pd.to_numeric(d[f"{YEARS}Y"], errors="coerce").to_numpy(), pd.to_datetime(d["Date"], errors="coerce"))
        out.append(s[s.index.notna()].dropna())
    s = pd.concat(out).sort_index()
    return s[~s.index.duplicated()]


def bond(y, years=YEARS):
    """Daily gains of a bond that always has `years` to run. y: yields in percent, interest twice a year."""
    y = y / 100
    gone, coupon = pd.Series(y.index, y.index).diff().dt.days / 365, y.shift()
    left = years - gone
    worth = (1 + y / 2) ** (-2 * left)
    price = (coupon / y.where(y.abs() > 1e-9) * (1 - worth) + worth).fillna(1 + coupon * left)
    return (price + coupon * gone - 1).fillna(0)


def pair(stock, per_dollar, y):
    """Shares and bonds in the country's own money, on the days on which its shares are traded. Named spy and tlt, so that monthend.py can read them."""
    days = stock.index[stock.index >= max(per_dollar.index[0], y.index[0])]
    s = (1 + stock[days]).cumprod() * per_dollar.reindex(days, method="ffill")
    b = (1 + bond(y)).cumprod().reindex(days, method="ffill")
    return pd.concat({"spy": s, "tlt": b}, axis=1)


def loser(gain):
    return int(gain[0] > gain[1]) if abs(gain[0] - gain[1]) >= M.GAP else None


def table(close, start, end, choose=loser, level=False):
    """One row a month: what was made from the fifth-last to the last close, less the usual, really (first column) and with everything moved 5 to 16 trading days later. 0 if nothing was bought.
    choose: gains since the month began -> column bought, or None. level: gains are counted against the average of all columns."""
    close = close[close.index < end]
    r, Q, month = close.pct_change().fillna(0), close.to_numpy(), close.index.to_period("M")
    if level:
        r = r.sub(r.mean(axis=1), axis=0)
    inside = close.index >= start
    x = np.vstack([np.zeros(r.shape[1]), np.cumsum((r - r[inside].mean()).to_numpy(), 0)])
    last, out = [i for i in range(len(month) - 1) if month[i] != month[i + 1]], {}
    for a, b in zip(last, last[1:]):
        if b - a < 15 or b + 16 >= len(close) or not inside[a + 1]:
            continue
        row = []
        for later in [0, *range(5, 17)]:
            z = b + later                                                                          # the last day held. The signal is five closes earlier
            k = choose(Q[z - 5] / Q[a + later] - 1)
            row.append(0.0 if k is None else x[z + 1, k] - x[z - 3, k])
        out[month[b]] = row
    return pd.DataFrame(out).T


def side(close):
    """{month: which one was bought, or None}"""
    Q, month = close.to_numpy(), close.index.to_period("M")
    last = [i for i in range(len(month) - 1) if month[i] != month[i + 1]]
    return {month[b]: loser(Q[b - 5] / Q[a] - 1) for a, b in zip(last, last[1:]) if b - a >= 15}


def held(close):
    """1 on the days whose gain is earned."""
    pos, Q, month = np.zeros(close.shape), close.to_numpy(), close.index.to_period("M")
    last = [i for i in range(len(month) - 1) if month[i] != month[i + 1]]
    for a, b in zip(last, last[1:]):
        k = loser(Q[b - 5] / Q[a] - 1) if b - a >= 15 else None
        if k is not None:
            pos[b - 3:b + 1, k] = 1
    return pos


def money(close, start, end):
    """Daily results of one market's trade, after costs. Idle money earns nothing."""
    close = close[close.index < end]
    k = close.index >= start
    pos, r = held(close)[k], close.pct_change().fillna(0).to_numpy()[k]
    return pd.Series((pos * r).sum(1) - np.abs(np.diff(pos, axis=0, prepend=0)).sum(1) * COST, close.index[k])


def last_days(close, start, end, n=3):
    """The bond's gain in the last n days of each month, less its usual."""
    r = close["tlt"].pct_change().fillna(0)
    r = r[(r.index >= start) & (r.index < end)]
    month = r.index.to_period("M")
    left = pd.Series(range(len(r)), r.index).groupby(month).transform(lambda k: k.max() - k)
    k = ((left < n) & (month < month[-1])).to_numpy()
    return (r - r.mean())[k].groupby(month[k]).sum()


def judge(pairs, america, start, end, limit, double):
    t = {k: table(c, start, end) for k, c in pairs.items()}
    both = sum(v.reindex(sorted(set().union(*(u.index for u in t.values())))).fillna(0) for v in t.values()) / len(t)
    g, p = both.to_numpy(), P.luck(both.to_numpy())
    done = np.concatenate([v[0][v[0] != 0] for v in t.values()])
    us, here = side(america[america.index < end]), {k: side(c[c.index < end]) for k, c in pairs.items()}
    own = [v for k in pairs for m, v in t[k][0].items() if v != 0 and us.get(m) != here[k].get(m)]
    say = lambda x: {"n": len(x), "ahead": float(np.mean(x)) if len(x) else 0.0}
    left, parts = float(done.mean() - (4 if double else 2) * COST), int(sum(k.mean() > 0 for k in np.array_split(g[:, 0], 4)))
    x = pd.concat({k: money(c, start, end) for k, c in pairs.items()}, axis=1).fillna(0).mean(axis=1)
    m = america["spy"].pct_change().reindex(x.index).fillna(0)
    levels = {"all": say(done)} | {k: say(v[0][v[0] != 0]) for k, v in t.items()} | {"own": say(own), "bonds": say(np.concatenate([last_days(c, start, end) for c in pairs.values()]))}
    return {"checks": [{"check": "costs", "ok": left > 0, "got": left}, {"check": "luck", "ok": p <= limit, "got": p, "z": float(g[:, 0].mean() / g[:, 0].std() * len(g) ** .5), "need": limit}, {"check": "eras", "ok": parts >= 3, "got": parts}],
            "stats": E.stats(x.to_numpy()), "spy": E.stats(m.to_numpy()), "levels": levels}


def experiment(pairs, america, opened=None):
    """pairs: {"japan": .., "europe": ..}, america: closes with columns spy (shares) and tlt (bonds)."""
    first, end = min(c.index[0] for c in pairs.values()), max(c.index[-1] for c in pairs.values()) + pd.Timedelta(days=1)
    res = judge(pairs, america, first, C.SEALED, NEED, True) | {"unit": "trades", "from": str(first.date()), "sealed": opened}
    if all(c["ok"] for c in res["checks"]) and opened is None:
        s = judge(pairs, america, C.SEALED, end, LATE, False)
        res["sealed"] = {**s, "ok": bool(s["checks"][0]["ok"] and s["checks"][1]["ok"])}
    return res


def markets():
    one = pd.Series(1.0, [pd.Timestamp("1960-01-01")])
    return ({"japan": pair(shares("Japan_3_Factors_Daily_CSV.zip"), fred("DEXJPUS"), japan()), "europe": pair(shares("Europe_3_Factors_Daily_CSV.zip"), 1 / fred("DEXUSEU"), germany())},
            pair(shares("F-F_Research_Data_Factors_daily_CSV.zip")["1990-01-01":], one, fred("DGS10")))


def main():
    pairs, america = markets()
    for k, c in {**pairs, "america": america}.items():
        print("CHECK", k, "from", c.index[0].date(), "to", c.index[-1].date(), "| days", len(c), "| days without a move of shares, of bonds", int((c.spy.pct_change() == 0).sum()), int((c.tlt.pct_change() == 0).sum()))
    publish("farshares", "The end of the month in Japan and Europe", list(NAMES.values()), "What the one that did worse then made in four days, compared with usual", lambda opened: experiment(pairs, america, opened))


if __name__ == "__main__":
    main()
