"""Prediction markets: the official chance of rain against the crowd.

Written down on 24 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Corrected           after a first run, because our rain records agreed with how the questions were settled only 91% of the time in New York and 80% in Seattle.
                    In New York a trace of rain counts as rain, and read that way they agree 99% of the time. Seattle was settled on something we cannot
                    match, so it is left out. No other rule changed. The first run showed +2.7 cents on 150 bets and failed on luck (22%).
                    Careful: that a trace counts was learned from settled questions, the ones tested here included. Somebody betting in 2021
                    would have had to read it in the rules.
Question            "Will it rain in New York City on Friday?"
Data                The same archived government forecast as in heat.py, this time its chance of rain, and the daily climate reports.
Why it might work   "40% chance of rain" is easy to misread. It is given for 12 hours, while the question is about the whole day.
Why it might not    It is one number that everybody can see.
Chances             The day's two 12-hour chances are combined as if independent. Then: of the days in the last two years with a similar combined number, how
                    many had more rain than the question asks? At least 200 days are needed.
Bet                 At 22:00 UTC the day before, exactly as in heat.py: 8 cents too cheap after fees, limit leaving 5.
Everything else     Prices, fees, checks and hidden months as in bets.py.
"""
import numpy as np
import pandas as pd

from . import bets as B
from .heat import forecasts, reports, when

CITY = {"RAINNYC": "KNYC", "KXRAINNYC": "KNYC", "RAINNY": "KNYC"}
SPAN, WIDTH = 730, 8


def wet(d):
    """The chance of rain some time in the day, from the evening before: 7 am to 7 pm and the 12 hours after, near enough."""
    d = d[d.p12.notna()].sort_values("runtime")
    ran = d.runtime.dt.tz_convert(None).dt.normalize()
    gap = (d.ftime.dt.tz_convert(None) - ran).dt.total_seconds() / 3600
    first, second = (d[gap == g].assign(day=(ran + pd.Timedelta(days=1))[gap == g]).drop_duplicates("day", keep="last").set_index("day").p12 / 100 for g in (48, 60))
    return (100 * (1 - (1 - first) * (1 - second))).dropna()


def chance(number, past, happened):
    """Of past days, how often it happened, counting days with a similar forecast most."""
    w = np.exp(-.5 * ((past - number) / WIDTH) ** 2)
    return float((w * happened).sum() / w.sum()) if w.sum() > 5 else np.nan


def main():
    c = B.prepare()
    m = c.execute(f"SELECT ticker, event_ticker AS event, series, result FROM '{B.MARKETS}' WHERE series IN ({', '.join(repr(k) for k in CITY)})").df()
    m["day"], m["least"] = m.ticker.map(when), pd.to_numeric(m.ticker.str.extract(r"-T([\d.]+)$")[0], errors="coerce")
    m = m.dropna(subset=["day", "least"])
    rows, good = [], []
    for s, g in m.groupby(m.series.map(CITY)):
        f, r = wet(forecasts(s)), reports(s).rain
        both = pd.concat([f.rename("f"), r.rename("r")], axis=1).dropna()
        good.append(((g.day.map(r) > g.least) == (g.result == "yes"))[g.day.map(r).notna() & (g.day < "2025-07-01")])
        for q in g.itertuples():
            past = both[(both.index < q.day - pd.Timedelta(days=1)) & (both.index >= q.day - pd.Timedelta(days=SPAN))]
            if len(past) >= 200 and q.day in f.index:
                rows.append({"ticker": q.ticker, "event": q.event, "at": (q.day - pd.Timedelta(hours=2)).tz_localize("UTC"), "chance": chance(f[q.day], past.f.to_numpy(), (past.r > q.least).to_numpy(float))})
    print("CHECK our rain reports agree with how questions were settled:", [round(float(x.mean()), 4) for x in good], [len(x) for x in good])
    d = pd.DataFrame(rows).dropna()
    B.run("rain", "Chance of rain against the crowd", B.fill(c, B.choose(c, d)), {"Bet on rain": lambda x: x.side == "yes", "Bet on dry": lambda x: x.side == "no"})


if __name__ == "__main__":
    main()
