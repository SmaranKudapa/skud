"""Clouds over America's oil tanks.

Written down on 25 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

It worked for       Hao and Wang, "Cloud cover and expected oil returns", Humanities and Social Sciences Communications, 2023. Satellites measure how full oil tanks are from the shadows inside them. When clouds hide the tanks,
                    traders know less. From 2014 to 2021, a cloudy week over eight storage areas was followed by a worse week for oil (t = -2.6, and it held out of sample).
Why it might not    A small effect in one study, clouds also mean weather, and by now there are radar satellites that see through clouds.
Clouds              NASA's daily share of daytime sky covered (POWER, CLOUD_AMT_DAY), averaged over eight big storage areas chosen here, since the paper's list of tanks isn't public: Cushing, Midland, Houston, Beaumont, Corpus
                    Christi, St. James, Patoka and Wichita Falls. Weeks run from Friday to Thursday.
Signal              The week was less cloudy than the middle one of the 52 weeks before.
Trade               Hold USO, a fund that follows oil, from Friday's close to the next Friday's, while the signal is on. In between, government bills. Costs 0.1% each way.
Live                NASA's numbers come weeks late, but the sky can be seen by anybody the same day, so the airports' reports would stand in. That still has to be shown if this passes.
Checks              costs, luck (the whole pattern moved to other dates, p at the bar of ranked.py), SPY, eras. 2014, when the study begins, to 2022.
Hidden years        2023 on, opened once and only on a pass: the same luck bar and the SPY rule again.
Also shown          The weeks after cloudy ones.

Prices: Tiingo, never saved.
"""
import os
import time

import numpy as np
import pandas as pd

from skud import bills

from . import clock as C, ranked, timing as T
from .attention import patient
from .insiders import publish

TANKS = {"Cushing": (35.95, -96.75), "Midland": (31.95, -102.1), "Houston": (29.75, -95.1), "Beaumont": (30.0, -94.0), "Corpus Christi": (27.85, -97.45), "St. James": (30.0, -90.85), "Patoka": (38.75, -89.1),
         "Wichita Falls": (33.9, -98.5)}
START = "2014-01-01"


def weeks(sky):
    """Average cloudiness by the Thursday each week ends on, whole weeks only."""
    g = sky.groupby(sky.index.to_period("W-THU").end_time.normalize())
    return g.mean()[g.count() == 7]


def holding(week, days):
    """1 on the days whose gain is earned after a clear week, and after a cloudy one: from the day after Friday's close to the next Friday."""
    usual = week.shift(1).rolling(52, min_periods=52).median()
    clear = (week < usual).astype(float).where(usual.notna())
    friday = days.to_series().dt.to_period("W-FRI").dt.end_time.dt.normalize()                 # the Friday that ends the stretch in which each day falls
    was = (friday - pd.Timedelta(days=8)).map(clear)                                            # the Thursday before the Friday on which it was bought
    return pd.DataFrame({"clear": (was == 1).astype(float), "cloudy": (was == 0).astype(float)}, days)


def main():
    last, sky = pd.Timestamp.now(tz="UTC").tz_localize(None).normalize(), {}
    for n, (lat, lon) in TANKS.items():
        got = patient(f"https://power.larc.nasa.gov/api/temporal/daily/point?parameters=CLOUD_AMT_DAY&community=RE&longitude={lon}&latitude={lat}&start=20121001&end={last:%Y%m%d}&format=JSON")
        sky[n] = {pd.Timestamp(d): v for d, v in got["properties"]["parameter"]["CLOUD_AMT_DAY"].items() if v > -900}
        time.sleep(1)
    w = weeks(pd.DataFrame(sky).sort_index().dropna().mean(axis=1))
    key = os.environ["TIINGO_KEY"].strip()
    uso, spy = T.tiingo("uso", key, "2012-01-01").to_frame("uso"), T.tiingo("spy", key, "2012-01-01")
    h, need = holding(w, uso.index), ranked.bar("clouds")
    print("CHECK weeks", len(w), "| newest", w.index[-1].date(), "| clear", round(float(h.clear.mean()), 2))
    as_uso = lambda k: h[[k]].set_axis(["uso"], axis=1)

    def run(opened):
        r = C.judge(as_uso("clear"), uso, spy, START, None, opened, cash=bills.rates(), late=need)
        r["checks"][1] |= {"need": need, "ok": bool(r["checks"][1]["got"] <= need)}
        return {**r, "unit": "spells", "levels": {k: C.seen(as_uso(k), uso, START) for k in ("clear", "cloudy")}}
    publish("clouds", "Clouds over the oil tanks", ["After a clear week", "After a cloudy week"], "What oil did, compared with usual", run)


if __name__ == "__main__":
    main()
