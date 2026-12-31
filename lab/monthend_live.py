"""The end of the month, on months that haven't happened yet. Paper only, nothing is ever bought.

Written down on 31 December 2026, before the first of these months began. Nothing below may be changed after that.

Why         The rule of monthend.py has now been seen in three separate stretches of years: 1987 to 2002 (monthend_old.py, 0.36% a month, 0.05% luck), 2003 to 2022 (0.75%, under 0.01%) and 2023 to 2026 (1.4% luck). No other stock idea here has done
            that. It still has no pass: it makes less money than SPY, because it holds something only four days a month and only in two months of three.
Rule        Unchanged. At the sixth-last close of a month SPY and TLT are 2% or more apart since the month began. Buy the one that did worse at the next close, sell at the month's last close. The first month is January 2027.
Counted     Each month: which one, what it made in those four days, less 0.05% each way, and less what the same fund made in four days on average over the 250 trading days before the decision ("ahead").
Expected    About 0.3% ahead a month with a trade, less than half of 2003 to 2022, because fewer funds hold fixed mixes and more people know. One trade swings about 2.3%, so a year says nothing.
Verdict     Read once, when 60 trades are over (about seven years), or when the doubter's money says so earlier: against somebody who thinks each trade's average is nothing, with stakes fixed here, his chance of ever being beaten 50 times over is
            2% (Ville). Each trade multiplies his opponent's money by 1 + s x ahead / 5%, the average of s = 0.1, 0.25 and 0.5, a loss counted as at most 10%.
            Ahead on 60 trades with at most 5% luck: "still there". Otherwise: "gone".

python -m lab.monthend_live     on the 2nd of a month or later. Safe to run as often as you like.
"""
import json
import os

import numpy as np
import pandas as pd

from skud import checks
from skud.store import ROOT, now

from . import monthend as M, timing as T

BEGIN, COST, STAKES, WIDE, FULL = pd.Timestamp("2027-01-01"), .0005, (.1, .25, .5), .05, 60


def trades(close):
    """close: columns spy and tlt. Months that are over, from January 2027 on."""
    out, months = [], [g for _, g in close.groupby(close.index.to_period("M"))]
    for before, m in zip(months, months[1:-1]):
        if m.index[0] < BEGIN or len(m) < 15:
            continue
        worse, gap = M.choice(before.iloc[-1], m.iloc[-M.LAST])
        if gap < M.GAP:
            continue
        old = close[worse][:m.index[-M.LAST]].pct_change().iloc[-250:]
        made = m[worse].iloc[-1] / m[worse].iloc[-M.LAST + 1] - 1 - 2 * COST
        out.append({"month": f"{m.index[0]:%Y-%m}", "bought": worse.upper(), "made": round(100 * float(made), 2), "ahead": round(100 * float(made - 4 * old.mean()), 2)})
    return out


def told(t):
    a = np.array([x["ahead"] / 100 for x in t])
    money = [float(np.mean([np.prod(1 + s * np.maximum(a[:k], -.1) / WIDE) for s in STAKES])) for k in range(1, len(a) + 1)]
    res = {"at": now(), "trades": t, "needed": FULL, "money": round(max(money), 2) if money else 1.0}
    if len(t) >= FULL:
        b = a[:FULL]
        p = float(checks.tail(b.mean() / b.std(ddof=1) * FULL ** .5))
        res |= {"luck": p, "says": "still there" if p <= .05 else "gone"}
    if money and max(money) >= 50:
        res["says"] = "still there"
    return res


def main():
    key = os.environ["TIINGO_KEY"].strip()
    close = pd.concat({k: T.tiingo(k, key, "2025-06-01") for k in ("spy", "tlt")}, axis=1).dropna()
    res = told(trades(close))
    (ROOT / "data" / "monthend-live.json").write_text(json.dumps(res, indent=1))
    print("::notice::END OF THE MONTH", json.dumps(res)[:3000])


if __name__ == "__main__":
    main()
