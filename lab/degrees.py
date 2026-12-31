"""Prediction markets: five weather models instead of one, for tomorrow's highs and lows.

Written down on 31 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Question            Two of them. A: is a mix of five free forecasts closer to the settled temperature than the one behind heat.py and club.py? B: does it know anything that Kalshi's price doesn't?
What was known      A was looked at on a small scale first. On 465 highs from 20 November to 20 December 2026 another project's mix (github.com/physicalreasoning/forward, frozen in October) missed by 1.52 degrees instead of
                    1.75 with the National Blend alone. On 29 December days of github.com/jmo1130/dewpoint an equal mix was 0.22 better on highs and not clearly better on lows. This very code, tried out on those
                    December days, was 0.29 and 0.18 degrees ahead, against a rule with hardly any past to learn from. So A's verdict leaves out every day from 20 November on. For B we have only read what others report: a mix of price and forecast gained a little until autumn 2026 (isotherm), and nothing live since October (the same project, highs in
                    seven cities) or on 1 October to 10 December (Rel0ru). None of them used this mix on highs and lows of twenty cities. Nobody here has looked at a price of these months.
Data                Forecasts of 12:00 UTC the day before by ECMWF's learned model (AIFS), ECMWF, the American GFS and the German ICON, each exactly as it was issued: Open-Meteo's Single Runs, CC BY 4.0, free for
                    non-commercial use, kept since 2 April 2026. The National Blend's bulletin of 18 or 19 UTC with its own doubt, and the daily climate reports, from Iowa State. Twenty cities.
A day               Midnight to midnight in standard time, summer too, as in the climate reports.
Mix                 Each model is first set right for its usual miss in that city over the last 60 days (counted as if there were 5 more days without a miss). Then the weights of the five are learned from all cities
                    together, on every earlier day, held towards equal shares. A missing model is replaced by the average of the others. The Blend and two more must be there, and 60 earlier days.
Doubt               Learned from past misses of all cities: a fixed part, a part that grows with how much the five disagree, and a part that grows with the Blend's own doubt. Then the shape of past misses, so rare
                    large ones count. Each city's own size of miss is mixed in.
Known in time       Decisions are at 22:00 UTC the day before. Only reports up to two days before the day in question are learned from.

A, the forecast     1 July to 19 November 2026, highs and lows apart. Score: the log of the chance given to the exact degree. Holds if the mix is ahead of today's rule (the Blend and a year of its misses, heat.chance) on both,
                    each with a 95% interval, by whole days, above zero. Shown beside it: the Blend with its own doubt, and the mix with one fixed doubt, to see what each step brings.
B, the price        Only if A holds. 6 October 2026 to 31 March 2027, counted once, on 3 April 2027 or later (`python -m lab.degrees_price`). The price of a range is the best bid at 22:00 UTC, all ranges brought to a sum of 1, which is the strictest price others have found. The mix is added
                    very lightly: price x forecast^0.1. It must beat the price, and also price^1.1, because making any price a bit bolder helps by itself and proves nothing about the weather. The larger of the two
                    luck numbers, from daily sums, counts against the usual bar (bets.py).
Bets                Shown, but not the question, because with so few they could hardly pass (lab.power: 1,400 bets at 2 cents pass 1 time in 5). price x forecast^0.3, buy what is really on offer, 3 cents too cheap after
                    fees, one a question. The usual checks of bets.py are run on these, and what they say is what the page shows as passed or not.
What follows        A fails: the live rules stay. A holds and B passes: the mix takes the place of the Blend in club.py, with new pretend bets counted from zero. A holds and B doesn't pass: temperatures are closed for good, live
                    bets included, unless somebody has a source that isn't free to everyone.
Power               Simulated beforehand (power() below, luck bar 0.29%), for a forecast that deserves this weight beside the price: 0.1 passes 13% of the time, 0.15 58%, 0.2 86%. To the end of December alone it would have been 3, 19 and
                    44%, so B waits for spring. Others measured a weight of about 0.4 for two such forecasts over a whole year and 0.1 in winter. A needs no simulation: the difference seen before was over 4 standard errors
                    on 28 days, and here there are 142.
Private             As in later.py: prices are fetched for the test and thrown away, only totals are shown.
"""
import io
import json
import math
import time
import urllib.error
import urllib.parse
import urllib.request

