"""Closed-end funds of tax-free bonds in January, on Januaries that haven't happened yet.

Written down on 31 December 2026 at 05:00 New York time, before the close at which the first of these trades begins. Nothing below may be changed after that. Nothing is ever bought.

Why         januaryfunds.py came closer than any other of our stock ideas. January was 1.66% better than the bonds explain on 22 Januaries (2.9 standard errors), and the four hidden ones from 2023 to 2026 were all ahead. It still did
            NOT pass there: 11.8% luck where 10% was allowed, and no better than SPY. Those four are opened now, so only new Januaries can say more.
Rule        Exactly as in januaryfunds.py: the same funds, equal parts, bought at the last close of December, sold at the last close of January, 0.15% each way, the bonds taken out with the same number b, found on 2001 to 2022.
Shown       Each January from 2027 on: what the funds made less costs, what is left once the bonds are taken out, and how many of the months from 2001 to 2026 were as good.
Expected    About 0.5% a January after costs, half of what the old years say, because the hidden Januaries made 0.8% before costs. One January swings about 2%, so a single one says next to nothing.
Verdict     Not before January 2031 is over. Then the five from 2027 on alone: average after costs above nothing, at least four of five ahead, and at most a 10% chance of luck, drawn as in januaryfunds.py from the months of the same years.

python -m lab.januaryfunds_live     in February or later. Before that it says so and stops.
"""
import json
import os

import numpy as np
import pandas as pd

from skud import bills
from skud.store import ROOT, now

from . import januaryfunds as J

BEGIN, ENOUGH = 2027, 5


def count(close, bond, cash):
    """Every January from 2027 on that is over."""
    days = close.index.intersection(bond.dropna().index)
    t, _ = J.table(close.loc[days], bond[days], bills.daily(cash, days))
    b = J.tie(t)
    t["gain"] = t.funds - b * t.bonds
    old = t[t.y < BEGIN].gain
    out = [{"year": int(x.y), "funds": int(x.n), "made": round(100 * (x.funds - 2 * J.COST), 2), "ahead": round(100 * (x.gain - 2 * J.COST), 2), "as good": round(float((old >= x.gain).mean()), 3)} for x in t[(t.m == 1) & (t.y >= BEGIN)].itertuples()]
    res = {"at": now(), "tie": round(b, 2), "januaries": out}
    if len(out) >= ENOUGH:
        first = t[(t.y >= BEGIN) & (t.y < BEGIN + ENOUGH)]
        ahead, p = [x["ahead"] for x in out[:ENOUGH]], J.luck(first)[0]
        res |= {"luck": p, "ok": bool(np.mean(ahead) > 0 and sum(a > 0 for a in ahead) >= 4 and p <= .10)}
    return res


def main():
    if pd.Timestamp.now(tz="UTC") < pd.Timestamp(f"{BEGIN}-02-01 12:00", tz="UTC"):
        return print("The first January isn't over.")
    key = os.environ["TIINGO_KEY"].strip()
    bond = next(x for x in (J.fetch(s, key) for s in J.BONDS) if x is not None and x.index[0] < pd.Timestamp("2000-12-20"))
    close = pd.DataFrame({s: x for s in J.FUNDS if (x := J.fetch(s, key)) is not None}).reindex(J.fetch("spy", key).index)
    res = count(close, bond, bills.rates())
    (ROOT / "data" / "januaryfunds-live.json").write_text(json.dumps(res, indent=1))
    print("::notice::JANUARIES", json.dumps(res))


if __name__ == "__main__":
    main()
