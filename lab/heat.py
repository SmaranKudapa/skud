"""Prediction markets: the government's weather forecast against the crowd.

Written down on 24 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Question            "Will the high in New York be 85 to 86 degrees tomorrow?" Eight cities, every day.
Data                The National Blend of Models, the US weather service's best automatic forecast, exactly as it stood the evening before. Archived by Iowa
                    State University. The answer is the weather service's own daily climate report, which is also what settles the question.
Why it might work   The forecast is free, but turning it into the chance of each range takes work, and many bettors just look at a weather app.
Why it might not    Others have tried. One study of 40,000 of these questions found the crowd about as good as the forecast.
Chances             How far off this forecast was in this city on each of the last 365 days, applied to tomorrow's number. At least 120 days are needed. Nothing
                    is fitted to prices.
Bet                 At 22:00 UTC the day before, with the newest forecast issued at least two hours earlier: buy the range that looks most too cheap, if by 8
                    cents or more after fees, paying at most what leaves 5.
Everything else     Prices, fees, checks and hidden months as in bets.py.
"""
import io
import re
import time
import urllib.error
import urllib.request

import numpy as np
import pandas as pd

from . import bets as B
from .hub import WHO
from .insiders import CACHE

CITY = {"NY": "KNYC", "CHI": "KMDW", "MIA": "KMIA", "AUS": "KAUS", "DEN": "KDEN", "PHIL": "KPHL", "LAX": "KLAX", "HOU": "KHOU"}
IEM = "https://mesonet.agron.iastate.edu"


def get(url):
    for k in range(6):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=WHO), timeout=180) as r:
                return r.read().decode()
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            if k == 5 or getattr(e, "code", None) == 404:                                       # what isn't there won't come back
                raise
            time.sleep(10 * (k + 1))


def forecasts(station, first=2020, last=2026):
    """Every evening forecast (issued 18 or 19 UTC): day issued, hour it is for, high or low, chance of rain in 12 hours."""
    f = CACHE / f"nbs-{station}.parquet"
    if f.exists():
        return pd.read_parquet(f)
    out = []
    for y in range(first, last + 1):
        for a, b in ((f"{y}-01-01", f"{y}-07-01"), (f"{y}-07-01", f"{y + 1}-01-01")):
            text = get(f"{IEM}/cgi-bin/request/mos.py?station={station}&model=NBS&sts={a}T00:00Z&ets={b}T00:00Z&format=csv")
            if "runtime" not in text[:200]:
                continue
            d = pd.read_csv(io.StringIO(text), low_memory=False)
            d = d[d.runtime.str[11:13].isin(["18", "19"])]
            out.append(d.reindex(columns=["runtime", "ftime", "txn", "p12"]))
            time.sleep(1)
    d = pd.concat(out)
    d["runtime"], d["ftime"] = pd.to_datetime(d.runtime, utc=True), pd.to_datetime(d.ftime, utc=True)
    for k in ("txn", "p12"):
        d[k] = pd.to_numeric(d[k], errors="coerce")
    d = d.dropna(subset=["txn", "p12"], how="all").reset_index(drop=True)
    d.to_parquet(f)
    return d


def reports(station, first=2020, last=2026):
    """The daily climate reports: high and rain by day. A trace of rain is kept as a thousandth of an inch."""
    import json
    f = CACHE / f"climate-{station}.parquet"
    if not f.exists():
        rows = [r for y in range(first, last + 1) for r in json.loads(get(f"{IEM}/json/cli.py?station={station}&year={y}"))["results"]]
        d = pd.DataFrame(rows).reindex(columns=["valid", "high", "precip"]).rename(columns={"precip": "rain"})
        d["rain"] = pd.to_numeric(d.rain.replace("T", .001), errors="coerce")
        d["high"] = pd.to_numeric(d.high, errors="coerce")
        d["valid"] = pd.to_datetime(d.valid)
        d.drop_duplicates("valid", keep="last").to_parquet(f)
    return pd.read_parquet(f).set_index("valid")