import numpy as np
import pandas as pd

from skud import checks
from skud.store import ROOT, now

from . import bets as B, club, heat, later
from .hub import WHO
from .insiders import CACHE

DAY, HOUR = pd.Timedelta(days=1), pd.Timedelta(hours=1)
# station: Kalshi's highs, Kalshi's lows, latitude, longitude, hours from UTC in winter
PLACE = {"KNYC": ("KXHIGHNY", "KXLOWTNYC", 40.779, -73.969, -5), "KMDW": ("KXHIGHCHI", "KXLOWTCHI", 41.786, -87.752, -6), "KMIA": ("KXHIGHMIA", "KXLOWTMIA", 25.788, -80.317, -5),
         "KAUS": ("KXHIGHAUS", "KXLOWTAUS", 30.183, -97.680, -6), "KDEN": ("KXHIGHDEN", "KXLOWTDEN", 39.847, -104.656, -7), "KPHL": ("KXHIGHPHIL", "KXLOWTPHIL", 39.873, -75.227, -5),
         "KLAX": ("KXHIGHLAX", "KXLOWTLAX", 33.938, -118.389, -8), "KDCA": ("KXHIGHTDC", "KXLOWTDC", 38.848, -77.034, -5), "KBOS": ("KXHIGHTBOS", "KXLOWTBOS", 42.361, -71.010, -5),
         "KATL": ("KXHIGHTATL", "KXLOWTATL", 33.630, -84.442, -5), "KLAS": ("KXHIGHTLV", "KXLOWTLV", 36.072, -115.163, -8), "KDFW": ("KXHIGHTDAL", "KXLOWTDAL", 32.897, -97.022, -6),
         "KPHX": ("KXHIGHTPHX", "KXLOWTPHX", 33.428, -112.004, -7), "KSFO": ("KXHIGHTSFO", "KXLOWTSFO", 37.620, -122.365, -8), "KOKC": ("KXHIGHTOKC", "KXLOWTOKC", 35.389, -97.601, -6),
         "KHOU": ("KXHIGHTHOU", "KXLOWTHOU", 29.638, -95.283, -6), "KSAT": ("KXHIGHTSATX", "KXLOWTSATX", 29.544, -98.484, -6), "KSEA": ("KXHIGHTSEA", "KXLOWTSEA", 47.445, -122.314, -8),
         "KMSP": ("KXHIGHTMIN", "KXLOWTMIN", 44.883, -93.229, -6), "KMSY": ("KXHIGHTNOLA", "KXLOWTNOLA", 29.993, -90.251, -6)}
RUNS = {"aifs": "ecmwf_aifs025_single", "ifs": "ecmwf_ifs025", "gfs": "gfs_global", "icon": "icon_global"}
MODELS, KINDS = [*RUNS, "nbm"], ("high", "low")
FIRST, A, SEEN, START, END = (pd.Timestamp(x) for x in ("2026-04-03", "2026-07-01", "2026-11-20", "2026-10-06", "2027-03-31"))
DONE = ROOT / "data" / "degrees.json"
LEAST, HOLD, LITTLE, SOME, FLOOR = 60, 200.0, .1, .3, 5e-4


# ---- the data

def extremes(hours, day, offset):
    """Highest and lowest of the 24 hours of a day in standard time. hours: Series by UTC time without zone. Nothing if four or more are missing."""
    a = day - offset * HOUR
    x = hours[(hours.index >= a) & (hours.index < a + DAY)].dropna()
    return (x.max(), x.min()) if len(x) > 20 else (np.nan, np.nan)


def patient(ask, models, wait=time.sleep):
    """The answer, or None if there is no such run (Open-Meteo says 400). Anything else is trouble and never counts as "no run": it is waited out, and if it stays the whole thing stops, or days would be missing without anybody noticing."""
    for tries in range(6):
        try:
            return ask(models)
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            if getattr(e, "code", None) == 400:
                return None
            if tries == 5:
                raise SystemExit(f"Open-Meteo refuses or is down ({getattr(e, 'code', type(e).__name__)}). What is there so far is kept, so the next run goes on from here.")
        wait(70 * (tries + 1))                                                                  # too many in a minute, or trouble over there


