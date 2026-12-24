"""Prediction markets: airport passengers, day by day.

Written down on 24 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Question            "Will the TSA screen at least 2.7 million people today?" Asked every day since October 2026.
Research            The method of airports.py: the same weekday a year earlier, times how much busier the last 14 days were than theirs. On weekly questions it came out ahead in the old and the new
                    months. A single day is harder: nothing of it is known yet.
Why it might not    Weather, strikes and holidays that move. People at airports see them, a table of last year doesn't.
Forecast            For day D: count of D - 364 days x (sum of the last 14 known days / the same days a year earlier).
Chances             How far off this method was, as a share, on the same weekday in the last 26 weeks, with some smoothing. At least 20 are needed.
Bet                 At 17:00 UTC on the day itself, when the day before is known. 8 cents too cheap after fees, limit leaving 5, filled within six hours.
Months              All of them are used, since there are too few to hide any. Passing would only earn it a place among the live paper bets.
Everything else     Fees and checks as in bets.py. Private as in later.py.
"""
import re

import numpy as np
import pandas as pd

from . import airports, bets as B, heat, later

YEAR, DAY = pd.Timedelta(days=364), pd.Timedelta(days=1)


def counts():
    page = "https://www.tsa.gov/travel/passenger-volumes"
    s = pd.concat([airports.read(heat.get(f"{page}/{y}")) for y in range(2023, 2026)] + [airports.read(heat.get(page))])
    return s[~s.index.duplicated()].sort_index()


def guesses(s):
    """For each day, from days before it only."""
    s = s.asfreq("D")
    last, before = s.shift(1).rolling(14).sum(), s.shift(365).rolling(14).sum()
    return (s.shift(364) * last / before).dropna()


def main():
    s = counts()
    g = guesses(pd.concat([s, pd.Series(np.nan, [s.index[-1] + DAY])]))
    miss = (s / g - 1).dropna()

    def table(ms):
        rows, agree = [], []
        for m in ms:
            day, line = heat.when(m["ticker"]), re.search(r"at least ([\d,]+) passengers", m.get("rules_primary", ""))
            if pd.isna(day) or not line:
                continue
            line = float(line[1].replace(",", ""))
            if day in s.index:
                agree.append((s[day] >= line) == (m["result"] == "yes"))
            e = miss[(miss.index < day) & (miss.index >= day - 26 * 7 * DAY) & (miss.index.dayofweek == day.dayofweek)].to_numpy()
            if day in g.index and len(e) >= 20:
                x = g[day] * (1 + e)
                rows.append({"ticker": m["ticker"], "event": m["event_ticker"], "at": (day + pd.Timedelta(hours=17)).tz_localize("UTC"), "chance": float(B.bell((x - line) / (.3 * x.std())).mean())})
        print("CHECK our counts agree with how questions were settled:", round(float(np.mean(agree)), 4), len(agree), "answers,", len({r["event"] for r in rows}), "days; typical miss", round(float(miss.tail(180).abs().mean()), 4))
        return pd.DataFrame(rows)
    later.young("screened", "Airport passengers, day by day", ["KXTSAD"], table, {"Bet on more": lambda x: x.side == "yes", "Bet on fewer": lambda x: x.side == "no"})


if __name__ == "__main__":
    main()
