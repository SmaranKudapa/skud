"""Is it safer to hold stocks only while the fear gauge says trouble is far away?

Written down on 23 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Why it might work   The VIX is the price of insurance against falls over the next month, and the VIX3M over the next three. Normally the longer one costs
                    more. When it flips, people are paying up for protection right now.
Why it might not    By then much of the fall may have happened, and the best days often come in the middle of a panic.
Signal              The VIX closes below the VIX3M.
Trade               Decided at the close, done at the next one. Hold SPY; otherwise short government bills. Costs 0.1% each way.
Checks              costs, luck (the same in and out at other times, p <= 1%), SPY, eras. October 2009 to 2022.
Hidden years        2023 on, opened once and only on a pass: p <= 1% and the SPY rule again.
Also shown          What SPY did in calm spells and in frightened ones, compared with usual.

VIX: Cboe. Prices: Tiingo, never saved. Bill rates: US Treasury.
"""
import io
import os
import urllib.request

import pandas as pd

from skud import bills

from . import clock as C, timing as T
from .hub import WHO
from .insiders import publish

START, LATE = "2009-10-01", .01


def gauge(name):
    with urllib.request.urlopen(urllib.request.Request(f"https://cdn.cboe.com/api/global/us_indices/daily_prices/{name}_History.csv", headers=WHO), timeout=60) as r:
        d = pd.read_csv(io.BytesIO(r.read()))
    return pd.Series(d.CLOSE.to_numpy(float), pd.to_datetime(d.DATE)).sort_index()


def main():
    spy, rates = T.tiingo("spy", os.environ["TIINGO_KEY"].strip(), "2009-01-01"), bills.rates()
    v = pd.concat({"near": gauge("VIX"), "far": gauge("VIX3M")}, axis=1).dropna()
    pos, close = pd.DataFrame({"spy": T.position(v.near < v.far, spy.index)}, spy.index), spy.to_frame("spy")
    pos[pos.index < v.index[0]] = 0
    print("calm on", round(float((v.near < v.far)[:"2022"].mean()), 3), "of days")
    publish("curve", "Stepping aside when fear spikes", ["Frightened", "Calm"], "What SPY did in each spell, compared with usual",
            lambda o: {**C.judge(pos, close, spy, START, None, o, cash=rates, late=LATE), "unit": "spells", "levels": {"fear": C.seen(1 - pos, close, START), "calm": C.seen(pos, close, START)}})


if __name__ == "__main__":
    main()
