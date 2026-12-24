"""Prediction markets: poll averages move less than people think.

Written down on 24 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Question            "Will the president's approval average be between 47.1 and 47.5 on Friday?" About RealClearPolitics' and FiveThirtyEight's averages, every week from 2021, half a dozen
                    ranges to choose from. It makes no difference here who is president.
Research            Most week-to-week movement in polls is noise, and it mostly cancels out in an average. People given a list of ranges spread their chances too evenly over it
                    (Sonnemann and others, PNAS 2013, who found it in prediction markets too). So the ranges near the last value may be too cheap and the far ones too dear.
Why it might not    Bettors can look up which polls are about to drop out of the average, and that is mostly simple arithmetic.
Data                None from outside: the range that won last time says where the average stood.
Last value          The middle of the range that won the newest earlier question of the same average, at most 9 days older than this one. If an open-ended range won, there is no bet.
Chances             The week-to-week changes known so far in the last 52 weeks, both averages together, at least 20 of them, changes of more than 3 points left out (a new president).
                    Added to the last value, with some smoothing.
Bet                 At 17:00 UTC on the day after the earlier question ended, when the new one has just opened. One a week and average, 8 cents too cheap after fees, limit leaving 5, filled
                    within a day.
Everything else     Prices, fees, checks and hidden months as in bets.py.
"""
import re

import numpy as np
import pandas as pd

from . import bets as B
from .heat import when


def span(text):
    """Lowest and highest value of a range, in tenths of a point."""
    n = [float(x) for x in re.findall(r"\d+(?:\.\d+)?", text)]
    if re.search("below|lower|less", text):
        return -np.inf, n[0]
    if re.search("above|higher|more", text):
        return n[0], np.inf
    return (n[0], n[1]) if len(n) == 2 else (np.nan, np.nan)


def history(m):
    """Per question with a closed range as its answer: average, day, value, when it ended."""
    w = m[(m.result == "yes") & np.isfinite(m.low) & np.isfinite(m.high)]
    w = w.assign(value=(w.low + w.high) / 2).drop_duplicates("event")
    return w.set_index("event")[["source", "day", "value", "closed"]].sort_values("day")


def table(m):
    h = history(m)
    ch = []
    for _, g in h.groupby("source"):
        c = g.value.diff()[(g.day.diff().dt.days <= 9) & (g.value.diff().abs() <= 3)]
        ch.append(pd.Series(c.to_numpy(), g.closed[c.index]))
    ch = pd.concat(ch).sort_index()
    rows = []
    for (source, day), q in m.groupby(["source", "day"]):
        before = h[(h.source == source) & (h.day < day) & (h.day >= day - pd.Timedelta(days=9))]
        if before.empty:
            continue
        last = before.iloc[-1]
        at = last.closed.normalize() + pd.Timedelta(days=1, hours=17) if last.closed.hour >= 6 else last.closed.normalize() + pd.Timedelta(hours=17)      # 4 am UTC still belongs to the evening before
        e = B.past_errors(ch, at, 364, 20)
        if e is None:
            continue
        x, s = last.value + e, max(.3 * e.std(), .05)
        rows += [{"ticker": t, "event": ev, "at": at, "chance": float(np.mean(B.bell((hi + .05 - x) / s) - B.bell((lo - .05 - x) / s)))} for t, ev, lo, hi in zip(q.ticker, q.event, q.low, q.high)]
    return pd.DataFrame(rows)


def main():
    c = B.prepare()
    m = c.execute(f"SELECT ticker, event_ticker AS event, series, yes_sub_title AS sub, result, close_time AS closed FROM '{B.MARKETS}' WHERE series IN ('APRPOTUS', 'KXAPRPOTUS', '538APPROVE', 'KX538APPROVE')").df()
    m["source"], m["day"] = m.series.str.replace("KX", ""), m.ticker.map(when)
    m[["low", "high"]] = [span(x) for x in m["sub"]]
    m = m.dropna(subset=["day", "low", "high"])
    h = history(m)
    h = h[h.day < "2025-07-01"]
    print("CHECK weeks with a known value:", h.source.value_counts().to_dict(), "typical change", round(float(h[h.source == "APRPOTUS"].value.diff().abs().median()), 2))
    B.run("polls", "Poll averages barely move", B.fill(c, B.choose(c, table(m).dropna()), 24), {"Bet on a range": lambda x: x.side == "yes", "Bet against a range": lambda x: x.side == "no"})


if __name__ == "__main__":
    main()
