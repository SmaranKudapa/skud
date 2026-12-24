"""Do stocks get bid up in the two weeks before they pay a dividend?

Written down on 23 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Why it might work   To get the payment you must own the stock the day before it "goes ex-dividend", so people who want the cash buy just before. Hartzmark
                    and Solomon (2013) found stocks do better in months when a dividend is due, and give some back after.
Why it might not    The date is public, so others can buy even earlier.
Signal              The company went ex-dividend 364 days ago (the same weekday a year earlier) with a payment of at least 0.5% of its price. That guess
                    needs nothing that wasn't known. Whether it really pays this time is not looked at.
Trade               Buy 11 trading days before the guessed date and hold 10, so it is sold at the close before it. The stock must trade $10 million a
                    day. Costs 0.1% each way.
Compared with       The 50 stocks most like it that day in trading volume, recent return and jumpiness.
Checks              costs, luck (p <= 1%), SPY, eras. 2017 to 2022, as a year of dividends is needed first.
Hidden years        2023 on, opened once and only on a pass: p <= 1% and the SPY rule again.
Also shown          The 10 trading days from the guessed date on, when it should give some back.

Dividends: worked out from Alpaca's prices with and without them. Which companies: a random 1,500 a year of those that reported results (ZipLime's
calendar, Apache 2.0). Bill rates: US Treasury.
"""
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from skud import bills
from skud.alpaca import bars, fetch, keys, sign_in

from . import hub, insiders as L

LEVELS, LEAST, HOLD, LIQUID, COST, LATE = ("After the date", "Before the date"), 0.005, 10, 1e7, 0.001, .01


def paid(full, plain):
    """Ex-dividend days: (symbol, day) where the price without dividends lost at least 0.5% more than the one with them."""
    gap = (1 + full.pct_change(fill_method=None)) / (1 + plain.pct_change(fill_method=None)) - 1
    gap = gap.where(gap < .2)
    r, c = np.nonzero((gap >= LEAST).to_numpy())
    return pd.DataFrame({"symbol": full.columns[c], "ex": full.index[r]})


def signals(ex, days):
    """The day of decision for each guess, given every trading day."""
    guess = ex.ex + pd.Timedelta(days=364)
    at = days.searchsorted(guess)                                                              # the guessed day, or the first trading day after it
    ok = (at >= 12) & (at < len(days))
    sym, at = ex.symbol.to_numpy()[ok], at[ok]
    # Decided at t, bought at the close of t + 1, earns from t + 2 to t + 11, which is the day before the guess.
    return {"Before the date": pd.DataFrame({"symbol": sym, "filed": days[at - 12]}), "After the date": pd.DataFrame({"symbol": sym, "filed": days[at - 2]})}


def without(year, close, host, headers):
    """The same closes, adjusted for splits only."""
    f = L.CACHE / f"plain-{year}.pkl"
    if f.exists():
        return pd.read_pickle(f)
    out, names, end = {}, list(close.columns), close.index[-1]
    for i in range(0, len(names), 100):
        got, _ = bars(fetch, host, headers, symbols=",".join(names[i:i + 100]), timeframe="1Day", start=str(close.index[0].date()), end=str(end.date()), asof=str(min(pd.Timestamp(year, 12, 31), end).date()), adjustment="split")
        out |= {s: {pd.Timestamp(b["t"][:10]): b["c"] for b in v} for s, v in got.items()}
    d = pd.DataFrame(out).reindex(index=close.index, columns=close.columns)
    d.to_pickle(f)
    return d


def main():
    last = pd.Timestamp(datetime.now(timezone.utc).date())
    names, rates, g = hub.calendar("announcements"), bills.rates(), np.random.default_rng(0)
    when = pd.to_datetime(names.announced_date_et).dt.year
    host, headers = sign_in(*keys())
    spy, years, ex = L.spy_returns(host, headers, last), {}, []
    for y in range(2016, last.year + 1):
        close, dollars = L.prices(y, sorted(g.permutation(sorted(set(names.symbol[when == y])))[:1500]), host, headers, last)
        e = paid(close.astype(float), without(y, close, host, headers))
        ex.append(e[e.ex.dt.year == y])
        if y > 2016:
            s = signals(ex[-2], spy.index)
            years[y] = ({k: v[(v.filed.dt.year == y) & v.symbol.isin(close.columns)] for k, v in s.items()}, close, dollars)
        print(y, len(ex[-1]), "dividends,", {k: len(v) for k, v in years[y][0].items()} if y in years else "", flush=True)
    L.publish("dividends", "Just before the dividend", list(LEVELS), "Average gain over similar stocks in ten trading days, before fees",
              lambda o: L.experiment(years, spy, o, levels=LEVELS, main="Before the date", hold=HOLD, liquid=LIQUID, cost=COST, cash=rates, late=LATE))


if __name__ == "__main__":
    main()