def highs(d):
    """Tomorrow's high from each evening forecast. The number for hour 00 UTC the day after is the daytime high."""
    d = d[d.txn.notna() & (d.ftime.dt.hour == 0)]
    day = (d.ftime - pd.Timedelta(days=1)).dt.tz_convert(None).dt.normalize()
    one = d.assign(day=day)[(day - d.runtime.dt.tz_convert(None).dt.normalize()).dt.days == 1]
    return one.sort_values("runtime").drop_duplicates("day", keep="last").set_index("day").txn


def when(ticker):
    m = re.match(r"^[A-Z0-9]+-(\d{2}[A-Z]{3}\d{2})", ticker)
    return pd.to_datetime(m[1], format="%y%b%d", errors="coerce") if m else pd.NaT      # some codes only look like a date


def span(text):
    """Lowest and highest whole degree of an answer such as '85 to 86', '84 or below', '67.0 or higher'."""
    n = [float(x) for x in re.findall(r"-?\d+(?:\.\d+)?", text)]
    if re.search("below|lower|less", text):
        return -np.inf, n[0]
    if re.search("above|higher|more|greater", text):
        return n[0], np.inf
    return (n[0], n[1]) if len(n) == 2 else (np.nan, np.nan)


def chance(number, errors, low, high, smooth=.7):
    """Share of past errors that would put the high inside the range. A little smoothing, since 365 days leave gaps. Highs are whole degrees."""
    x = number + errors
    return float(np.mean(B.bell((high + .5 - x) / smooth) - B.bell((low - .5 - x) / smooth)))


def table(markets):
    """markets: ticker, event, station, day, low, high. Adds the chance of yes and the moment of decision."""
    rows, right = [], []
    for st, g in markets.groupby("station"):
        f, r = highs(forecasts(st)), reports(st).high
        miss = (r - f).dropna()
        miss.index = (miss.index + pd.Timedelta(days=1, hours=14)).tz_localize("UTC")                 # a day's report is out the next morning
        right.append(g.assign(high_was=g.day.map(r)))
        for day, q in g.groupby("day"):
            at = (day - pd.Timedelta(hours=2)).tz_localize("UTC")
            e = B.past_errors(miss, at, 365, 120)
            if e is None or day not in f.index:
                continue
            rows += [{"ticker": t, "event": ev, "at": at, "chance": chance(f[day], e, lo, hi)} for t, ev, lo, hi in zip(q.ticker, q.event, q.low, q.high)]
    return pd.DataFrame(rows), pd.concat(right)


def main():
    c = B.prepare()
    m = c.execute(f"SELECT ticker, event_ticker AS event, series, yes_sub_title, result FROM '{B.MARKETS}' WHERE regexp_matches(series, '^(KX)?HIGH({'|'.join(CITY)})$')").df()
    m["station"], m["day"] = m.series.str.replace("KX", "").str[4:].map(CITY), m.ticker.map(when)
    m[["low", "high"]] = [span(x) for x in m.yes_sub_title]
    m = m.dropna(subset=["day", "low", "high"])
    chances, seen = table(m)
    ok = ((seen.high_was >= seen.low) & (seen.high_was <= seen.high)) == (seen.result == "yes")
    old = seen[seen.high_was.notna() & (seen.day < "2025-07-01")]
    print("CHECK our weather reports agree with how questions were settled:", {k: round(float(v), 4) for k, v in ok[old.index].groupby(old.station).mean().items()})
    B.run("heat", "Weather forecast against the crowd", B.fill(c, B.choose(c, chances)), {"Looked 8 to 11 cents too cheap": lambda x: x.edge < .12, "12 to 19 cents": lambda x: (x.edge >= .12) & (x.edge < .2), "20 or more": lambda x: x.edge >= .2})


if __name__ == "__main__":
    main()
