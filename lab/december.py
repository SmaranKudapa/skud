"""Do stocks that people dump in December for tax reasons bounce in January?

Written down on 23 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Why it might work   Selling a losing stock before New Year cuts that year's taxes, so losers are sold in late December whatever they are worth.
                    In January the selling stops.
Why it might not    It has been known since the 1970s, and buyers may now step in early.
Signal              On the fifth-last trading day of the year, the stock is down 30% or more since New Year.
Trade               Buy at the next close, the fourth-last of the year. Hold 20 trading days, to about the end of January. The stock must trade
                    $2 million a day. Costs 0.25% each way.
Compared with       The 50 stocks most like it in trading volume, last 60 days' return and jumpiness, that are NOT down 10% or more for the year.
                    Those fell just as hard lately, but nobody has a tax reason to sell them.
Checks              costs, luck (daily gain over lookalikes, p <= 1%), SPY (at most 1/20 of the money per trade), eras. December 2016 to the last
                    day of 2022. That is only six whole Januaries, so even a real effect could miss the mark.
Hidden years        December 2023 on, opened once and only on a pass: p <= 5% and the SPY rule again.
Also shown          Stocks down 10 to 30%, and stocks that are up. For understanding only.

Which stocks: every company that reported results that year (ZipLime's calendar, Apache 2.0), including ones that no longer exist. Prices: Alpaca.
"""
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from skud.alpaca import keys, sign_in

from . import hub, insiders as L

DOWN, SOME, HOLD, DAY = -0.30, -0.10, 20, 5
LEVELS = ("Up for the year", "Down 10 to 30%", "Down 30% or more")


def signals(close, year, day=None):
    """({level: events}, names down 10% or more), decided on the fifth-last trading day of the year, or on `day` if the year isn't over."""
    days = close.index[close.index.year == year]
    day, past = day or days[-DAY], close.index[close.index.year < year]
    before = past[-1] if len(past) else days[0]                                                # Alpaca's prices begin on the first day of 2016
    c = close.ffill(limit=3)
    gain = (c.loc[day] / c.loc[before] - 1).dropna()
    pick = lambda q: pd.DataFrame({"symbol": gain.index[q], "filed": day})
    return dict(zip(LEVELS, (pick(gain > 0), pick((gain <= SOME) & (gain > DOWN)), pick(gain <= DOWN)))), list(gain.index[gain <= SOME])


def main():
    last = pd.Timestamp(datetime.now(timezone.utc).date())
    names = hub.calendar("announcements")
    when = pd.to_datetime(names.announced_date_et).dt.year
    host, headers = sign_in(*keys())
    spy, years = L.spy_returns(host, headers, last), {}
    for y in range(2016, last.year):                                                            # this year's day hasn't come yet
        close, dollars = L.prices(y, sorted(set(names.symbol[when == y])), host, headers, last)
        ev, losers = signals(close, y)
        years[y] = (ev, close, dollars, losers)
        print(y, ev[LEVELS[0]].filed.iloc[0].date(), {k: len(v) for k, v in ev.items()}, close.shape[1], "stocks with prices", flush=True)
    L.publish("december", "Buying what others sell for tax reasons", list(LEVELS), "Average gain over similar stocks from late December to late January, before fees",
              lambda opened: L.experiment(years, spy, opened, levels=LEVELS, main=LEVELS[2], hold=HOLD))


if __name__ == "__main__":
    main()
