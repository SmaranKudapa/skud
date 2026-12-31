"""Prediction markets: the day's low isn't over at noon.

Written down on 31 December 2026, before any price was compared with any result. Nothing below may be changed after seeing one.

Question            "Will the lowest temperature in Chicago today be 28 to 29 degrees?", twenty cities, every day. The day runs from midnight to midnight in standard time, so a cold evening counts as much as the morning.
Research            Our own measurement, no price looked at: four cities (New York, Philadelphia, Miami, Chicago), October 2025 to March 2026, 723 days. On 26% of them the evening ended at least 2 degrees colder than the morning had been.
                    A public forecast from the morning mostly knew: where it said 6 or more degrees colder it came true 96 times in 100, at 3 to 6 degrees 87, at 1 to 3 degrees 42. On days when the evening could matter, morning and forecast
                    together missed the final low by 1.3 degrees, the morning alone by 3.5.
                    Qiu and Qiu (arXiv 2610.13593, 2026) find temperature favourites too dear in the last hours on Polymarket. That is about highs, but it is the same mistake: taking the day for finished.
Why it might work   "The low" sounds like last night. It takes two sources, what was measured so far and the forecast for tonight, and the lower of the two.
Why it might not    Four earlier tests of temperatures against public forecasts all lost to the price, here and elsewhere. Whoever bets on lows every day knows the rule about midnight. One search found nobody who has tested it, for or against.
What is new         heat.py and its like bet the day before, on the forecast alone. Here half of the answer is already measured, and only days on which the evening can still change it are bet on.
Data                Hourly reports of the settling stations, the six-hour lows in them, the official daily report and the National Blend's bulletins, all from Iowa State University, free. Checked on 31 December 2026: the daily report agrees with
                    3,994 of 3,994 past answers in four cities. If it falls under 97%, the test stops without a result.
Decision            19:00 UTC, which is 11 in the morning in Seattle and 2 in the afternoon in New York. Known then: reports up to 18:59, and the last bulletin made by 17:30.
Forecast            Morning = the lowest report since midnight, or a six-hour low if all of its six hours lie in the day and it is at most 6 degrees below the reports. Evening = the lowest temperature in the bulletin from then to an hour past midnight.
Chances             The final low is the lower of two things that may each be off. How far off comes from the last 180 days. Morning: the daily report against the morning at the same station, on days when the evening stayed 4 degrees or more above it,
                    at least 20 of those. Evening: the coldest evening report, or six-hour low, against the bulletin, in all cities together, on days like this one: the bulletin less than 5 degrees above the morning, at least 200 of those.
                    The two are taken as having nothing to do with each other. Smoothed by 0.7 degrees for the evening, as in heat.py, not at all for the morning.
One change          The first draft took the evening's errors from all days of one station. On weather alone, no price read, it was too sure of itself in New York (said 88%, came 65% of 55), because evenings close to the morning's low more often end colder
                    than the bulletin says. So days like this one, and all cities. Changed once, before any price was compared with a result.
Which days          Only if the evening has a chance of at least 10% of ending below the morning's whole degree.
Bet                 One a question, 8 cents too cheap after fees, limit leaving 5, filled within three hours, because later the evening itself can be seen.
What hangs together One cold front reaches many cities within two days. So all bets of two days are one round.
Months              Research: 29 January to 31 July 2026. Proof: from 1 August 2026, judged by fresh.py. The day was chosen by the calendar, so that both parts hold some cold months in the end. No month before 29 January is touched.
                    thirds_again.py used prices of the same questions, one in three, for another rule. How the bets of this one went nobody has seen.
Could it pass       Counted with exactly these rules in six cities on 10 to 20 April and 10 to 20 June 2026, who won left unread: 26 bets at an average of 25 cents, so perhaps 200 a month in twenty cities. With 800 research bets, 1,000 fresh ones and 200 more
                    a month it would pass 78% of the time if it is worth 4 cents a bet, 48% at 3 cents. With half as many bets 62% at 5 cents. All of that is too kind, because bets on the same front win and lose together.
Everything else     Prices and fees as in bets.py. Private as in later.py: fetched for the test, kept nowhere, only totals are shown.
"""
import io
import json
import urllib.parse
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

from . import bets as B, fresh as F, later
from .degrees import PLACE
from .heat import get, span, when

