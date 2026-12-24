"""Prediction markets: counting airport passengers.

Written down on 24 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Question            "Will more than 2.6 million people a day be screened by the TSA on average this week?" Weeks run Monday to Sunday.
Data                The TSA's own daily counts.
Why it might work   By Thursday nearly half the week is known, and the rest follows last year's pattern closely. It takes a spreadsheet, not genius.
Why it might not    So little money is bet that somebody with a spreadsheet may be all there is.
Forecast            On Thursday at 17:00 UTC, with counts up to Wednesday. Each missing day is the same weekday a year (364 days) earlier, times how much busier
                    the last 14 known days were than theirs. Holidays move, and nothing is done about that.
Chances             How far off this same method was in each of the last 52 weeks, applied to this week's number, with some smoothing. From June 2022, because the
                    years before were bent by the pandemic.
Bet                 8 cents too cheap after fees, limit leaving 5, as in heat.py.
Everything else     Prices, fees, checks and hidden months as in bets.py.
"""
import re

import numpy as np
import pandas as pd

from . import bets as B
from .heat import get, when

START = pd.Timestamp("2022-06-01")


def read(html):
    rows = re.findall(r">\s*(\d{1,2}/\d{1,2}/\d{4})\s*</td>\s*<td[^>]*>\s*([\d,]+)", html)
    return pd.Series({pd.to_datetime(d, format="%m/%d/%Y"): float(n.replace(",", "")) for d, n in rows}, dtype=float)


def counts():
    page = "https://www.tsa.gov/travel/passenger-volumes"
    s = pd.concat([read(get(f"{page}/{y}")) for y in range(2019, 2026)] + [read(get(page))])
    return s[~s.index.duplicated()].sort_index()


def guess(s, sunday):
    """The week's average as it looked on Thursday, or NaN."""
    week = pd.date_range(sunday - pd.Timedelta(days=6), sunday)
    known, year = s[s.index <= week[2]], pd.Timedelta(days=364)
    recent = known[known.index > week[2] - pd.Timedelta(days=14)]
    before = s.reindex(recent.index - year)
    rest = s.reindex(week[3:] - year)
    if len(recent) < 14 or before.isna().any() or rest.isna().any():
        return np.nan
    return float((known.reindex(week[:3]).sum() + rest.sum() * recent.sum() / before.sum()) / 7)


def main():
    c, s = B.prepare(), counts()
    print("TSA", len(s), "days,", s.index[0].date(), "to", s.index[-1].date())
    weeks = pd.date_range("2021-06-06", s.index[-1], freq="W-SUN")
    g = pd.Series({w: guess(s, w) for w in weeks})
    true = pd.Series({w: s.reindex(pd.date_range(w - pd.Timedelta(days=6), w)).mean(skipna=False) for w in weeks})
    miss = ((true - g) / g).dropna()
    miss.index = (miss.index + pd.Timedelta(days=2)).tz_localize("UTC")
    m = c.execute(f"SELECT ticker, event_ticker AS event, yes_sub_title, result FROM '{B.MARKETS}' WHERE series IN ('TSAW', 'KXTSAW')").df()
    m["day"] = m.ticker.map(when)
    n = m.yes_sub_title.str.replace(",", "").str.extract(r"([\d.]+)")[0].astype(float)
    m["line"] = np.where(n < 1000, n * 1e6, n)
    m = m[m.yes_sub_title.str.contains("bove") & (m.day >= START)]
    old = m[(m.day < "2025-07-01") & m.day.isin(true.dropna().index)]
    print("CHECK our counts agree with how questions were settled:", round(float(((old.day.map(true) > old.line) == (old.result == "yes")).mean()), 4), len(old))
    rows = []
    for day, q in m.groupby("day"):
        at = (day - pd.Timedelta(days=3) + pd.Timedelta(hours=17)).tz_localize("UTC")
        e = B.past_errors(miss, at, 364, 40)
        if e is None or np.isnan(g.get(day, np.nan)):
            continue
        x = g[day] * (1 + e)
        rows += [{"ticker": t, "event": ev, "at": at, "chance": float(B.bell((x - line) / (.3 * x.std())).mean())} for t, ev, line in zip(q.ticker, q.event, q.line)]
    B.run("airports", "Counting airport passengers", B.fill(c, B.choose(c, pd.DataFrame(rows)), 24), {"Looked 8 to 14 cents too cheap": lambda x: x.edge < .15, "15 or more": lambda x: x.edge >= .15})


if __name__ == "__main__":
    main()