def issued(day):
    """What the four models said at 12 UTC the day before `day`, all cities in one request. A model that has no such run is left out."""
    at = lambda i: ",".join(str(p[i]) for p in PLACE.values())
    ask = lambda models: json.loads(urllib.request.urlopen(urllib.request.Request("https://single-runs-api.open-meteo.com/v1/forecast?" + urllib.parse.urlencode(
        {"latitude": at(2), "longitude": at(3), "hourly": "temperature_2m", "models": ",".join(models), "run": f"{day - DAY:%Y-%m-%d}T12:00", "forecast_days": 3, "temperature_unit": "fahrenheit", "timezone": "GMT"}, safe=","),
        headers=WHO), timeout=180).read())
    out = []

    def read(got, models):
        for (st, p), g in zip(PLACE.items(), got, strict=True):
            h = g["hourly"]
            for m in models:
                v = h.get(f"temperature_2m_{RUNS[m]}", h.get("temperature_2m") if len(models) == 1 else None)
                if v:
                    hi, lo = extremes(pd.Series(v, pd.to_datetime(h["time"]), dtype=float), day, p[4])
                    out.extend([(st, day, "high", m, hi), (st, day, "low", m, lo)])
    got = patient(ask, list(RUNS.values()))
    if got is not None:
        read(got, list(RUNS))
        return out
    for m in RUNS:                                                                              # one of them has no such run, so they are asked one by one
        got = patient(ask, [RUNS[m]])
        if got is None:
            print("CHECK no run of", m, "for", day.date(), flush=True)
        else:
            read(got, [m])
        time.sleep(15)
    return out


def said_so_far(last):
    """What the models said for every day up to `last`. Two hours of asking, so it is kept every ten days, and a run that broke off is gone on with."""
    f, columns = CACHE / "degrees-said.parquet", ["station", "day", "kind", "model", "v"]
    d = pd.read_parquet(f) if f.exists() else pd.DataFrame(columns=columns)
    days, new = [x for x in pd.date_range(FIRST, last) if x not in set(pd.to_datetime(d.day))], []
    try:
        for x in days:
            new += issued(x)
            time.sleep(15)                                                                      # twenty cities count as twenty requests, and 5,000 an hour are free
            if len(new) >= 1600:
                d, new = pd.concat([d, pd.DataFrame(new, columns=columns)]) if len(d) else pd.DataFrame(new, columns=columns), []
                d.to_parquet(f)
    finally:
        if new:
            d = pd.concat([d, pd.DataFrame(new, columns=columns)]) if len(d) else pd.DataFrame(new, columns=columns)
            d.to_parquet(f)
    return d[d.day <= last]


def bulletin(text):
    """The National Blend's high and low for the next day from its evening bulletin, with its own doubt: day, kind, nbm, doubt."""
    d = pd.read_csv(io.StringIO(text), low_memory=False)
    d = d[d.runtime.str[11:13].isin(["18", "19"])].reindex(columns=["runtime", "ftime", "txn", "xnd"])
    ran, for_ = (pd.to_datetime(x, utc=True).dt.tz_convert(None) for x in (d.runtime, d.ftime))
    d = d.assign(ran=ran, day=ran.dt.normalize() + DAY, gap=(for_ - ran.dt.normalize()) / HOUR, nbm=pd.to_numeric(d.txn, errors="coerce"), doubt=pd.to_numeric(d.xnd, errors="coerce"))
    d["kind"] = d.gap.map({48.0: "high", 36.0: "low"})                                       # the number for 00 UTC is the day's high, the one for 12 UTC the morning's low
    d = d[d.kind.notna() & d.nbm.between(-80, 140)].sort_values("ran").drop_duplicates(["day", "kind"], keep="last")
    return d[["day", "kind", "nbm", "doubt"]].assign(doubt=lambda x: x.doubt.where(x.doubt.between(0, 40)))


