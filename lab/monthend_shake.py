"""Is the end-of-the-month trade one lucky setting? A look, with no verdict. It changes nothing about monthend.py, monthend_old.py or monthend_live.py, and no version found here is ever used instead of the rule.

Written down on 31 December 2026, before it was run. What would worry us, said beforehand:
  - the gain is there only at a gap of exactly 2%, or only for exactly these four days
  - the days AFTER the end of the month don't give some of it back or stay flat, but gain as much: then it is only "buy what fell"
  - the same rule at other funds of the same kind (small companies, foreign shares, company bonds, shorter government bonds) shows nothing
Years 1987 to 2022, never the hidden ones. Interest of the old bond funds is spread over the days (see monthend_old.py). Gains are before costs, less what the same fund usually makes in as many days, with their standard error.

python -m lab.monthend_shake
"""
import os

import numpy as np
import pandas as pd

from . import clock as C, monthend_old as O, stale, timing as T

PAIRS = {"large companies, long government bonds": ("vfinx", "vustx"), "small companies, long government bonds": ("naesx", "vustx"), "foreign shares, long government bonds": ("vtrix", "vustx"),
         "large companies, company bonds": ("vfinx", "vwesx"), "large companies, middling government bonds": ("vfinx", "vfitx")}
FLOWS = {"naesx", "vfinx", "vtrix"}                                                                # shares: the value falls when they pay


def gains(close, gap=.02, decide=6, first=5, last=1):
    """Decided at the `decide`-th last close, held from the `first`-th last close to the `last`-th last one (0 and below: closes of the next month)."""
    r, P, out = close.pct_change().fillna(0), close.to_numpy(), []
    x = np.vstack([np.zeros(2), np.cumsum((r - r.mean()).to_numpy(), 0)])
    month = close.index.to_period("M")
    ends = [i for i in range(len(month) - 1) if month[i] != month[i + 1]]
    for a, z in zip(ends, ends[1:]):
        if z - a < 15 or z + 1 - last >= len(close):
            continue
        g = P[z + 1 - decide] / P[a] - 1
        if abs(g[0] - g[1]) >= gap:
            j = int(g[0] > g[1])
            out.append(x[z + 2 - last, j] - x[z + 2 - first, j])
    return np.array(out)


def said(g):
    return f"{100 * g.mean():+.2f}% ({100 * g.std() / len(g) ** .5:.2f}) on {len(g)}" if len(g) > 5 else "too few"


def main():
    key, got = os.environ["TIINGO_KEY"].strip(), {}
    for s in {x for p in PAIRS.values() for x in p}:
        try:
            got[s] = T.tiingo(s, key, "1986-01-01") if s in FLOWS else (1 + stale.split(O.fetch(s, key))[1]).cumprod()
        except Exception as e:
            print("CHECK no prices for", s, type(e).__name__)
    pair = lambda a, b: (lambda c: c[(c.index >= "1986-06-01") & (c.index < C.SEALED)])(pd.concat({"spy": got[a], "tlt": got[b]}, axis=1).dropna())
    main_ = pair("vfinx", "vustx")
    print("::notice::GAP", {f"{g:.0%}": said(gains(main_, g)) for g in (0, .01, .02, .03, .04, .06)})
    print("::notice::DAYS", {n: said(gains(main_, .02, d, f, l)) for n, d, f, l in (("a day earlier", 7, 6, 2), ("as written", 6, 5, 1), ("last two days", 6, 3, 1), ("first two days", 6, 5, 3), ("next month's first four", 6, 1, -3), ("its days 5 to 8", 6, -3, -7), ("mid-month", 16, 15, 11))})
    print("::notice::YEARS", {f"{a} to {b - 1}": said(gains(main_[(main_.index >= f"{a}-01-01") & (main_.index < f"{b}-01-01")])) for a, b in ((1987, 1992), (1992, 1997), (1997, 2002), (2002, 2007), (2007, 2012), (2012, 2017), (2017, 2023))})
    for name, (a, b) in PAIRS.items():
        if a in got and b in got:
            c = pair(a, b)
            print("::notice::PAIR", name, "from", c.index[0].date(), said(gains(c)))


if __name__ == "__main__":
    main()