DAY, HOUR = pd.Timedelta(days=1), pd.Timedelta(hours=1)
LOOK, KNOWN, WINDOW = 19, 17.5, 3                                                               # hours UTC, and hours to be filled in
START, SPLIT = later.START, pd.Timestamp("2026-08-01", tz="UTC")
PAST, LEAST, CALM, WARMER, CLOSE, CAN = 180, 200, 20, 4, 5, .10
IEM = "https://mesonet.agron.iastate.edu/"
CITY = {p[1]: (s, p[4]) for s, p in PLACE.items()}                                             # Kalshi's series: station, hours from UTC in standard time


# ---- the data. Times are UTC without a zone, days are days in standard time

def reports(text):
    """Every report of a station: time, temperature, and the low of the six hours before if it gives one."""
    d = pd.read_csv(io.StringIO(text), na_values=["M"], low_memory=False)
    six = d.metar.astype(str).str.extract(r"RMK.*?\s2([01])(\d{3})(?=\s|$)")
    low = pd.to_numeric(six[1]) / 10 * np.where(six[0] == "1", -1, 1)
    out = pd.DataFrame({"t": pd.to_datetime(d.valid, format="ISO8601"), "temp": pd.to_numeric(d.tmpf, errors="coerce"), "six": low * 1.8 + 32})
    return out.dropna(subset=["temp", "six"], how="all").drop_duplicates("t").set_index("t").sort_index()


def bulletins(text):
    d = pd.read_csv(io.StringIO(text), low_memory=False)[["runtime", "ftime", "tmp"]]
    at = lambda x: pd.to_datetime(x, utc=True, format="ISO8601").dt.tz_localize(None)
    return pd.DataFrame({"ran": at(d.runtime), "for": at(d.ftime), "temp": pd.to_numeric(d.tmp, errors="coerce")}).dropna()


def official(texts):
    return pd.Series({pd.Timestamp(r["valid"]): float(r["low"]) for t in texts for r in json.loads(t)["results"] if isinstance(r.get("low"), (int, float))}, dtype=float).sort_index()


def fetch_station(s, first, last):
    """first, last: days without a zone. Reports are asked for by station without the K."""
    a, b, z = first - DAY, last + 2 * DAY, "T00:00Z"
    q = {"station": s[1:], "year1": a.year, "month1": a.month, "day1": a.day, "year2": b.year, "month2": b.month, "day2": b.day, "tz": "Etc/UTC", "format": "onlycomma", "latlon": "no", "missing": "M", "trace": "T"}
    obs = get(f"{IEM}cgi-bin/request/asos.py?data=tmpf&data=metar&report_type=3&report_type=4&{urllib.parse.urlencode(q)}")
    mos = get(f"{IEM}cgi-bin/request/mos.py?station={s}&model=NBS&sts={a:%Y-%m-%d}{z}&ets={b:%Y-%m-%d}{z}&format=csv")
    return reports(obs), bulletins(mos), official([get(f"{IEM}json/cli.py?station={s}&year={y}") for y in range(first.year, last.year + 1)])


# ---- the forecast

def daily(obs, mos, cli, offset):
    """One row a day: morning, bulletin for the evening (both known at the look), coldest evening report and the official low (both only known the day after)."""
    rows = {}
    runs = {k: g for k, g in mos.groupby("ran")}
    order = np.array(sorted(runs), "datetime64[ns]")
    for day in pd.date_range((obs.index.min() + DAY).normalize(), obs.index.max().normalize()):
        begins, look = day - offset * HOUR, day + LOOK * HOUR
        ends = begins + DAY
        early = obs[(obs.index >= begins) & (obs.index < look)]
        i = np.searchsorted(order, np.datetime64(day + KNOWN * HOUR), "right") - 1
        if early.temp.count() < 6 or i < 0 or order[i] < np.datetime64(look - 12 * HOUR):
            continue
        six = early.six[early.index >= begins + 5.75 * HOUR]                                      # its six hours began at midnight or later
        cold = early.temp.min()
        six = six[(six <= cold + .01) & (six >= cold - 6)]                                        # anything else is a garbled report
        g = runs[pd.Timestamp(order[i])]
        g = g[(g["for"] > look) & (g["for"] <= ends + HOUR)]
        late = obs[(obs.index >= look) & (obs.index < ends)]
        after, late = late.six[late.index >= look + 4.5 * HOUR], late.temp.dropna()                # the first six hours begin at 18:00, in the warm part of the day
        after = after[(after <= late.min() + .01) & (after >= late.min() - 6)]
        if g.empty:
            continue
        rows[day] = (np.floor(np.nanmin([cold, six.min()]) + .5), g.temp.min(), np.nanmin([late.min(), after.min()]) if len(late) >= .7 * ((ends - look) / HOUR) else np.nan, cli.get(day, np.nan))
    return pd.DataFrame.from_dict(rows, orient="index", columns=["morning", "says", "evening", "low"])