def gather(last):
    """One row per station, day and kind: what every model said and what the report said."""
    CACHE.mkdir(exist_ok=True)
    f = CACHE / f"degrees-{last:%Y%m%d}.parquet"
    if f.exists():
        return pd.read_parquet(f)
    blend, truth = [], []
    for st in PLACE:
        for a in pd.date_range("2025-06-01", last, freq="100D"):
            t = heat.get(f"{heat.IEM}/cgi-bin/request/mos.py?station={st}&model=NBS&sts={a:%Y-%m-%d}T00:00Z&ets={min(a + 100 * DAY, last):%Y-%m-%d}T00:00Z&format=csv")
            if "runtime" in t[:200]:
                blend.append(bulletin(t).assign(station=st))
            time.sleep(1)
        for y in range(2025, last.year + 1):
            r = pd.DataFrame(json.loads(heat.get(f"{heat.IEM}/json/cli.py?station={st}&year={y}"))["results"]).drop_duplicates("valid", keep="last")
            truth += [pd.DataFrame({"station": st, "day": pd.to_datetime(r.valid), "kind": k, "y": pd.to_numeric(r[k], errors="coerce")}) for k in KINDS]
            time.sleep(1)
        print(st, flush=True)
    key = ["station", "day", "kind"]
    s = said_so_far(last).pivot_table(index=key, columns="model", values="v").reindex(columns=list(RUNS)).reset_index()
    d = pd.concat(blend).drop_duplicates(key, keep="last").merge(pd.concat(truth), on=key, how="left").merge(s, on=key, how="left")
    d.to_parquet(f)
    return d


# ---- the forecasts. Each gives, for a day, a middle and possible misses around it, learned only from reports up to two days before.

def straighten(d):
    """Each model set right for its usual miss in that city over the 60 days known two days before. Missing ones become the average of the others. Adds how much they disagree."""
    out = []
    d = d.assign(said=d.nbm, whole=(d[list(RUNS)].notna().sum(axis=1) >= 2).astype(float))
    for _, g in d.sort_values("day").groupby(["station", "kind"]):
        g = g.set_index("day").asfreq("D")
        miss = g[MODELS].rsub(g.y, axis=0).shift(2).rolling(60, min_periods=1)
        x = g[MODELS] + (miss.sum() / (miss.count() + 5)).fillna(0)
        x = x.T.fillna(x.mean(axis=1)).T
        out.append(g.assign(**x, middle=x.mean(axis=1), apart=x.var(axis=1, ddof=0), doubt=g.doubt.fillna(2.5))[g.said.notna()].reset_index())
    return pd.concat(out, ignore_index=True)


def learn(past, spread=True):
    """past: straightened rows with y. Gives the weights, the parts of the doubt, each city's size and the shape of the misses."""
    X, t = past[MODELS].sub(past.middle, axis=0).to_numpy(), (past.y - past.middle).to_numpy()
    w = np.linalg.solve(X.T @ X + HOLD * np.eye(len(MODELS)), X.T @ t)
    e = t - X @ w
    parts = lambda q: np.column_stack([np.ones(len(q))] + ([q.apart, q.doubt ** 2] if spread else []))
    P, on = parts(past), list(range(3 if spread else 1))
    while True:                                                                                 # least squares without negative parts: the worst one is dropped until none is left
        k = np.zeros(P.shape[1])
        k[on] = np.linalg.lstsq(P[:, on], e ** 2, rcond=None)[0]
        if len(on) == 1 or k.min() >= 0:
            break
        on.remove(int(np.argmin(k)))
    size = lambda q: np.sqrt(np.maximum(parts(q) @ k, .64))
    z = pd.Series(e / size(past), past.station.to_numpy())
    own = np.sqrt(((z ** 2).groupby(level=0).sum() + 30) / (z.groupby(level=0).size() + 30))
    shape = np.quantile(z / own.reindex(z.index).to_numpy(), (np.arange(200) + .5) / 200)
    return {"w": w, "size": lambda q: size(q) * own.reindex(q.station).fillna(1).to_numpy(), "shape": shape}


def predict(m, q):
    return (q.middle + q[MODELS].sub(q.middle, axis=0).to_numpy() @ m["w"]).to_numpy(), m["size"](q)


def between(middle, size, shape, low, high):
    """Chance that the reported whole degree lies between low and high, both included."""
    x, soft = middle + size * shape, .25 * size
    return float(np.mean(B.bell((high + .5 - x) / soft) - B.bell((low - .5 - x) / soft)))


