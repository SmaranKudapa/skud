"""Prediction markets: totals that are partly known, many kinds in one test. A follower: the rules stand now, the answers come later.

Written down on 31 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Question            "How much rain, how much snow, how many heating or cooling degree days this month?", asked for some forty, thirty and fifteen cities, and "How many airport passengers a day this week?"
Research            wet_month.py (6 cents a bet ahead on 82 bets) and airports.py (9 on 114) came closest among all ideas, and each had too few bets. Both are the same idea: what has already been counted, plus
                    what usually comes in the time that is left. People stretch the recent weather into the future (Kahneman and Tversky, 1973).
Why it might not    The next week can be forecast, and that is left out here. The crowd sees it. So only the first half of a month is used, when most of what is left lies beyond any forecast.
Questions           Only ones no test here has used. Snow: from February 2026. Rain: from December 2026 (wet_month.py used February to November 2026). Degree days: from January 2027. Airports: weeks that end after
                    1 January 2027. A month counts once it has been over for four days, so that lines passed early and lines passed late are both in.
Data                Daily rain, snow and degree days from the Regional Climate Centers, a trace counting as nothing. The TSA's daily counts. If our numbers agree with fewer than 97% of the settled answers of a kind,
                    the whole test stops without a result.
Forecast            Months: what fell up to the day before, plus what fell from this day to the end of the month in each earlier year, and in the same stretch a week earlier and a week later. Years since 2001, for degree
                    days the last 15, because it has become warmer. At least 40 such stretches. Airports: as in airports.py, with its misses of the last 52 weeks.
Chances             One rule for all: how many of those possible totals lie above the line (or between the lines), smoothed by 0.3 of their spread.
Bet                 Months: looked at on the 5th, 10th and 15th at 17:00 UTC, and the first of these days that offers a bet is taken. Airports: Thursday, 17:00 UTC. One bet a question, 8 cents too cheap after fees, limit
                    leaving 5, filled within a day.
When it is opened   Once, on the first run that finds 600 bets settled on at least 60 different days. Until then a run says only how many bets there are, never how they went. All months of one kind end on the same night
                    and the luck check counts nights: if it is worth 7 cents a bet, 300 bets (a year) would pass 12% of the time, and 600 (two years) 42%.
Everything else     Fees and checks as in bets.py. Private as in later.py. There are no hidden months. Passing earns it a place among the live paper bets.

python -m lab.totals    safe to run as often as you like. It is not in the queue, so it doesn't raise the luck bar before it is opened.
"""
import json
import re
from urllib.error import HTTPError
from urllib.parse import quote

import numpy as np
import pandas as pd

from skud import bills

from . import airports, bets as B, club, heat, later
from .insiders import publish

DAY, LOOKS, BETS, NIGHTS, LEAST = pd.Timedelta(days=1), (5, 10, 15), 600, 60, 40
KIND = {"rain": ("pcpn", r"^KXRAIN([A-Z]{2,5})M$", "2026-12-01"), "snow": ("snow", r"^KX([A-Z]{2,5})SNOWM$", "2026-02-01"), "degrees": ("hdd", r"^KXHDD([A-Z]{3})$", "2027-01-01"),
        "cooling": ("cdd", r"^KXCDD([A-Z]{3})$", "2027-01-01")}
WEEKS = pd.Timestamp("2027-01-02")
# The official station of a city, for questions that name the city only.
STATION = {"NYC": "NYC", "CHI": "ORD", "DET": "DTW", "DEN": "DEN", "BOS": "BOS", "PHIL": "PHL", "SEA": "SEA", "SLC": "SLC", "MSP": "MSP", "MKE": "MKE", "MSN": "MSN", "PIT": "PIT", "IND": "IND", "STL": "STL", "DSM": "DSM", "PVD": "PVD",
           "PWM": "PWM", "EWR": "EWR", "TTN": "TTN", "SGF": "SGF"}


def kind_of(series):
    return next(((k, re.match(p, series)[1]) for k, (_, p, _) in KIND.items() if re.match(p, series)), (None, None))


def month_of(ticker):
    """The month a question is about, or NaT if it isn't about one whole month."""
    code = ticker.split("-", 1)[1] if "-" in ticker else ""
    if m := re.match(r"(\d{2}[A-Z]{3})-", code):
        return pd.to_datetime(m[1], format="%y%b", errors="coerce")
    if m := re.match(r"(\d{2}[A-Z]{3}\d{2})-(\d{2}[A-Z]{3}\d{2})-", code):
        a, b = (pd.to_datetime(x, format="%d%b%y", errors="coerce") for x in m.groups())
        return a if pd.notna(a) and a.day == 1 and b == a + pd.offsets.MonthEnd(0) else pd.NaT
    return pd.NaT


