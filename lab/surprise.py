"""Do stocks keep climbing for weeks after surprisingly good company results?

Written down on 23 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Why it might work   The best-known pattern in this field: prices are said to take weeks to catch up with good news.
Why it might not    It has been famous since the 1980s. Several studies find it has faded, mostly in larger companies.
Signal              Two things at once. Profit per share beat the same quarter a year ago by at least 2 times that company's usual surprise,
                    and the stock beat SPY by 3% or more on the first day it could react. Only companies whose ticker that day is known.
Trade               Buy at the close of the day AFTER that first day. Hold 40 trading days, which ends before the next results are due. The
                    stock must trade $2 million a day. Costs 0.25% each way.
Compared with       The 50 stocks most like it that day in trading volume, recent return and jumpiness, so a hot streak alone doesn't count.
Checks              costs, luck (daily gain over lookalikes, p <= 1%), SPY (at most 1/20 of the money per trade), eras. 2016 to 2022.
Hidden years        2023 on, opened once and only on a pass: p <= 5% and the SPY rule again.
Also shown          Good numbers alone, and a price jump alone. For understanding only; they cannot pass anything.

Release times and results: ZipLime's earnings calendar (Apache 2.0), from SEC filings. Prices: Alpaca, in the runner's private cache.
"""
from datetime import datetime, timezone

import pandas as pd

from skud.alpaca import keys, sign_in

from . import hub, insiders as L

BEAT, JUMP, HOLD = 2.0, 0.03, 40
LEVELS = ("Good numbers", "Price jumped", "Both")


def releases(d):
    d = d[(d.form == "8-K") & (d.quarters == 1) & (d.eps_quality == "ok") & d.sue.notna()].sort_values("announced_at")
    d = d.drop_duplicates(["cik", "period_end"])
    return pd.DataFrame({"symbol": d.symbol.to_numpy(), "filed": pd.to_datetime(d.first_tradeable_session).to_numpy(), "beat": d.sue.to_numpy(float)})


def signals(e, close, spy):
    """Splits one year's releases by how good the numbers were and how the stock took them."""
    move = close.ffill(limit=1).pct_change(fill_method=None).sub(spy.reindex(close.index), axis=0)
    row, col = move.index.get_indexer(e.filed), move.columns.get_indexer(e.symbol)
    m = move.to_numpy()[row, col]
    m[(row < 0) | (col < 0)] = float("nan")
    good, up = (e.beat >= BEAT).to_numpy(), m >= JUMP
    return {"Good numbers": e[good], "Price jumped": e[up], "Both": e[good & up]}


def main():
    last = pd.Timestamp(datetime.now(timezone.utc).date())
    e = releases(hub.calendar("earnings"))
    print(len(e), "results with a surprise score,", e.filed.min().date(), "to", e.filed.max().date())
    host, headers = sign_in(*keys())
    spy, years = L.spy_returns(host, headers, last), {}
    for y in range(2016, last.year + 1):
        mine = e[e.filed.dt.year == y]
        close, dollars = L.prices(y, sorted(set(mine.symbol)), host, headers, last)
        years[y] = (signals(mine, close, spy), close, dollars)
        print(y, len(mine), "results,", close.shape[1], "stocks with prices,", {k: len(v) for k, v in years[y][0].items() if y < L.SEALED.year}, flush=True)
    L.publish("surprise", "Surprisingly good results", list(LEVELS), "Average gain over similar stocks in the two months after, before fees",
              lambda opened: L.experiment(years, spy, opened, levels=LEVELS, main="Both", hold=HOLD))


if __name__ == "__main__":
    main()
