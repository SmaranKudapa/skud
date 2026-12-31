"""The end of the month, on the years before anybody here looked: 1987 to 2002, with old mutual funds.

Written down on 31 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Why now     All stock ideas looked at together tonight: ideas about picking companies are spread like luck, ideas about days when somebody must trade are not (9 of 22 more than 2 standard errors ahead). Nearly all of them faded in the hidden
            years. monthend.py is the one that didn't: 1.4% luck from 2023 on, ahead in 3 of 4 stretches. It failed there on one point only, less money than SPY, as anything must that is invested 12% of the time while SPY makes 19% a year.
            The hidden years are used up. The years before 2003 are not.
Question    The rule of monthend.py, unchanged: at the sixth-last close of a month stocks and long government bonds are 2% or more apart since the month began. Buy the one that did worse at the next close, sell at the month's last.
Funds       VFINX (an S&P 500 fund) and VUSTX (long government bonds), because SPY began in 1993 and TLT in 2002. Their closes are the values of what they hold. From 1987 on, or from the first year both have prices.
Not blind   Harvey, Mazzoleni and Melone (2025), whose study gave the idea, find the push from 1997 to 2023 and nothing from 1961 to 1997. So 1987 to 1996 and 1997 to 2002 are also shown apart. If they are right, the first part is nothing.
Checks      costs (0.1% each way, twice), luck as corrected in monthend.py (the same rule ending at a random other time of the month), SPY's rule with VFINX, eras. Luck may be at most 5%, not the lab's shared bar: this is one fixed rule, asked once,
            on years that had no part in finding it.
What follows, fixed now
            Luck at most 5%: "seen in three separate stretches of years", and the rule is followed on paper from 2027 on. Between 5% and 30%: nothing is changed. Above 30%: the good years after 2003 are called what they probably were, a push that
            exists only while everybody holds fixed mixes, or luck.
Also shown  A recount, for reading only: the hidden years of monthend.py with the interest that idle money earns. That test, written on 23 December, paid none, while every test since 24 December does. The verdict given stays as it is.
Power       Asked beforehand, roughly: 110 months, 0.37% a month (half of what came later), swinging 2.3%: about one chance in two.

Correction, made an hour after the first result, which looked too good (0.40% a month, luck 0.015%). VUSTX earns its interest day by day and pays it out at the end of the month, but the adjusted prices credit the whole month on the day it is paid.
That is one of the four days this rule holds, so in every month in which it bought bonds it was given a month's interest for four days, about half a percent. The other times it is compared with were not. A fault of the data, not of the rule: now the
interest is spread over the days in which it was earned, as stale.py did from the start. VFINX is left as it was, because its value really falls when it pays. monthend.py isn't touched by this: TLT pays at the START of a month, outside the days held.
Nothing else changed. The first result is kept in lab/ideas-stocks.md.

Second correction, 31 December 2026: the luck check is monthend.straight now, which is stricter (see monthend.py). The bar is still 5%.

Prices: Tiingo, never saved. Bill rates: US Treasury.
"""
import os

import numpy as np
import pandas as pd

from skud import bills, checks, engine as E

from . import clock as C, monthend as M, stale, timing as T
from .insiders import publish

FIRST, MIDDLE, END, COST, LIMIT = "1987-01-02", pd.Timestamp("1997-01-01"), pd.Timestamp("2003-01-01"), .001, .05


