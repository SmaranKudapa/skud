"""Prediction markets: how much rain by the end of the month.

Written down on 24 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Question            "Will Seattle get more than 4 inches of rain in October?" Asked every month for up to thirty cities.
Research            Half way through the month the answer is what has fallen plus what will still fall. Beyond a week or so nothing predicts rain better than what usually falls at that time of year.
                    People stretch the recent weather into the future instead (Kahneman and Tversky, 1973: predictions are not pulled back enough towards the average).
Why it might be missed   It takes two sources put together: this month's daily reports, and decades of old ones. Gas prices (pump.py) taught us that whatever stands on one page is already in the price.
Why it might not    The five or six days after the decision can be forecast, and that is left out here. The crowd sees it.
Data                The weather service's daily climate reports since 2001. A trace counts as nothing. (First meant to come from Iowa State's archive, one year at a time, which took over three hours
                    and was stopped before any result. The same reports now come from the Regional Climate Centers in one piece. Nothing else changed.)
Chances             On the 15th, with reports up to the 14th: this month's total so far plus what fell from the 15th to the end of the month in each earlier year since 2001, and in the same stretch
                    a week earlier and a week later. At least 45 such stretches. How many end above the line, with a little smoothing.
Bet                 On the 15th at 17:00 UTC, one per city and month, 8 cents too cheap after fees, limit leaving 5, filled within a day.
Months              February to November 2026. December is left out: lines already passed are settled early and the rest are not, which would flatter the result. All months are used, since there
                    are too few to hide any. Passing would only earn it a place among the live paper bets.
Everything else     Fees and checks as in bets.py. Private as in later.py.
"""
import json
import re
from urllib.parse import quote

import numpy as np
import pandas as pd

from . import bets as B, club, heat, later

DAY = pd.Timedelta(days=1)


def reports(station, first=2001, last=2026):
    """The same stations' daily rain from the Regional Climate Centers, all years in one go."""
    q = json.dumps({"sid": station, "sdate": f"{first}-01-01", "edate": f"{last}-12-31", "elems": [{"name": "pcpn"}]})
    d = pd.DataFrame(json.loads(heat.get("https://data.rcc-acis.org/StnData?params=" + quote(q))).get("data", []), columns=["day", "rain"])
    return pd.Series(pd.to_numeric(d.rain.replace("T", 0), errors="coerce").to_numpy(float), pd.to_datetime(d.day)).sort_index()


def totals(r, month):
    """This month's possible totals as seen on the 15th, or None. month: its first day."""
    known = r.reindex(pd.date_range(month, periods=14))
    if known.isna().any():
        return None
    out, length = [], month.days_in_month - 14
    for y in range(r.index[0].year, month.year):
        for shift in (-7, 0, 7):
            x = r.reindex(pd.date_range(pd.Timestamp(y, month.month, 15) + shift * DAY, periods=length))
            if x.notna().all():
                out.append(x.sum())
    return known.sum() + np.array(out) if len(out) >= 45 else None


def chance(t, line):
    return float(B.bell((t - line) / .1).mean())


def month_of(ticker):
    m = re.match(r"^KXRAIN[A-Z]{2,5}M-(\d{2}[A-Z]{3})-", ticker)
    return pd.to_datetime(m[1], format="%y%b") if m else pd.NaT


def main():
    series = [x["ticker"] for x in json.loads(heat.get(f"{club.API}/series"))["series"] if re.match(r"KXRAIN[A-Z]{2,5}M$", x["ticker"])]
    at = lambda m: (month_of(m["ticker"]) + pd.Timedelta(days=14, hours=17)).tz_localize("UTC")

    def table(ms):
        kept, rows, agree = {}, [], []
        for m in ms:
            st, month = club.place(m) or ("NYC" if "Central Park" in m["rules_primary"] else None), month_of(m["ticker"])
            if not st or not m.get("floor_strike"):
                continue
            if st not in kept:
                try:
                    kept[st] = reports("K" + {"DJT": "PBI"}.get(st, st))
                except Exception as e:
                    print(st, type(e).__name__)
                    kept[st] = None
            if kept[st] is None or not len(kept[st]):
                continue
            line, whole = float(m["floor_strike"]), kept[st].reindex(pd.date_range(month, periods=month.days_in_month))
            if whole.notna().all():
                agree.append((round(whole.sum(), 2) > line) == (m["result"] == "yes"))
            t = totals(kept[st], month)
            if t is not None:
                rows.append({"ticker": m["ticker"], "event": m["event_ticker"], "at": at(m), "chance": chance(t, line)})
        print("CHECK our reports agree with how questions were settled:", round(float(np.mean(agree)), 4), len(agree), "answers,", len({r["event"] for r in rows}), "city months")
        return pd.DataFrame(rows)
    later.young("wet_month", "How much rain by the end of the month", series, table, {"Bet on more": lambda x: x.side == "yes", "Bet on less": lambda x: x.side == "no"}, hours_open=24,
                keep=lambda m: month_of(m["ticker"]) < pd.Timestamp("2026-12-01"), window=lambda m: (at(m) - 2 * DAY, at(m) + DAY))


if __name__ == "__main__":
    main()