def forecasts(d, first, last, least=LEAST, year=120):
    """For every city, day and kind what each of the four forecasts in NAMES needs to give a chance."""
    d, rows = straighten(d), []
    old = {k: g.set_index("day").sort_index() for k, g in d.groupby(["station", "kind"])}
    for kind, every in d.groupby("kind"):
        every = every[every.whole == 1]
        for day, q in every[(every.day >= first) & (every.day <= last)].groupby("day"):
            past = every[(every.day <= day - 2 * DAY) & every.y.notna()]
            if past.day.nunique() < least:
                continue
            full, flat = learn(past), learn(past, False)
            (mid, size), (_, same) = predict(full, q), predict(flat, q)
            for i, r in enumerate(q.itertuples()):
                h = old[r.station, kind]
                h = h[(h.index <= day - 2 * DAY) & (h.index >= day - 366 * DAY)]
                e = (h.y - h.said).dropna()
                if len(e) >= year:
                    rows.append({"station": r.station, "day": day, "kind": kind, "y": r.y, "said": r.said, "doubt": r.doubt, "misses": e.to_numpy(), "scaled": (e / np.sqrt(1 + h.doubt[e.index] ** 2)).to_numpy(),
                                 "mid": mid[i], "size": size[i], "same": same[i], "shape": full["shape"], "flat": flat["shape"]})
    return pd.DataFrame(rows)


NAMES = {"rule": "Today's rule: the National Blend and a year of its misses", "doubt": "The same with the Blend's own doubt", "flat": "Five models, one fixed doubt", "mix": "Five models and the day's own doubt"}


def chances(r, low, high):
    """The chance of a range by all four."""
    s = math.sqrt(1 + r.doubt ** 2)
    return {"rule": heat.chance(r.said, r.misses, low, high), "doubt": heat.chance(r.said, r.scaled * s, low, high),
            "flat": between(r.mid, r.same, r.flat, low, high), "mix": between(r.mid, r.size, r.shape, low, high)}


def by_days(x, days, seed=0, tries=4000):
    """Mean of x and its 95% interval when whole days are drawn again and again."""
    g = pd.Series(np.asarray(x, float)).groupby(np.asarray(days)).agg(["sum", "size"]).to_numpy(float)
    r = np.random.default_rng(seed).integers(0, len(g), (tries, len(g)))
    return [round(float(v), 4) for v in (np.mean(x), *np.percentile(g[r, 0].sum(1) / g[r, 1].sum(1), [2.5, 97.5]))]


def closer(f):
    """Part A. f: rows of forecasts() with y."""
    f = f.dropna(subset=["y"]).reset_index(drop=True)
    s = pd.DataFrame([{k: math.log(max(v, FLOOR)) for k, v in chances(r, r.y, r.y).items()} for r in f.itertuples()])
    off = pd.DataFrame({"rule": (f.said + f.misses.map(np.median) - f.y).abs(), "mix": (f.mid - f.y).abs()})
    return {k: {"n": int(len(g)), "days": int(g.day.nunique()), "score": {n: round(float(s.loc[g.index, n].mean()), 4) for n in NAMES}, "ahead of the rule": {n: by_days(s.loc[g.index, n] - s.loc[g.index, "rule"], g.day) for n in NAMES if n != "rule"},
                "typical miss": {n: round(float(off.loc[g.index, n].mean()), 3) for n in off}, "miss less than the rule": by_days(off.loc[g.index, "rule"] - off.loc[g.index, "mix"], g.day)} for k, g in f.groupby("kind")}


def holds(a):
    return set(a) == set(KINDS) and all(x["ahead of the rule"]["mix"][1] > 0 for x in a.values())


# ---- the price

def quote(candles, at):
    """Best bid and offer for yes at a moment, from the last hourly candle that had closed by then and is less than a day old."""
    old = [c for c in candles if at - 86400 < c["end_period_ts"] <= at]
    if not old:
        return None
    c, out = max(old, key=lambda x: x["end_period_ts"]), []
    for k in ("yes_bid", "yes_ask"):
        x = c.get(k) or {}
        v = x.get("close_dollars", x.get("close"))                                              # older candles have only the second name
        if v is None:
            return None
        out.append(float(v) / (100 if isinstance(v, int) else 1))                               # whole numbers are cents
    return tuple(out)


