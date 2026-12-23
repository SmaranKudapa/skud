"""Does colder weather than usual push up natural gas?

Written down on 23 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Why it might work   Half of American homes heat with gas. A cold spell empties the storage tanks, and traders may be slow to add it all up.
Why it might not    Everyone in that market watches the same weather, and forecasts come first.
Signal              From November to March, the last 14 days were colder than the same days in earlier years by more than half a standard
                    deviation, averaged over 12 cities in the cold, gas-heated part of the country. At least 4 earlier years are needed.
Trade               Weather is counted as known 3 days later. Hold UNG, a fund that follows natural gas, while the signal is on. Costs 0.1% each way.
Checks              costs, luck (the same signal on the wrong winters, p <= 1%), SPY, eras. Winters from 2007 to the one ending in March 2022.
Hidden years        Winters starting 2023 on, once, only on a pass.
Also shown          What gas did after very cold, cold and warm spells.

Weather: NASA POWER, which blends satellite and ground readings. Prices: Tiingo, never saved.
"""
import os
import time

import numpy as np
import pandas as pd

from . import timing as T
from .attention import patient
from .insiders import publish

CITIES = {"Chicago": (41.85, -87.65), "Detroit": (42.33, -83.05), "New York": (40.71, -74.0), "Boston": (42.36, -71.06), "Philadelphia": (39.95, -75.17), "Pittsburgh": (40.44, -80.0),
          "Cleveland": (41.5, -81.69), "Minneapolis": (44.98, -93.27), "Milwaukee": (43.04, -87.91), "Indianapolis": (39.77, -86.16), "St Louis": (38.63, -90.2), "Columbus": (39.96, -83.0)}
FIRST, LAST, HALF, LATE = (11, 1), (3, 31), 0.5, 3


def cold(heat, span=14, least=4):
    """How unusual the last `span` days were for the time of year, in standard deviations, from earlier years only."""
    total = heat.rolling(span).sum()
    t = pd.DataFrame({"v": total, "y": total.index.year, "d": total.index.strftime("%m-%d")})
    t = t[t.d != "02-29"].pivot(index="d", columns="y", values="v")
    out = {}
    for y in t.columns:
        past = t.loc[:, t.columns < y].dropna(axis=1, how="all")
        if past.shape[1] >= least:
            z = (t[y] - past.mean(axis=1)) / past.std(axis=1)
            out |= {pd.Timestamp(f"{y}-{d}"): v for d, v in z.dropna().items()}
    return pd.Series(out).sort_index()


def main():
    last = pd.Timestamp.now(tz="UTC").tz_localize(None).normalize()
    temps = {}
    for c, (lat, lon) in CITIES.items():
        got = patient(f"https://power.larc.nasa.gov/api/temporal/daily/point?parameters=T2M&community=RE&longitude={lon}&latitude={lat}&start=20010101&end={last:%Y%m%d}&format=JSON")
        temps[c] = {pd.Timestamp(d): v for d, v in got["properties"]["parameter"]["T2M"].items() if v > -900}
        time.sleep(1)
    heat = (18.3 - pd.DataFrame(temps).sort_index()).clip(lower=0).mean(axis=1)
    z = cold(heat)
    z.index += pd.Timedelta(days=LATE)
    print("weather from", heat.index[0].date(), "to", heat.index[-1].date(), "| cold on", round(float((z > HALF).mean()), 2), "of days")
    key = os.environ["TIINGO_KEY"].strip()
    ung, spy = T.tiingo("ung", key), T.tiingo("spy", key)
    bands = {"Very cold": (1.5, np.inf), "Cold": (HALF, 1.5), "Warm": (-np.inf, -HALF)}
    publish("gas", "Cold weather and natural gas", list(bands), "What natural gas did over the next two weeks, compared with a usual winter",
            lambda opened: {**T.judge(z > HALF, ung, spy, FIRST, LAST, opened), "levels": T.after(z, ung, FIRST, LAST, bands)})


if __name__ == "__main__":
    main()
