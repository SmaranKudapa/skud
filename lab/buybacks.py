"""Do companies that are buying back a lot of their own shares do better?

Written down on 23 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Why it might work   Pontiff and Woodgate (2008) and others found that companies with a shrinking number of shares beat those with a growing one: bosses buy
                    back when they think the price is low, and each remaining share owns more of the company.
Why it might not    Later work found the effect weaker or gone after about 2003, when buybacks became routine.
Measure             Shares = profit divided by profit per share, from the results of the same quarter a year apart. Only when profit per share is at least
                    50 cents either way in both, or rounding would drown it. Changes beyond 25% are left out: those are share splits and mergers.
Signal              The number of shares fell by 5% or more in a year, on the day new results came out.
Trade               Buy at the close of the day after the first day the stock could react. Hold 63 trading days. The stock must trade $2 million a day.
                    Costs 0.25% each way.
Compared with       The 50 stocks most like it that day in trading volume, recent return and jumpiness.
Checks              costs, luck (p <= 1%), SPY, eras. 2016 to 2022.
Hidden years        2023 on, opened once and only on a pass: p <= 1% and the SPY rule again.
Also shown          Companies whose share count grew by 5% or more, and those in between. For understanding only.

Results: ZipLime's earnings calendar (Apache 2.0), from SEC filings. Prices: Alpaca. Bill rates: US Treasury.
"""
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from skud import bills
from skud.alpaca import keys, sign_in

from . import hub, insiders as L

LEVELS, SMALL, FAR, MOVE, HOLD, LATE = ("More shares", "About the same", "Fewer shares"), 0.5, 0.25, 0.05, 63, .01


def counts(d):
    """Change in the number of shares over a year, for each release."""
    d = d[(d.form == "8-K") & (d.quarters == 1) & (d.eps_quality == "ok") & (d.eps_diluted.abs() >= SMALL) & d.net_income.notna()].sort_values("announced_at").drop_duplicates(["cik", "period_end"])
    d = pd.DataFrame({"cik": d.cik.to_numpy(), "symbol": d.symbol.to_numpy(), "filed": pd.to_datetime(d.first_tradeable_session).to_numpy(), "end": pd.to_datetime(d.period_end).to_numpy(), "shares": (d.net_income / d.eps_diluted).to_numpy(float)})
    d = d[d.shares > 0].sort_values("end")
    old = d[["cik", "end", "shares"]].assign(end=d.end + pd.Timedelta(days=365))
    m = pd.merge_asof(d, old.sort_values("end"), on="end", by="cik", suffixes=("", "_old"), tolerance=pd.Timedelta(days=10), direction="nearest").dropna(subset=["shares_old", "filed"])
    m["change"] = m.shares / m.shares_old - 1
    return m[m.change.abs() <= FAR].sort_values("filed").reset_index(drop=True)


def signals(m):
    pick = lambda q: m.loc[q, ["symbol", "filed"]].reset_index(drop=True)
    return {"More shares": pick(m.change >= MOVE), "About the same": pick(m.change.abs() < MOVE), "Fewer shares": pick(m.change <= -MOVE)}


def main():
    last = pd.Timestamp(datetime.now(timezone.utc).date())
    m, rates = counts(hub.calendar("earnings")), bills.rates()
    print(len(m), "share counts compared; change:", m.change.describe().round(3).to_dict())
    host, headers = sign_in(*keys())
    spy, years = L.spy_returns(host, headers, last), {}
    for y in range(2016, last.year + 1):
        mine = m[m.filed.dt.year == y]
        years[y] = (signals(mine), *L.prices(y, sorted(set(mine.symbol)), host, headers, last))
        print(y, {k: len(v) for k, v in years[y][0].items()}, years[y][1].shape[1], "stocks with prices", flush=True)
    L.publish("buybacks", "Companies buying back their shares", list(LEVELS), "Average gain over similar stocks in the three months after, before fees",
              lambda o: L.experiment(years, spy, o, levels=LEVELS, main="Fewer shares", hold=HOLD, cash=rates, late=LATE))


if __name__ == "__main__":
    main()