def experiment(close):
    """close: columns spy (the stock fund) and tlt (the bond fund). Nothing from 2003 on is used."""
    close = close[(close.index >= "1986-06-01") & (close.index < END)].dropna()
    start = max(pd.Timestamp(FIRST), close.index[0] + pd.Timedelta(days=60))
    h = M.holding(close)
    days = close.index >= start
    r, pos = close.pct_change().fillna(0)[days], h["all"][days].to_numpy(float)
    own = (pos * r.to_numpy()).sum(1) - np.abs(np.diff(pos, axis=0, prepend=0)).sum(1) * COST
    p, g = M.fair_luck(close, start, END)
    ok, said = checks.beats_spy(own, r["spy"].to_numpy())
    two, parts = E.stats(own - np.abs(np.diff(pos, axis=0, prepend=0)).sum(1) * COST)["yearly"], int(sum(k.mean() > 0 for k in np.array_split(g[:, 0], 4)))
    c = [{"check": "costs", "ok": bool(two > 0), "got": two}, {"check": "luck", "ok": bool(p <= LIMIT), "got": p, "need": LIMIT, "first": M.drawn(g)}, {"check": "spy", "ok": ok, **said}, {"check": "eras", "ok": parts >= 3, "got": parts}]
    part = lambda a, b: {"n": int((M.fair_luck(close, a, b)[1][:, 0] != 0).sum()), "ahead": float(np.mean([v for v in M.fair_luck(close, a, b)[1][:, 0] if v] or [0]))}
    return {"checks": c, "stats": E.stats(own), "spy": E.stats(r["spy"].to_numpy()), "unit": "months", "from": str(start.date()), "sealed": None, "levels": {"all": part(start, END), "early": part(start, MIDDLE), "late": part(MIDDLE, END)}}


def left(days):
    """Trading days left in the month."""
    s = pd.Series(range(len(days)), days).groupby(days.to_period("M"))
    return (s.transform("size") - s.cumcount() - 1).to_numpy()


def fetch(symbol, key):
    ask = stale.urllib.request.Request(f"https://api.tiingo.com/tiingo/daily/{symbol}/prices?startDate=1986-01-01&columns=date,close,divCash,splitFactor", headers={"Authorization": f"Token {key}"})
    with stale.urllib.request.urlopen(ask, timeout=120) as f:
        got = pd.DataFrame(stale.json.load(f))
    got.index = pd.DatetimeIndex([pd.Timestamp(x[:10]) for x in got.pop("date")])
    return got.sort_index()


def recount(close, cash):
    """The hidden years of monthend.py, with and without interest on idle money. For reading only."""
    r, h = close.pct_change().fillna(0), M.holding(close)["all"]
    k = (close.index >= C.SEALED) & (close.index < close.index[-1])
    pos, x, idle = h[k].to_numpy(float), r[k].to_numpy(), bills.daily(cash, close.index[k])
    own = (pos * x).sum(1) - np.abs(np.diff(pos, axis=0, prepend=0)).sum(1) * COST
    paid = own + idle * (1 - pos.sum(1))
    return {"without": round(E.stats(own)["yearly"], 4), "with": round(E.stats(paid)["yearly"], 4), "spy": round(E.stats(x[:, 0])["yearly"], 4), "SPY's rule": checks.beats_spy(paid, x[:, 0], idle)}


def main():
    key = os.environ["TIINGO_KEY"].strip()
    raw = fetch("vustx", key)
    early = raw[raw.index < END]
    print("::notice::CHECK VUSTX from", early.index[0].date(), "| payouts a year", round((early.divCash > 0).sum() / (len(early) / 252), 1), "| paid in the last four days of a month", round(float((left(early.index) < 4)[early.divCash > 0].mean()), 2),
          "| average payout", round(float((early.divCash / early.close)[early.divCash > 0].mean()), 4))
    old = pd.concat({"spy": T.tiingo("vfinx", key, "1986-01-01"), "tlt": (1 + stale.split(raw)[1]).cumprod()}, axis=1).dropna()
    new = pd.concat({k: T.tiingo(k, key, "2002-06-01") for k in ("spy", "tlt")}, axis=1).dropna()
    print("::notice::RECOUNT month end, hidden years:", recount(new, bills.rates()))
    publish("monthend_old", "The end of the month, before 2003", ["1987 to 2002", "Up to 1996", "From 1997"], "What the one that did worse then made in four days, compared with usual", lambda opened: experiment(old))


if __name__ == "__main__":
    main()
