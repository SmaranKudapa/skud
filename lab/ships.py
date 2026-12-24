"""Prediction markets: ships through the narrow places.

Written down on 24 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Question            "Will more than 280 ships pass the Suez Canal this week, according to the IMF?" Eight passages, among them Suez, Panama, Hormuz and Bab el-Mandeb.
Research            PortWatch counts ships by satellite and publishes on Tuesdays, up to the Sunday before (IMF and University of Oxford). Traffic is slow: this week looks much like the last
                    ones. The questions are about places in the news, and people react too strongly to vivid news (Tversky and Kahneman, 1973).
Why it might not    A real blockade is news too, and then the past says nothing.
Data                PortWatch's daily counts. Old days are sometimes counted again, and only today's version can be had. The check against past answers shows how much that matters.
Forecast            This week = a + b x (last week) + c x (average of the last four), fitted for each passage on the 104 weeks before.
Chances             The errors of the same line in the last 26 weeks, in shares of the forecast, with some smoothing.
Bet                 On Wednesday at 17:00 UTC of the week in question, a day after last week's count came out. One a week and passage, 8 cents too cheap after fees, limit leaving 5, filled within a day.
Months              All of them are used, since there are too few to hide any. Passing would only earn it a place among the live paper bets.
Everything else     Fees and checks as in bets.py. Private as in later.py.
"""
import json
import re

import numpy as np
import pandas as pd

from . import bets as B, heat, later

URL = "https://services9.arcgis.com/weJ1QsnbMYJlCHdG/arcgis/rest/services/Daily_Chokepoints_Data/FeatureServer/0/query?where=portname%3D%27{}%27&outFields=date,portname,n_total&orderByFields=date&resultOffset={}&resultRecordCount=1000&f=json"
PLACES = {"KXSUEZWEEKLY": "Suez Canal", "KXHORMUZWEEKLY": "Strait of Hormuz", "KXPANAMAWEEKLY": "Panama Canal", "KXBABELMANDEBWEEKLY": "Bab el-Mandeb Strait", "KXMALACCAWEEKLY": "Malacca Strait",
          "KXGOODHOPEWEEKLY": "Cape of Good Hope", "KXBOSPORUSWEEKLY": "Bosporus Strait", "KXTAIWANSTRAITWEEKLY": "Taiwan Strait"}


def counts(place):
    out = []
    while True:
        got = json.loads(heat.get(URL.format(place.replace(" ", "%20"), len(out)))).get("features", [])
        out += [g["attributes"] for g in got]
        if len(got) < 1000:
            break
    if not out:
        return pd.Series(dtype=float)
    d = pd.DataFrame(out)
    day = pd.to_datetime(d.date, unit="ms") if d.date.dtype.kind in "iuf" else pd.to_datetime(d.date)
    return pd.Series(d.n_total.to_numpy(float), day.dt.normalize()).groupby(level=0).last()


def weekly(s):
    """Totals by the Sunday the week ends on, whole weeks only."""
    g = s.groupby(s.index.to_period("W-SUN").end_time.normalize())
    return g.sum()[g.count() == 7]


def forecast(w, sunday, weeks=104, recent=26):
    """(this week, possible errors as shares), from weeks up to the one before."""
    w = w[w.index < sunday].tail(weeks + 5)
    if len(w) < 60 or w.index[-1] != sunday - pd.Timedelta(days=7):
        return None
    x = np.column_stack([np.ones(len(w)), w, w.rolling(4).mean()])[3:]
    k = np.linalg.lstsq(x[:-1], w.to_numpy()[4:], rcond=None)[0]
    fit, now = x[:-1] @ k, float(x[-1] @ k)
    return now, ((w.to_numpy()[4:] - fit) / np.maximum(fit, 1))[-recent:]


def chance(now, share, line):
    x = now * (1 + share)
    return float(B.bell((x - line - .5) / max(.3 * x.std(), .5)).mean())


def main():
    w = {s: weekly(counts(p)) for s, p in PLACES.items()}
    print("CHECK weeks counted:", {PLACES[s]: len(v) for s, v in w.items()})

    def table(ms):
        rows, agree = [], []
        for m in ms:
            s, day = m["ticker"].split("-")[0], heat.when(m["ticker"])
            line = re.search(r"is above ([\d.,]+) from", m.get("rules_primary", ""))
            if pd.isna(day) or not line or day.dayofweek != 6:
                continue
            line = float(line[1].replace(",", ""))
            if day in w[s].index:
                agree.append((w[s][day] > line) == (m["result"] == "yes"))
            f = forecast(w[s], day)
            if f:
                rows.append({"ticker": m["ticker"], "event": m["event_ticker"], "at": (day - pd.Timedelta(days=4) + pd.Timedelta(hours=17)).tz_localize("UTC"), "chance": chance(*f, line)})
        print("CHECK our counts agree with how questions were settled:", round(float(np.mean(agree)), 4), len(agree), "answers,", len({r["event"] for r in rows}), "weeks and passages")
        return pd.DataFrame(rows)
    later.young("ships", "Ships through the narrow places", list(PLACES), table, {"Strait of Hormuz": lambda x: x.ticker.str.startswith("KXHORMUZ"), "The other seven": lambda x: ~x.ticker.str.startswith("KXHORMUZ")},
                hours_open=24, days=14)


if __name__ == "__main__":
    main()