def lines(m):
    """Yes if the total is above the first and not above the second. "Below" leaves its limit out, "between" takes both ends in."""
    low, high = m.get("floor_strike"), m.get("cap_strike")
    how = {"greater": (low, np.inf), "less": (-np.inf, high), "between": (low, high)}.get(m.get("strike_type"))
    if not how or None in how:
        return None
    low, high = map(float, how)
    return (low - .001, high) if m["strike_type"] == "between" else (low, high - .001) if m["strike_type"] == "less" else (low, high)


def reports(station, element):
    q = json.dumps({"sid": station, "sdate": "2001-01-01", "edate": pd.Timestamp.now().strftime("%Y-%m-%d"), "elems": [{"name": element}]})
    d = pd.DataFrame(json.loads(heat.get("https://data.rcc-acis.org/StnData?params=" + quote(q))).get("data", []), columns=["day", "x"])
    return pd.Series(pd.to_numeric(d.x.replace("T", 0), errors="coerce").to_numpy(float), pd.to_datetime(d.day)).sort_index()


def possible(r, month, day, years=99):
    """The totals this month can still reach, as seen on `day` of it with reports up to the day before, or None."""
    known = r.reindex(pd.date_range(month, periods=day - 1))
    if known.isna().any():
        return None
    out, length = [], month.days_in_month - day + 1
    for y in range(max(r.index[0].year, month.year - years), month.year):
        for shift in (-7, 0, 7):
            x = r.reindex(pd.date_range(pd.Timestamp(y, month.month, day) + shift * DAY, periods=length))
            if x.notna().all():
                out.append(x.sum())
    return known.sum() + np.array(out) if len(out) >= LEAST else None


def chance(t, low, high):
    h = max(.3 * t.std(), 1e-6)
    return float((B.bell((high - t) / h) - B.bell((low - t) / h)).mean())


def yes(total, low, high):
    return low < round(total, 2) <= high


def monthly(ms):
    """Chances for every question about a month, on each of the three days, and how our totals agree with the answers."""
    kept, rows, agree = {}, [], {}
    for m in ms:
        kind, city = kind_of(m["ticker"].split("-")[0])
        month, l = month_of(m["ticker"]), lines(m)
        st = club.place(m) or STATION.get(city)
        if not kind or not st or l is None or pd.isna(month):
            continue
        if (st, kind) not in kept:
            kept[st, kind] = reports("K" + {"DJT": "PBI"}.get(st, st), KIND[kind][0])
        r = kept[st, kind]
        if not len(r):
            continue
        whole = r.reindex(pd.date_range(month, periods=month.days_in_month))
        if whole.notna().all():
            agree.setdefault(kind, []).append(yes(whole.sum(), *l) == (m["result"] == "yes"))
        for day in LOOKS:
            t = possible(r, month, day, 15 if kind in ("degrees", "cooling") else 99)
            if t is not None:
                rows.append({"ticker": m["ticker"], "event": m["event_ticker"], "at": (month + (day - 1) * DAY + pd.Timedelta(hours=17)).tz_localize("UTC"), "chance": chance(t, *l)})
    return pd.DataFrame(rows, columns=["ticker", "event", "at", "chance"]), agree


def weekly(ms, s):
    """The same for airport weeks, with the forecast of airports.py."""
    weeks = pd.date_range("2022-06-05", s.index[-1] + 7 * DAY, freq="W-SUN")
    g = pd.Series({w: airports.guess(s, w) for w in weeks})
    true = pd.Series({w: s.reindex(pd.date_range(w - 6 * DAY, w)).mean(skipna=False) for w in weeks})
    miss = ((true - g) / g).dropna()
    miss.index = (miss.index + 2 * DAY).tz_localize("UTC")
    rows, agree = [], []
    for m in ms:
        week, l = heat.when(m["ticker"]), lines(m)
        if l is None or pd.isna(week):
            continue
        if np.isfinite(true.get(week, np.nan)):
            agree.append((l[0] < true[week] <= l[1]) == (m["result"] == "yes"))
        at = (week - 3 * DAY + pd.Timedelta(hours=17)).tz_localize("UTC")
        e = B.past_errors(miss, at, 364, LEAST)
        if e is not None and np.isfinite(g.get(week, np.nan)):
            rows.append({"ticker": m["ticker"], "event": m["event_ticker"], "at": at, "chance": chance(g[week] * (1 + e), *l)})
    return pd.DataFrame(rows, columns=["ticker", "event", "at", "chance"]), {"airports": agree}