def errors(t, everybody, day):
    """What the morning and the bulletin were off by, on days that were over and reported at the look. None if there are too few. everybody: the tables of all cities in one."""
    past = lambda x: x[(x.index >= day - PAST * DAY) & (x.index < day - DAY)]
    p, q = past(t), past(everybody)
    calm, like = p[p.evening >= p.morning + WARMER], q[q.says < q.morning + CLOSE]
    a, b = (calm.low - calm.morning).dropna().to_numpy(), (like.evening - like.says).dropna().to_numpy()
    return (a, b) if len(a) >= CALM and len(b) >= LEAST else None


def above(x, morning, says, off, smooth=.7):
    """Chance that the low is x or higher, x a whole degree: the morning holds, and the evening doesn't go below."""
    if not np.isfinite(x):
        return 1.0 if x < 0 else 0.0
    return float(np.mean(morning + off[0] >= x) * np.mean(1 - B.bell((x - .5 - says - off[1]) / smooth)))


def chance(low, high, morning, says, off):
    return above(low, morning, says, off) - above(high + 1, morning, says, off)


def matters(morning, says, off, smooth=.7):
    """Chance that the evening ends below the morning's whole degree."""
    return float(np.mean(B.bell((morning - .5 - says - off[1]) / smooth)))


def looks(t, everybody):
    """The days worth a bet: morning, bulletin and errors."""
    out = {}
    for day, r in t.iterrows():
        off = errors(t, everybody, day)
        if off is not None and matters(r.morning, r.says, off) >= CAN:
            out[day] = (r.morning, r.says, off)
    return out


# ---- the bets

def fetch(start, now, series=tuple(CITY)):
    """Filled bets of all days from `start` to `now`."""
    day = lambda t: pd.Timestamp(t).tz_convert(None).normalize()
    with ThreadPoolExecutor(3) as pool:
        got = dict(zip(series, pool.map(lambda s: daily(*fetch_station(CITY[s][0], day(start) - (PAST + 5) * DAY, day(now)), CITY[s][1]), series)))
    everybody = pd.concat(got.values()).sort_index()
    good = {s: looks(t, everybody) for s, t in got.items()}
    print("CHECK days with a chance of a colder evening:", sum(d >= day(start) for g in good.values() for d in g), "of", sum(int((t.index >= day(start)).sum()) for t in got.values()), flush=True)
    of = lambda m: (m["ticker"].split("-")[0], when(m["ticker"]))
    look = lambda m: (of(m)[1] + LOOK * HOUR).tz_localize("UTC")
    keep = lambda m: start <= look(m) < now and of(m)[1] in good[of(m)[0]] and pd.Timestamp(m["open_time"]) < look(m) < pd.Timestamp(m["close_time"])
    a, b, ms = later.fetch(series, keep, window=lambda m: (look(m) - DAY, look(m) + (WINDOW + 1) * HOUR), start=start, end=now)
    rows, agree = [], []
    for m in ms:
        s, d = of(m)
        low, high = span(m.get("yes_sub_title") or "")
        if np.isnan(low) or np.isnan(high):
            continue
        true = got[s].low.get(d, np.nan)
        if not np.isnan(true):
            agree.append((low <= true <= high) == (m["result"] == "yes"))
        rows.append({"ticker": m["ticker"], "event": m["event_ticker"], "at": look(m), "chance": chance(low, high, *good[s][d])})
    print("CHECK the daily report agrees with how questions were settled:", round(float(np.mean(agree)), 4) if agree else None, len(agree), flush=True)
    if len(agree) >= 30 and np.mean(agree) < .97:
        raise ValueError("our numbers are not the ones Kalshi uses")
    was = B.MARKETS, B.HOURS
    B.MARKETS, B.HOURS = a, b
    try:
        c = B.db()
        d = B.fill(c, B.choose(c, pd.DataFrame(rows)), WINDOW)
    finally:
        B.MARKETS, B.HOURS = was
    return d.assign(round=(d["at"].dt.tz_convert(None) - F.EPOCH) // (2 * DAY))


def main():
    old = fetch(START, SPLIT)

    def fresh():
        now = pd.Timestamp.now(tz="UTC").normalize()
        return fetch(SPLIT, now), now - 2 * DAY                                                  # settled the morning after
    F.run("colder", "The low isn't over at noon", old, fresh, ["Bet on yes", "Bet on no"], [lambda d: d.side == "yes", lambda d: d.side == "no"], split=SPLIT)


if __name__ == "__main__":
    main()
