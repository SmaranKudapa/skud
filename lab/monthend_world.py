"""The end of the month in five places at once, on months that haven't happened yet. Paper only, nothing is ever bought.

Written down on 31 December 2026, before the first of these months began. Nothing below may be changed after that.

Why         America alone (monthend_live.py) can't decide much: its 60 trades take about seven years and find a gain of 0.27% a trade 1 time in 5. The same rule was ahead in Japan and Europe (farshares.py) and in Australia and Switzerland (farmore.py), so all
            five are counted together. A month's five results move together (0.5 to 0.9 alike), so five places are worth about two, not five.
Rule        That of monthend.py, unchanged, in each place against its own government bonds: at the sixth-last close of a month the two are 2% or more apart since the month began. Buy the one that did worse at the next close, sell at the month's last close.
Places      America: SPY and TLT, the same trades as in monthend_live.py, so the two trials are not two proofs. Japan and Europe as in farshares.py, Australia with its neighbours and Switzerland as in farmore.py: a region's shares in local money and a ten-year bond worked
            out from yields. All five take part whatever their past showed. That was fixed in farmore.py before the past of the last two was read.
Counted     For each trade: what it made, less what the same thing made in four days on average over the 250 trading days before the decision ("ahead", before costs). One number a month: the average over that month's trades. A month without any is skipped.
Costs       Shown beside it, and not a part of the question whether the push is there. America 0.10% a trade. Abroad 0.20%, an estimate: 0.08% each way for a fund that hedges the currency, 0.01% for five days of its fee, 0.03% for the hedge. For several of these bonds there is no such
            fund in America. "after" is the average with costs taken off. Below zero means: true perhaps, but no use.
Late data   Ken French's library comes one to two months late, the Swiss yields one. A month is counted when all five have it whole. A place still missing seven months after a month began is left out of that month, and that is written down. A month once counted is never counted again,
            so later corrections of the data change nothing.
Verdict     Read once, after 60 months with a trade (five years): average above nothing with at most 5% luck: "still there". Otherwise: "gone". Earlier only by the doubter's money: he thinks each month's average is nothing. His opponent's money grows by 1 + s x number (in %),
            the average of s = 0.15, 0.25 and 0.35, numbers beyond 2.5% cut to that. It reaches 50 times the start at most 2 times in 100 if he is right, however often one looks (Ville). Then too: "still there".
Also shown  "smaller": such a bet against somebody who thinks it is still 0.44%, as in Japan and Europe up to 2022, with stakes of 0.05, 0.1 and 0.15 and a cut at 6%, because big gains are what hurts here. At 50 it says that the push has shrunk, not that it is gone. "other": what the side that was NOT bought made on the same days. If that is as much, it is the end of the
            month that pays and not who fell behind.
Power       Simulated beforehand on the known months of 1999 to 2022 in blocks of six, their average replaced. First figure: all these years, second: the calmer ones from 2010 on.
            At 0.27% a trade (Japan and Europe since 2023): found by the final reading 39 to 54 times in 100. For 80 it needs 113 to 178 months. At 0.15%: 16 to 21 times, and 80 would take over 30 years. At 0.44%: 79 to 91 times, for 80 it needs 42 to 62 months.
            Nothing there: 3 times in 100. America alone needs 512 trades, 57 years, for the same 80 at 0.27%. So this is about four times as fast, and still slow. "gone" after 60 months can be a small push that was missed.

python -m lab.monthend_world     once a month, any day. Safe to run as often as you like. Needs the Tiingo key for America
"""
import json
import os

import numpy as np
import pandas as pd

from skud import checks
from skud.store import ROOT, now

from . import farmore as F, farshares as A, monthend as M, timing as T

BEGIN, FULL, SURE, WAIT = pd.Period("2027-01", "M"), 60, 50, 7
STAKES, CUT, BEFORE, SHY = (.15, .25, .35), 2.5, .44, (.05, .1, .15)
COST = {"america": .10, "japan": .20, "europe": .20, "australia": .20, "swiss": .20}
BOOK = ROOT / "site" / "monthend-world.json"


def whole(*series, library=None):
    """The last month that every source has to its end. A day of the next month proves it. Ken French's files come in whole months."""
    last = [s.index[-1].to_period("M") - 1 for s in series]
    if library is not None:
        end = library.index[-1]
        last.append(end.to_period("M") - int(end.day < 25))
    return min(last)


def america():
    key = os.environ["TIINGO_KEY"].strip()
    c = pd.concat({k: T.tiingo(k, key, "2025-06-01") for k in ("spy", "tlt")}, axis=1).dropna()
    return c, whole(c)


def abroad(file, money, y):
    s = A.shares(file)
    return A.pair(s, money, y), whole(money, y, library=s)


