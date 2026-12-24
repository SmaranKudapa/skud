"""Prediction markets: mortgage rates follow Treasury yields.

Written down on 24 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Question            "Will the 30-year mortgage rate be above 6.4% this week?" Freddie Mac announces it on Thursday.
Research            Freddie Mac's own note on its survey (2019) says the 10-year Treasury yield accounts for nearly all of the weekly movement. The rate is an average over
                    the days up to Wednesday, so most of the answer already exists when people are still betting.
Data                The government's daily 10-year yield and the mortgage rate, both from the St. Louis Fed.
Why it might work   It takes a small calculation, and the lag is easy to miss.
Why it might not    Mortgage News Daily publishes rates every day, and anybody serious looks there.
Forecast            On Wednesday at 21:00 UTC with yields up to Tuesday. This week's change in the rate = a + b x (average yield since last Thursday, less the average of the seven
                    days before that) + c x (the same, a week earlier). Fitted again every week on the 104 weeks before.
Chances             How far off this method was in each of the last 52 weeks (at least 40), with some smoothing.
Bet                 One a week, 8 cents too cheap after fees, limit leaving 5. Filled within 16 hours, which is before the announcement.
Everything else     Prices, fees, checks and hidden months as in bets.py.
"""
import io

import numpy as np
import pandas as pd

from . import bets as B
from .heat import get, when

FRED = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={}&cosd=2017-01-01"


def series(name):
    d = pd.read_csv(io.StringIO(get(FRED.format(name))), na_values=["."])
    return pd.Series(d[name].to_numpy(float), pd.to_datetime(d.observation_date)).dropna()


def moves(rate, yields):
    """Per announcement: the change, and the two yield changes known on the Tuesday before. Announcements moved by a holiday keep their own date."""
    out = {}
    for t, prev in zip(rate.index[1:], rate.index[:-1]):
        thu = t - pd.Timedelta(days=(t.dayofweek - 3) % 7) if t.dayofweek != 2 else t + pd.Timedelta(days=1)
        a = lambda first, last: yields[(yields.index >= thu - pd.Timedelta(days=first)) & (yields.index <= thu - pd.Timedelta(days=last))].mean()
        out[t] = (rate[t] - rate[prev], a(7, 2) - a(14, 8), a(14, 8) - a(21, 15), rate[prev])
    return pd.DataFrame(out, index=["change", "now", "before", "last"]).T.dropna()


def guesses(m, weeks=104):
    x = np.column_stack([np.ones(len(m)), m.now, m.before])
    out = np.full(len(m), np.nan)
    for i in range(weeks, len(m)):
        out[i] = m["last"].iloc[i] + x[i] @ np.linalg.lstsq(x[i - weeks:i], m.change.to_numpy()[i - weeks:i], rcond=None)[0]
    return pd.Series(out, m.index)


def main():
    c = B.prepare()
    rate = series("MORTGAGE30US")
    g = guesses(moves(rate, series("DGS10")))
    miss = (rate - g).dropna()
    old = miss[(miss.index >= "2021-06-01") & (miss.index < "2025-07-01")]
    print("CHECK typical miss", round(float(old.abs().mean()), 3), "points; assuming no change misses by", round(float(rate.diff()[old.index].abs().mean()), 3))
    miss.index = (miss.index + pd.Timedelta(hours=20)).tz_localize("UTC")
    m = c.execute(f"SELECT ticker, event_ticker AS event, title, yes_sub_title, result FROM '{B.MARKETS}' WHERE series IN ('FRM', 'KXFRM', 'KX30YMORTW')").df()
    m["day"], m["line"] = m.ticker.map(when), m.yes_sub_title.str.extract(r"bove\s*([\d.]+)")[0].astype(float)
    m = m.dropna(subset=["day", "line"])
    m["day"] = m.day.map(lambda t: next((t - pd.Timedelta(days=k) for k in (0, 1, -1) if t - pd.Timedelta(days=k) in rate.index), pd.NaT))
    m = m.dropna(subset=["day"])
    e = m[m.day < "2025-07-01"]
    print("CHECK our rates agree with how questions were settled:", round(float(((e.day.map(rate) > e.line + 1e-9) == (e.result == "yes")).mean()), 4), len(e), "answers,", e.event.nunique(), "weeks")
    rows = []
    for day, q in m.groupby("day"):
        at = (day - pd.Timedelta(hours=3)).tz_localize("UTC")
        err = B.past_errors(miss, at, 364, 40)
        if err is not None and day in g.index and not np.isnan(g[day]):
            x = g[day] + err
            rows += [{"ticker": t, "event": ev, "at": at, "chance": float(B.bell((x - line - .005) / (.3 * x.std())).mean())} for t, ev, line in zip(q.ticker, q.event, q.line)]
    B.run("mortgages", "Mortgage rates follow yields", B.fill(c, B.choose(c, pd.DataFrame(rows)), 16), {"Bet on higher": lambda x: x.side == "yes", "Bet on lower": lambda x: x.side == "no"})


if __name__ == "__main__":
    main()