def candles(q, at, moved):
    """{ticker: hourly prices} of one question. Old ones lie at another address, and around the day they are moved one may still be at the first."""
    span, names = f"start_ts={at - 86400}&end_ts={at}&period_interval=60", [m["ticker"] for m in q]
    old = lambda: {t: json.loads(heat.get(f"{club.API}/historical/markets/{t}/candlesticks?{span}")).get("candlesticks") or [] for t in names}
    new = lambda: {x["market_ticker"]: x["candlesticks"] for x in json.loads(heat.get(f"{club.API}/markets/candlesticks?market_tickers={','.join(names)}&{span}"))["markets"]}
    if pd.Timestamp(q[0]["close_time"]) >= moved:
        return new()
    try:
        return old()
    except urllib.error.HTTPError as e:
        if e.code != 404:
            raise
        return new()


def ladders():
    """Every settled question of the months in question with a full set of prices at 22:00 UTC the day before."""
    moved, out, lost = pd.Timestamp(json.loads(heat.get(f"{club.API}/historical/cutoff"))["trades_created_ts"]), [], {}
    for st, p in PLACE.items():
        for kind, series in zip(KINDS, p[:2]):
            ms = {}
            for path in ("historical/markets?", "markets?status=settled&"):
                ms |= {m["ticker"]: m for m in later.pages(f"{path}series_ticker={series}", "markets") if m.get("result") in ("yes", "no")}
            events = {}
            for m in ms.values():
                if START <= (day := heat.when(m["ticker"])) <= END:
                    events.setdefault(day, []).append(m)
            for day, q in sorted(events.items()):
                at = int((day - 2 * HOUR).tz_localize("UTC").timestamp())
                c = candles(q, at, moved)
                time.sleep(.2)
                got = [(m["ticker"], *heat.span(m["yes_sub_title"]), quote(c.get(m["ticker"], []), at), m["result"] == "yes", m["close_time"]) for m in q]
                why = whole(got)
                lost[why] = lost.get(why, 0) + 1
                if why == "ok":
                    out.append({"station": st, "kind": kind, "day": day, "low": [g[1] for g in got], "high": [g[2] for g in got], "bid": [g[3][0] for g in got], "ask": [g[3][1] for g in got], "yes": [g[4] for g in got],
                                "closed": got[0][5]})
            print(series, len(events), flush=True)
    print("CHECK questions:", lost, flush=True)
    return pd.DataFrame(out)


def whole(got):
    """A question can be scored if its ranges cover every degree once, every range has a price and exactly one came true."""
    g = sorted(got, key=lambda x: x[1])
    if len(g) < 3 or sum(x[4] for x in g) != 1 or any(np.isnan(x[1]) for x in g):
        return "unclear"
    if g[0][1] != -np.inf or g[-1][2] != np.inf or any(b[1] - a[2] != 1 for a, b in zip(g, g[1:])):
        return "gaps"
    return "ok" if all(x[3] for x in g) else "no price"


def mixed(price, chance, weight):
    """The price with a little of the forecast."""
    x = np.asarray(price, float) * np.maximum(np.asarray(chance, float), 1e-3) ** weight
    return x / x.sum()


def beside(q, f):
    """q: ladders, f: forecasts. For every question the price, the chances of the rule and of the mix, all as lists."""
    d = q.merge(f.drop(columns="y"), on=["station", "day", "kind"])
    got = [[chances(r, a, b) for a, b in zip(r.low, r.high)] for r in d.itertuples()]
    price = [(lambda x: x / x.sum())(np.maximum(np.asarray(b, float), .005)) for b in d.bid]
    agree = np.mean([sum(a <= y <= b for a, b, won in zip(r.low, r.high, r.yes) if won) for r, y in zip(d.itertuples(), d.merge(f[["station", "day", "kind", "y"]], on=["station", "day", "kind"]).y) if y == y])
    print("CHECK our reports agree with how questions were settled:", round(float(agree), 4), "of", len(d), flush=True)
    return d.assign(price=price, rule=[np.array([c["rule"] for c in g]) for g in got], mix=[np.array([c["mix"] for c in g]) for g in got])