def first_bets(c, table):
    """Each look on its own, and of every question only the first bet that was filled."""
    got = [B.fill(c, B.choose(c, t), 24) for _, t in table.groupby("at")]
    return pd.concat(got).sort_values("at").drop_duplicates("event") if got else pd.DataFrame(columns=["ticker", "event", "at", "closed"])


def ready(d):
    return len(d) >= BETS and d.closed.dt.date.nunique() >= NIGHTS


def bets_of(series, keep, window, table):
    a, b, ms = later.fetch(series, keep, window=window, start=pd.Timestamp("2026-02-01", tz="UTC"))
    t, agree = table(ms)
    for kind, x in agree.items():
        print("CHECK", kind, "agrees with how questions were settled:", round(float(np.mean(x)), 4) if x else "none yet", len(x), flush=True)
        if len(x) >= 100 and np.mean(x) < .97:
            raise ValueError(f"our numbers for {kind} are not the ones Kalshi uses")
    was = B.MARKETS, B.HOURS
    B.MARKETS, B.HOURS = a, b
    try:
        return first_bets(B.db(), t)
    finally:
        B.MARKETS, B.HOURS = was


def main():
    now = pd.Timestamp.now(tz="UTC").tz_convert(None)
    names = [x["ticker"] for x in json.loads(heat.get(f"{club.API}/series"))["series"]]

    def due(m):
        kind, month = kind_of(m["ticker"].split("-")[0])[0], month_of(m["ticker"])
        return bool(kind) and pd.notna(month) and month >= pd.Timestamp(KIND[kind][2]) and month + pd.offsets.MonthEnd(0) + 5 * DAY < now
    span = lambda m: ((month_of(m["ticker"]) + 2 * DAY).tz_localize("UTC"), (month_of(m["ticker"]) + 16 * DAY).tz_localize("UTC"))
    d = [bets_of([s for s in names if kind_of(s)[0]], due, span, monthly)]
    if now > WEEKS + 7 * DAY:
        page = "https://www.tsa.gov/travel/passenger-volumes"
        def year(y):
            try:
                return airports.read(heat.get(f"{page}/{y}"))
            except HTTPError as e:                                                              # as in club.py: early in January last year has no page of its own yet. Weeks with missing days are left out
                if e.code != 404 or y != now.year - 1:
                    raise
                return pd.Series(dtype=float)
        s = pd.concat([year(y) for y in range(2021, now.year)] + [airports.read(heat.get(page))])
        s = s[~s.index.duplicated()].sort_index()
        thursday = lambda m: (heat.when(m["ticker"]) - 3 * DAY).tz_localize("UTC")
        d.append(bets_of(["KXTSAW"], lambda m: pd.notna(heat.when(m["ticker"])) and heat.when(m["ticker"]) >= WEEKS, lambda m: (thursday(m) - 2 * DAY, thursday(m) + 2 * DAY), lambda ms: weekly(ms, s)))
    d = pd.concat([x for x in d if len(x)]) if any(map(len, d)) else d[0]
    if not len(d) or not ready(d):
        print("WAITING", len(d), "of", BETS, "bets, settled on", d.closed.dt.date.nunique() if len(d) else 0, "of", NIGHTS, "different days. Not opened.", flush=True)
        return
    kinds = lambda x: x.ticker.str.split("-").str[0].map(lambda s: kind_of(s)[0] or "airports")
    groups = {"Rain": "rain", "Snow": "snow", "Heating degree days": "degrees", "Cooling degree days": "cooling", "Airports": "airports"}
    rates, need = bills.rates(), B.bar(B.tried("totals"))
    publish("totals", "Totals that are partly known, all together", list(groups), "Average gain on a question that pays $1, after fees",
            lambda opened: {**B.judge(d, rates, need=need), "kind": "bets", "unit": "bets", "from": str(d["at"].min())[:10], "levels": {str(k): B.level(d[kinds(d) == g]) for k, g in enumerate(groups.values())}, "sealed": None, "line": []})


if __name__ == "__main__":
    main()
