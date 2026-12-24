"""Prediction markets: Texas's peak power demand.

Written down on 24 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Question            "Will the highest hourly load on the ERCOT grid today be above 61,000 megawatts?" Asked every day since the end of August 2026.
Research            The grid operator's own forecast for the day is good, and its errors have a habit: forecasters of power demand run high or low for weeks (Hong and Fan, 2016, on combining and
                    correcting load forecasts). Correcting a forecast by its recent errors is one of the oldest tricks there is.
Why it might be missed   The forecast is on the operator's page. How wrong it has lately been, and by how much it scatters, is not. That takes two columns of a 46 megabyte government file. Few people
                    bet here.
Why it might not    The same page shows the load so far and a forecast that is brought up to date every hour. Gas (pump.py) lost to exactly that kind of page.
Data                The Energy Information Administration's hourly grid file: demand, and the demand forecast each operator hands in the day before.
Chances             Today's highest forecast hour x (highest hour that came / highest hour forecast) on each of the last 45 known days, up to two days before, at least 30. A little smoothing.
Bet                 At 13:00 UTC on the day itself, 7 or 8 in the morning in Texas. One a day, 8 cents too cheap after fees, limit leaving 5, filled within six hours.
Months              All of them are used, since there are too few to hide any. Passing would only earn it a place among the live paper bets.
Everything else     Fees and checks as in bets.py. Private as in later.py.
"""
import urllib.request

import numpy as np
import pandas as pd

from . import bets as B, heat, later

FILE = "https://www.eia.gov/electricity/gridmonitor/sixMonthFiles/EIA930_BALANCE_{}.csv"
DAY = pd.Timedelta(days=1)


def grid(names=("2026_Jan_Jun", "2026_Jul_Dec")):
    out = []
    for n in names:
        with urllib.request.urlopen(urllib.request.Request(FILE.format(n), headers=heat.WHO), timeout=600) as r:
            d = pd.read_csv(r, usecols=["Balancing Authority", "Data Date", "Demand Forecast (MW)", "Demand (MW)"], thousands=",", low_memory=False)
        out.append(d[d["Balancing Authority"] == "ERCO"])
    d = pd.concat(out)
    d["day"] = pd.to_datetime(d["Data Date"])
    for a, b in (("Demand Forecast (MW)", "guess"), ("Demand (MW)", "load")):
        d[b] = pd.to_numeric(d[a], errors="coerce")
    g = d.groupby("day")
    top = g[["guess", "load"]].max()
    return top[(g.guess.count() >= 23) & (g.load.count() >= 23) | (top.index >= top.index.max() - DAY) & (g.guess.count() >= 23)]


def peaks(top, day):
    """The peaks that are possible on `day`, from its own forecast and days up to two before."""
    past = top[(top.index <= day - 2 * DAY) & (top.index > day - 47 * DAY)]
    share = (past.load / past.guess).replace([np.inf], np.nan).dropna()
    if day not in top.index or len(share) < 30 or not np.isfinite(top.guess[day]):
        return None
    return top.guess[day] * share.to_numpy()


def main():
    top = grid()
    e = (top.load / top.guess - 1).dropna()
    print("CHECK days", len(top), "forecast off by", round(float(e.abs().mean()), 4), "error follows the day before's:", round(float(e.corr(e.shift(1))), 3))

    def table(ms):
        rows, agree = [], []
        for m in ms:
            day, line = heat.when(m["ticker"]) - DAY, m.get("floor_strike")                       # named after the morning it is settled
            if pd.isna(day) or not line or f"{day:%B} {day.day}, {day.year}" not in m["rules_primary"]:
                continue
            if day in top.index and np.isfinite(top.load[day]):
                agree.append((top.load[day] > float(line)) == (m["result"] == "yes"))
            x = peaks(top, day)
            if x is not None:
                rows.append({"ticker": m["ticker"], "event": m["event_ticker"], "at": (day + pd.Timedelta(hours=13)).tz_localize("UTC"), "chance": float(B.bell((x - float(line)) / (.3 * x.std())).mean())})
        print("CHECK the file agrees with how questions were settled:", round(float(np.mean(agree)), 4), len(agree), "answers,", len({r["event"] for r in rows}), "days")
        return pd.DataFrame(rows)
    later.young("peak", "Texas’s peak power demand", ["KXTXERCOTPEAKD"], table, {"Bet on more": lambda x: x.side == "yes", "Bet on less": lambda x: x.side == "no"})


if __name__ == "__main__":
    main()
