"""Can you see a bad harvest from space before the price moves?

Written down on 23 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Why it might work   Healthy leaves reflect light in a way satellites can measure. Paler fields than usual mean less corn and soy, and less supply
                    means higher prices.
Why it might not    The government reports crop conditions every week, and large traders buy much better pictures.
Signal              From mid June to mid October, the fields of 24 places in the eight biggest corn and soy states are less green than at the same
                    time in earlier years by more than half a standard deviation, on average. At least 5 earlier years are needed.
Trade               Each picture covers 16 days and is counted as known 10 days after that. Hold corn and soy funds (CORN and SOYB, half each)
                    until the next picture. Costs 0.1% each way.
Checks              costs, luck (the same signal on the wrong summers, p <= 1%), SPY, eras. Summers from 2010 to 2022.
Hidden years        Summers from 2023 on, once, only on a pass.
Also shown          What prices did after pale, usual and very green pictures.
Known weakness      Thirteen summers is few, so only a strong effect could pass. NASA has also cleaned up old pictures since, which
                    traders at the time didn't have.

Pictures: NASA MODIS MOD13Q1 from the ORNL DAAC. Prices: Tiingo, never saved.
"""
import json
import os
import urllib.error
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

from . import timing as T
from .attention import patient
from .insiders import CACHE, publish

PLACES = [(42.0, -93.5), (41.6, -95.2), (43.1, -92.6), (40.3, -88.9), (39.7, -89.6), (41.4, -89.2), (40.5, -86.6), (40.0, -85.6), (41.1, -86.8), (40.9, -97.6), (41.6, -97.2), (40.5, -99.0),
          (44.1, -94.6), (43.8, -95.6), (45.1, -95.6), (39.4, -93.3), (40.2, -94.8), (38.9, -91.9), (40.6, -83.6), (41.2, -84.2), (39.8, -83.7), (44.3, -97.1), (43.5, -97.2), (45.1, -98.0)]
FIRST, LAST, HALF, LATE = (6, 15), (10, 15), 0.5, 16 + 10


def green(place, year):
    """{picture date: average greenness} for one place and one summer."""
    f = CACHE / f"green-{place[0]}-{place[1]}-{year}.json"
    if f.exists():
        return json.loads(f.read_text())
    try:
        got = patient(f"https://modis.ornl.gov/rst/api/v1/MOD13Q1/subset?latitude={place[0]}&longitude={place[1]}&band=250m_16_days_NDVI"
                      f"&startDate=A{year}145&endDate=A{year}257&kmAboveBelow=1&kmLeftRight=1", 4)
    except (urllib.error.URLError, TimeoutError) as e:
        print("no pictures for", place, year, e)
        return {}
    out = {}
    for s in (got or {}).get("subset", []):
        v = np.array([x for x in s["data"] if x > -2000], float)
        if len(v) > 40:
            out[s["calendar_date"]] = float(v.mean() / 10000)
    if out:
        f.write_text(json.dumps(out))
    return out


def paler(pictures, least=5):
    """pictures: {(place, year): {date: greenness}}. For each picture date, how pale it was against earlier years, averaged over places."""
    rows = [(p, y, k, d, v) for (p, y), got in pictures.items() for k, (d, v) in enumerate(sorted(got.items()))]
    t = pd.DataFrame(rows, columns=["place", "year", "k", "date", "v"])
    t["slot"] = pd.to_datetime(t.date).dt.day_of_year // 16
    out = {}
    for y in sorted(t.year.unique()):
        now_, past = t[t.year == y], t[t.year < y]
        if past.year.nunique() < least:
            continue
        s = past.groupby(["place", "slot"]).v.agg(["mean", "std", "count"])
        j = now_.join(s, on=["place", "slot"])
        j = j[(j["count"] >= least) & (j["std"] > 0)]
        z = -((j.v - j["mean"]) / j["std"])
        for d, q in z.groupby(j.date):
            if len(q) >= 12:
                out[pd.Timestamp(d)] = float(q.mean())
    return pd.Series(out).sort_index()


def main():
    CACHE.mkdir(exist_ok=True)
    last = pd.Timestamp.now(tz="UTC").tz_localize(None).normalize()
    ask = [(p, y) for y in range(2003, last.year + 1) for p in PLACES]
    with ThreadPoolExecutor(6) as x:
        pictures = dict(zip([(str(p), y) for p, y in ask], x.map(lambda a: green(*a), ask)))
    print(sum(len(v) for v in pictures.values()), "pictures from", sum(bool(v) for v in pictures.values()), "of", len(ask), "place-summers", flush=True)
    z = paler(pictures)
    z.index += pd.Timedelta(days=LATE)
    print(z.groupby(z.index.year).mean().round(2).to_dict())
    key = os.environ["TIINGO_KEY"].strip()
    funds = pd.concat([T.tiingo(s, key, "2010-01-01").pct_change() for s in ("corn", "soyb")], axis=1).mean(axis=1).fillna(0)
    price, spy = (1 + funds).cumprod(), T.tiingo("spy", key, "2010-01-01")
    bands = {"Pale fields": (HALF, np.inf), "Usual": (-HALF, HALF), "Very green": (-np.inf, -HALF)}
    publish("crops", "Watching crops from space", list(bands), "What corn and soy did over the next two weeks, compared with a usual summer",
            lambda opened: {**T.judge(z > HALF, price, spy, FIRST, LAST, opened), "levels": T.after(z, price, FIRST, LAST, bands)})


if __name__ == "__main__":
    main()
