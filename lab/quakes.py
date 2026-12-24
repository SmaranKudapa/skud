"""Prediction markets: the biggest earthquake of the day.

Written down on 24 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Question            "Will the strongest earthquake in the world tomorrow be 5.8 or more?" Asked every day since the end of August 2026.
Research            How often each strength happens hardly changes from decade to decade (Gutenberg and Richter, 1944), and big quakes are followed by more quakes (Omori, 1894). People judge
                    such chances by what comes to mind, and overrate rare, dramatic things (Lichtenstein and others, 1978).
Why it might not    The table of how often is on the US Geological Survey's website.
Data                The Survey's catalogue of all quakes of 5 and up since 2015. Strengths are sometimes corrected later, and only the corrected ones are kept. The check against past
                    answers shows how much that matters.
Chances             Of all earlier days since 2015 in the same state, how many had a quake that strong. Two states: a quake of 6.5 or more in the 72 hours before the decision, or not.
                    At least 100 such days are needed.
Bet                 At 22:00 UTC the evening before the day in question, one a day, 8 cents too cheap after fees, limit leaving 5, filled within six hours.
Months              All of them are used, since there are too few to hide any. Passing would only earn it a place among the live paper bets.
Everything else     Fees and checks as in bets.py. Private as in later.py.
"""
import io

import numpy as np
import pandas as pd

from . import heat, later

USGS = "https://earthquake.usgs.gov/fdsnws/event/1/query?format=csv&minmagnitude=5&eventtype=earthquake&orderby=time-asc&starttime={}&endtime={}"


def catalogue(first=2015, last=2026):
    d = pd.concat([pd.read_csv(io.StringIO(heat.get(USGS.format(f"{y}-01-01", f"{y + 1}-01-01"))), usecols=["time", "mag"]) for y in range(first, last + 1)])
    return pd.Series(d.mag.to_numpy(float), pd.to_datetime(d.time, utc=True)).sort_index()


def days(q):
    """Per day: the strongest quake, and whether there had been one of 6.5 or more in the 72 hours before 22:00 the evening before."""
    top = q.groupby(q.index.normalize()).max()
    every = pd.date_range(q.index[0].normalize() + pd.Timedelta(days=4), q.index[-1].normalize() + pd.Timedelta(days=1), freq="D")
    big = q.index[q >= 6.5]
    at = every - pd.Timedelta(hours=2)
    k = np.searchsorted(big, at) - 1
    after = np.array([i >= 0 and t - big[i] <= pd.Timedelta(hours=72) for i, t in zip(k, at)])
    return pd.DataFrame({"top": top.reindex(every).fillna(4.9).to_numpy(), "after": after}, every.tz_localize(None))


def main():
    d = days(catalogue())

    def table(ms):
        rows, agree = [], []
        for m in ms:
            day = pd.to_datetime(m["ticker"].split("-")[1], format="%d%b%y", errors="coerce")
            line = pd.to_numeric(m["ticker"].split("-")[-1], errors="coerce")
            if pd.isna(day) or pd.isna(line) or "or higher" not in m.get("rules_primary", "") or day not in d.index or " through 11:59:59 PM UTC" not in m["rules_primary"]:
                continue
            agree.append((d.top[day] >= line - 1e-9) == (m["result"] == "yes"))
            past = d[(d.index < day - pd.Timedelta(days=1)) & (d.after == d.after[day])]
            if len(past) >= 100 and line >= 5:
                rows.append({"ticker": m["ticker"], "event": m["event_ticker"], "at": (day - pd.Timedelta(hours=2)).tz_localize("UTC"), "chance": float((past.top >= line - 1e-9).mean())})
        print("CHECK the catalogue agrees with how questions were settled:", round(float(np.mean(agree)), 4), len(agree), "answers,", len({r["event"] for r in rows}), "days")
        return pd.DataFrame(rows)
    later.young("quakes", "The biggest earthquake of the day", ["KXBIGGESTQUAKE"], table, {"Bet on a stronger one": lambda x: x.side == "yes", "Bet against it": lambda x: x.side == "no"})


if __name__ == "__main__":
    main()