def adds(d, use="mix"):
    """Part B: what the forecast adds to the log score of the price, and to a price made bolder without any forecast."""
    hit = [int(np.argmax(y)) for y in d.yes]
    on = lambda make: np.array([math.log(make(r)[h]) for r, h in zip(d.itertuples(), hit)])
    pool, out = on(lambda r: mixed(r.price, getattr(r, use), LITTLE)), {}
    for name, base in (("the price", on(lambda r: r.price)), ("a bolder price", on(lambda r: mixed(r.price, r.price, LITTLE)))):
        day = pd.Series(pool - base, d.day.to_numpy()).groupby(level=0).sum()
        z = float(day.mean() / day.std() * math.sqrt(len(day))) if len(day) > 20 and day.std() > 0 else 0.0
        out[name] = {"ahead": by_days(pool - base, d.day), "z": round(z, 3), "luck": checks.tail(z)}
    return out | {"n": int(len(d)), "days": int(d.day.nunique()), "luck": max(x["luck"] for x in out.values())}


def bought(d):
    """Pretend bets at prices on offer: the best of each question, 3 cents too cheap after fees."""
    out = []
    for r in d.itertuples():
        p, best = mixed(r.price, r.mix, SOME), None
        for i, fair in enumerate(p):
            for side, cost, chance, won in (("yes", r.ask[i], fair, r.yes[i]), ("no", 1 - r.bid[i], 1 - fair, not r.yes[i])):
                if .05 <= cost <= .95 and (edge := chance - cost - B.fee(cost)) >= .03 and (best is None or edge > best["edge"]):
                    at = (r.day - 2 * HOUR).tz_localize("UTC")
                    best = {"edge": edge, "side": side, "paid": cost, "won": float(won), "at": at, "bought": at, "closed": pd.Timestamp(r.closed), "kind": r.kind}
        if best:
            out.append(best)
    return pd.DataFrame(out, columns=["edge", "side", "paid", "won", "at", "bought", "closed", "kind"])


def power(worth, days=87, series=40, need=.0029, runs=300, seed=0):
    """How often part B would pass if the truth really were price x forecast^worth. Six ranges of two degrees, as at Kalshi. The price misses by 2.0 degrees, the forecast by 2.3, and their middles are typically 1.2 apart."""
    g, ok, cuts = np.random.default_rng(seed), 0, np.array([-4, -2, 0, 2, 4.0])
    bars = lambda m, s: np.maximum(np.diff(np.column_stack([np.zeros(len(m)), B.bell((cuts[None] - m[:, None]) / s), np.ones(len(m))]), axis=1), 1e-3)
    part = lambda x: x / x.sum(1, keepdims=True)
    for _ in range(runs):
        n = days * series
        m = g.uniform(-1, 1, n)
        p, f = part(bars(m, 2.0)), part(bars(m + g.normal(0, 1.2, n), 2.3))
        y = (part(p * f ** worth).cumsum(1) < g.random(n)[:, None]).sum(1).clip(0, 5)
        at = lambda x: np.log(part(x)[np.arange(n), y])
        s = [(at(p * f ** LITTLE) - at(base)).reshape(days, series).sum(1) for base in (p, p ** (1 + LITTLE))]
        ok += checks.tail(min(float(x.mean() / x.std(ddof=1) * math.sqrt(days)) for x in s)) <= need
    return ok / runs


def main():
    """Part A. No price is read."""
    last = min(END, pd.Timestamp(now()[:10]) - 2 * DAY)
    d = gather(last)
    print("CHECK rows:", len(d), "with a report:", int(d.y.notna().sum()), "models there since April:", d[d.day >= FIRST][MODELS].notna().mean().round(3).to_dict(), flush=True)
    f = forecasts(d, A, last)
    a = closer(f[f.day < SEEN])
    DONE.write_text(json.dumps({"at": now(), "names": NAMES, "a": a, "days left out": closer(f[f.day >= SEEN]), "holds": holds(a)}, indent=1))
    print(DONE.read_text())


if __name__ == "__main__":
    main()