def swiss():
    s, y = (F.snb(A.get(F.SNB.format(*k))) for k in (("capchstocki", "D0(GDR)"), ("rendeiduebd", "D0(CHF),D1(10J)")))
    return A.pair(s.pct_change().dropna(), pd.Series(1.0, [pd.Timestamp("1960-01-01")]), y["1998-01-01":]), whole(s, y)


PLACES = {"america": america, "japan": lambda: abroad("Japan_3_Factors_Daily_CSV.zip", A.fred("DEXJPUS"), A.japan()), "europe": lambda: abroad("Europe_3_Factors_Daily_CSV.zip", 1 / A.fred("DEXUSEU"), A.germany()),
          "australia": lambda: abroad("Asia_Pacific_ex_Japan_3_Factors_Daily_CSV.zip", 1 / A.fred("DEXUSAL"), F.rba(A.get(F.RBA + "csv/f2-data.csv"))), "swiss": swiss}


def trade(close, month):
    """One place, one whole month: what was bought and how far ahead it came out, in percent and before costs. None without a trade."""
    at = close.index.to_period("M")
    before, m = close[at < month], close[at == month]
    if len(m) < 15 or len(before) < 251:
        return None
    worse, gap = M.choice(before.iloc[-1], m.iloc[-M.LAST])
    if gap < M.GAP:
        return None
    usual = close[:m.index[-M.LAST]].pct_change().iloc[-250:].mean()
    ahead = 100 * (m.iloc[-1] / m.iloc[-M.LAST + 1] - 1 - 4 * usual)
    return {"bought": "shares" if worse == "spy" else "bonds", "ahead": round(float(ahead[worse]), 3), "other": round(float(ahead["tlt" if worse == "spy" else "spy"]), 3)}


def add(months, places, today):
    """months: those already counted, never touched again. places: {name: (closes, last whole month)} for every source that answered."""
    months, m = list(months), BEGIN + len(months)
    while m < today.to_period("M"):
        here = [k for k in COST if k in places and places[k][1] >= m]
        if len(here) < len(COST) and (today.to_period("M") - m).n < WAIT or not here:
            break
        got = {k: t for k in here if (t := trade(places[k][0], m))}
        row = {"month": str(m), "trades": got, "missing": [k for k in COST if k not in here], "ahead": None}
        if got:
            row |= {"ahead": round(float(np.mean([t["ahead"] for t in got.values()])), 3), "after": round(float(np.mean([t["ahead"] - COST[k] for k, t in got.items()])), 3), "other": round(float(np.mean([t["other"] for t in got.values()])), 3)}
        months.append(row)
        m += 1
    return months


def grown(x, stakes=STAKES, cut=CUT):
    """The most money that betting on x had at any time, from 1. x: one number a month, in percent."""
    y = np.clip(np.asarray(x, float), -cut, cut)
    return max(1.0, float(np.mean([np.cumprod(1 + s * y) for s in stakes], 0).max())) if len(y) else 1.0


def told(months):
    done = [r for r in months if r["ahead"] is not None][:FULL]                                  # what comes after the last reading changes nothing
    a = np.array([r["ahead"] for r in done])
    res = {"at": now(), "months": months, "done": len(done), "needed": FULL, "money": round(grown(a), 2), "smaller": round(grown(BEFORE - a, SHY, 6), 2)}
    if done:
        res |= {k: round(float(np.mean([r[k] for r in done])), 3) for k in ("ahead", "after", "other") if k in done[0]} | {"trades": sum(len(r.get("trades", ())) for r in done)}
    if len(done) == FULL:
        p = float(checks.tail(a.mean() / a.std(ddof=1) * FULL ** .5))
        res |= {"luck": p, "says": "still there" if p <= .05 else "gone"}
    if grown(a) >= SURE:
        res["says"] = "still there"
    return res


def main():
    months, places, today = json.loads(BOOK.read_text(encoding="utf-8"))["months"] if BOOK.exists() else [], {}, pd.Timestamp.now("UTC").tz_localize(None)
    for k, read in PLACES.items():
        try:
            places[k] = read()
            print("CHECK", k, "whole up to", places[k][1])
        except Exception as e:                                                                    # one silent source must not hold up the others. It is waited for
            print(f"::warning::monthend_world: {k} didn't answer: {type(e).__name__} {str(e)[:200]}")
    res = told(add(months, places, today))
    BOOK.write_text(json.dumps(res), encoding="utf-8")
    print("::notice::MONTH ENDS IN FIVE PLACES", json.dumps({k: v for k, v in res.items() if k != "months"}), json.dumps(res["months"][-2:]))
    if len(places) < len(PLACES):
        print("::warning::monthend_world: missing", [k for k in PLACES if k not in places])


if __name__ == "__main__":
    main()
