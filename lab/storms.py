"""Do solar storms put investors in a bad mood?

Written down on 23 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Why it might work   Solar storms shake the Earth's magnetic field, and some doctors link that to low mood a few days later. A study by the Atlanta
                    Fed (Krivelyova and Robotti, 2003) found stocks did worse in the week after storms, small companies most.
Why it might not    It sounds like a coincidence, and probably is.
Signal              A storm: the daily Ap index, which measures how disturbed the field is, reaches 30.
Trade               Hold IWM, a fund of 2,000 smaller companies. Sell at the first close after a storm day and stay out until 7 days have passed
                    without one. Costs 0.1% each way.
Checks              costs, luck (all storms moved together to other dates, p <= 1%), SPY, eras. 2003 to 2022.
Hidden years        2023 on, opened once and only on a pass: p <= 5% and the SPY rule again.
Also shown          What IWM did in the week after weak, real and severe storms.

Storms: GFZ Potsdam, Kp and Ap index (CC BY 4.0). Prices: Tiingo, never saved.
"""
import os
import urllib.request

import pandas as pd

from . import clock as C, timing as T
from .hub import WHO
from .insiders import publish

START, STORM, OUT = "2003-01-02", 30, 7


def field():
    """Daily Ap by date."""
    with urllib.request.urlopen(urllib.request.Request("https://kp.gfz.de/app/files/Kp_ap_Ap_SN_F107_since_1932.txt", headers=WHO), timeout=120) as r:
        rows = [x.split() for x in r.read().decode().splitlines() if x and x[0] != "#"]
    return pd.Series({pd.Timestamp(int(x[0]), int(x[1]), int(x[2])): int(x[23]) for x in rows if int(x[23]) >= 0})


def out(storm, days, span=OUT):
    """1 on days whose return is missed: those after a close with a storm in the 7 days before it. storm: True and False by calendar day."""
    recent = storm.astype(float).rolling(span).max().shift(1)                                  # the 7 days up to yesterday
    return recent.reindex(days).fillna(0).shift(1).fillna(0)


def main():
    key, ap = os.environ["TIINGO_KEY"].strip(), field()
    iwm, spy = T.tiingo("iwm", key, "2002-01-01").to_frame("iwm"), T.tiingo("spy", key, "2002-01-01")
    calm = (1 - out(ap >= STORM, iwm.index)).to_frame("iwm")
    print("Ap from", ap.index[0].date(), "to", ap.index[-1].date(), "| storm days since 2003:", int((ap["2003":"2022"] >= STORM).sum()), "| in the market", round(float(calm["2003":"2022"].mean().iloc[0]), 2))
    seen = {k: C.seen(out(q, iwm.index).to_frame("iwm"), iwm, START) for k, q in (("weak", (ap >= 20) & (ap < 30)), ("real", (ap >= 30) & (ap < 50)), ("severe", ap >= 50))}
    publish("storms", "Solar storms and gloomy investors", ["Weak storms", "Real storms", "Severe storms"], "What small companies did in the week after, compared with usual",
            lambda o: {**C.judge(calm, iwm, spy, START, None, o), "unit": "spells", "levels": seen})


if __name__ == "__main__":
    main()
