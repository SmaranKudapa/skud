"""Prediction markets: the Cleveland Fed's inflation tracker against the crowd.

Written down on 24 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Question            "Will prices rise more than 0.3% in March?" Monthly and yearly, with and without food and energy.
Data                The Cleveland Fed's nowcast: its running estimate of inflation, updated every day from oil and petrol prices. The version shown is the one
                    that stood two days before the official number.
Why it might work   It has beaten many professional forecasts and few bettors have heard of it.
Why it might not    There are only about a dozen releases a year, and a Federal Reserve study found the crowd very good at exactly this.
Chances             How far off the tracker was for each earlier month since 2013, at least 24 of them, applied to its latest number. Official figures are rounded to
                    0.1, so the chance is that of the rounded number being above the line.
Bet                 At 17:00 UTC the day before the release: 8 cents too cheap after fees, limit leaving 5, as in heat.py. Up to four questions a month, one bet each.
Everything else     Prices, fees, checks and hidden months as in bets.py. With so few questions a pass is unlikely even if it works.
"""
import json
import re

import numpy as np
import pandas as pd

from . import bets as B
from .heat import get

PAGE = "https://www.clevelandfed.org/-/media/files/webcharts/inflationnowcasting/nowcast_{}.json"
KINDS = {"CPI": ("month", "CPI Inflation"), "CPICORE": ("month", "Core CPI Inflation"), "CPIYOY": ("year", "CPI Inflation"), "CPICOREYOY": ("year", "Core CPI Inflation")}


def nowcasts(text):
    """{(series, first of month): (daily estimates by date, official number)}."""
    out = {}
    for ch in json.loads(text):
        month = pd.Timestamp(*map(int, ch["chart"]["subcaption"].split("-")), 1)
        got = {}
        for d in ch["dataset"]:
            v = {}
            for x in d["data"]:
                m = re.search(r"\{br\}(\d\d)/(\d\d)", x.get("tooltext", ""))
                if m and str(x.get("value", "")).strip():
                    a = int(m[1])
                    v[pd.Timestamp(month.year + (a < month.month), a, int(m[2]))] = float(x["value"])
            got[d["seriesname"]] = pd.Series(v, dtype=float).sort_index()
        for name in ("CPI Inflation", "Core CPI Inflation"):
            real = got.get(f"Actual {name}", pd.Series(dtype=float)).dropna()
            out[name, month] = (got.get(name, pd.Series(dtype=float)), float(real.iloc[-1]) if len(real) else np.nan)
    return out


def month_of(ticker):
    m = re.match(r"^[A-Z]+-(\d{2}[A-Z]{3})", ticker)
    return pd.to_datetime(m[1], format="%y%b") if m else pd.NaT


def main():
    c = B.prepare()
    m = c.execute(f"SELECT ticker, event_ticker AS event, series, yes_sub_title, result, close_time FROM '{B.MARKETS}' WHERE regexp_matches(series, '^(KX)?({'|'.join(KINDS)})$')").df()
    m["what"], m["month"] = m.series.str.replace("KX", ""), m.ticker.map(month_of)
    m["line"] = pd.to_numeric(m.yes_sub_title.str.extract(r"bove (-?[\d.]+)%")[0], errors="coerce")
    m = m.dropna(subset=["month", "line"])
    rows, agree = [], []
    for kind, (page, name) in KINDS.items():
        n = nowcasts(get(PAGE.format(page)))
        last = {k[1]: (v[0].iloc[-1], v[1], v[0].index[-1]) for k, v in n.items() if k[0] == name and len(v[0])}
        for ev, q in m[m.what == kind].groupby("event"):
            month, at = q.month.iloc[0], (q.close_time.min().normalize() - pd.Timedelta(hours=7))
            daily = n.get((name, month), (pd.Series(dtype=float), np.nan))[0]
            daily = daily[daily.index < (at - pd.Timedelta(days=1)).tz_convert(None).normalize() + pd.Timedelta(days=1)]
            if at < pd.Timestamp("2025-07-01", tz="UTC") and month in last and np.isfinite(last[month][1]):
                agree += list((np.round(last[month][1], 1) > q.line + 1e-9) == (q.result == "yes"))
            e = np.array([real - est for mo, (est, real, _) in last.items() if mo < month and np.isfinite(real)])
            if len(daily) and len(e) >= 24:
                x = daily.iloc[-1] + e
                rows += [{"ticker": t, "event": ev, "at": at, "chance": float(B.bell((x - line - .05) / .02).mean())} for t, line in zip(q.ticker, q.line)]
    print("CHECK the official numbers agree with how questions were settled:", round(float(np.mean(agree)), 4), len(agree), "questions,", len(rows), "with a chance")
    B.run("inflation", "The Fed's inflation tracker against the crowd", B.fill(c, B.choose(c, pd.DataFrame(rows)), 18), {"Bet on more": lambda x: x.side == "yes", "Bet on less": lambda x: x.side == "no"})


if __name__ == "__main__":
    main()
