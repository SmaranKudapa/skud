"""Prediction markets: gas prices keep going the way they were going.

Written down on 24 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Question            "Will the average price of regular gas in Ohio be above $3.4150 tomorrow, according to AAA?" Asked every day for the states and the country.
Research            Our own count over 2,458 state days: the change from one day to the next has a correlation of 0.62 with the change before it (0.77 for the country), and points the same way
                    86% of the time. Known causes: stations pass on wholesale prices over days and weeks (Chesnes, FTC, 2010), and the average itself takes in some stations a day or two late
                    (OPIS method note, 2026). People, on the other hand, expect no change on average (Anderson, Kellogg and Sallee, NBER, 2011).
Careful             That count was made on all days, the hidden ones below included. It says prices of gas are predictable, not that bets on them pay.
Why it might not    AAA's page shows today, yesterday and a week ago side by side. Anybody can see the direction.
Data                The answers to earlier questions, as Kalshi records them. AAA puts out the new number at about 3 am, so today's is known when betting on tomorrow's.
Forecast            Change tomorrow = a + b x (change today) + c x (change yesterday), fitted every day on all states together, on every day up to today. At least 200 cases.
Chances             The errors of that line over the last 45 days: the state's own if there are 25 or more (some states have sudden jumps), otherwise all states'. A little smoothing.
Bet                 At 15:00 UTC the day before, one per state and day, 8 cents too cheap after fees, limit leaving 5, filled within six hours as in bets.py.
Months              Research: until 31 October 2026. Hidden: 1 to 14 November, when these questions were replaced by others. Checks as in bets.py. Many states move together, which the
                    luck check allows for by counting days, not bets.
Private             As in later.py: fetched for the test, kept nowhere, only totals shown.
"""
import json

import numpy as np
import pandas as pd

from skud import bills

from . import bets as B, club, heat, later
from .insiders import publish

FIRST, SPLIT, END, DAY = pd.Timestamp("2026-08-24", tz="UTC"), pd.Timestamp("2026-11-01", tz="UTC"), pd.Timestamp("2026-11-15", tz="UTC"), pd.Timedelta(days=1)


def values(ms):
    """{state: price by day}, from how the questions were settled."""
    rows = [(m["ticker"].split("-")[0], heat.when(m["ticker"]), pd.to_numeric(str(m.get("expiration_value")).replace("$", "").replace(",", ""), errors="coerce")) for m in ms]
    d = pd.DataFrame(rows, columns=["state", "day", "price"]).dropna()
    return d[d.price > 1].drop_duplicates(["state", "day"]).pivot(index="day", columns="state", values="price").asfreq("D")


def forecasts(v, days=45, own=25, least=200):
    """{(state, tomorrow): (forecast, errors)}, each made with prices up to today only."""
    d = v.diff()
    long = pd.DataFrame({"next": d.stack(), "now": d.shift(1).stack(), "before": d.shift(2).stack()}).dropna()
    when, states = long.index.get_level_values(0), long.index.get_level_values(1)
    out = {}
    for today in v.index:
        past = when <= today
        if past.sum() < least:
            continue
        x = np.column_stack([np.ones(past.sum()), long.now[past], long.before[past]])
        k = np.linalg.lstsq(x, long.next[past].to_numpy(), rcond=None)[0]
        err = pd.DataFrame({"s": states[past], "day": when[past], "e": long.next[past].to_numpy() - x @ k})
        err = err[err.day > today - days * DAY]
        for s in v.columns:
            a, b, p = d.at[today, s], d[s].get(today - DAY, np.nan), v.at[today, s]
            if np.isfinite(a) and np.isfinite(b):
                mine = err.e[err.s == s].to_numpy()
                out[s, today + DAY] = (p + k[0] + k[1] * a + k[2] * b, mine if len(mine) >= own else err.e.to_numpy())
    return out


def chance(guess, errors, line):
    h = max(.2 * errors.std(), 1e-4)
    return float(B.bell((guess + errors - line) / h).mean())


def main():
    series = [x["ticker"] for x in json.loads(heat.get(f"{club.API}/series"))["series"] if x["ticker"].startswith("KXAAAGASD")]
    series = [s for s in series if len(s) in (9, 11)]
    at = lambda m: (heat.when(m["ticker"]) - DAY + pd.Timedelta(hours=15)).tz_localize("UTC")
    a, b, ms = later.fetch(series, lambda m: heat.when(m["ticker"]) < pd.Timestamp("2026-11-15"), window=lambda m: (at(m) - pd.Timedelta(hours=4), at(m) + pd.Timedelta(hours=6)), start=FIRST)
    v = values(ms)
    line = lambda m: float(m["floor_strike"])
    ms = [m for m in ms if m.get("floor_strike") is not None and m.get("strike_type") == "greater"]
    agree = [(v.at[heat.when(m["ticker"]), m["ticker"].split("-")[0]] > line(m)) == (m["result"] == "yes") for m in ms if m["ticker"].split("-")[0] in v and heat.when(m["ticker"]) < pd.Timestamp("2026-11-01")]
    print("CHECK recorded prices agree with how questions were settled:", round(float(np.mean(agree)), 4), len(agree), "answers,", v.shape[1], "states")
    f = forecasts(v)
    rows = [{"ticker": m["ticker"], "event": m["event_ticker"], "at": at(m), "chance": chance(*f[k], line(m))} for m in ms if (k := (m["ticker"].split("-")[0], heat.when(m["ticker"]))) in f]
    was, c = (B.MARKETS, B.HOURS), B.db()
    B.MARKETS, B.HOURS = a, b
    try:
        d = B.fill(c, B.choose(c, pd.DataFrame(rows)))
    finally:
        B.MARKETS, B.HOURS = was
    d["moving"] = [abs(f[t.split("-")[0], heat.when(t)][0] - v.at[heat.when(t) - DAY, t.split("-")[0]]) for t in d.ticker]
    rates, need, early = bills.rates(), B.bar(B.tried("pump")), d[d["at"] < SPLIT]
    groups = {"Prices nearly still": early.moving < .005, "Moving half a cent to 2 cents": early.moving.between(.005, .02, inclusive="left"), "Moving 2 cents or more": early.moving >= .02}

    def test(opened):
        res = {**B.judge(early, rates, need=need), "kind": "bets", "unit": "bets", "from": str(early["at"].min())[:10], "levels": {str(k): B.level(early[g]) for k, g in enumerate(groups.values())}, "sealed": opened, "line": []}
        if all(k["ok"] for k in res["checks"]) and opened is None:
            r = B.judge(d[d["at"] >= SPLIT], rates, 1, need=need)
            res["sealed"] = {**{k: x for k, x in r.items() if k != "line"}, "ok": bool(r["checks"][1]["ok"] and r["checks"][2]["ok"])}
        return res
    publish("pump", "Gas prices keep their direction", list(groups), "Average gain on a question that pays $1, after fees", test)


if __name__ == "__main__":
    main()
