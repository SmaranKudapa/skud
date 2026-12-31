"""Prediction markets: do the three best ideas still work on months nobody had looked at?

Written down on 24 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Why           Rain, airport passengers and mortgage rates came out 10 to 15 cents a bet ahead, but on fewer than 100 bets each. The archive ends in January 2026. Kalshi
              itself has kept every trade since, and the rules were fixed before anybody here looked at those months.
New months    29 January to 23 December 2026, with exactly the rules of rain.py, airports.py and mortgages.py, and the same way of filling a bet: somebody really paid that
              price after the decision.
Rain          Until 15 July the question was about New York alone, and a trace of rain may count as in rain.py. From 16 July it is asked about many cities at once, and the rules say a
              trace is dry. There the twenty cities of club.py are bet on, one bet per city and day, each with its own history, a trace counted as dry.
Verdict       The old research months and the new months together must pass every check in bets.py, at least 100 bets included. As the old months were why we are looking again,
              the new months ALONE must also be ahead with at most a 5% chance of luck. Only then are the hidden months (July 2025 to January 2026) opened.
Private       Kalshi's data is for members' own trading, not for passing on. It is fetched for the test, kept nowhere, and only totals are shown.
"""
import json
import tempfile
import time
import urllib.error
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from skud import bills

from . import airports, bets as B, club, heat, mortgages, rain
from .insiders import publish

START, END = pd.Timestamp("2026-01-29", tz="UTC"), pd.Timestamp("2026-12-24", tz="UTC")

USED = ("ticker", "created_time", "taker_outcome_side", "yes_price_dollars", "count_fp", "trade_id")


def pages(path, key):
    out, cur = [], ""
    while True:
        d = json.loads(heat.get(f"{club.API}/{path}&limit=1000&cursor={cur}"))
        out, cur = out + d[key], d.get("cursor")
        time.sleep(.2)
        if not cur:
            return out


def hours(trades):
    """The same table as bets.HOURS: per market, hour and side of the buyer, the first and last price of yes in cents and how many."""
    t = pd.DataFrame(trades)
    t = pd.DataFrame({"ticker": t.ticker, "time": pd.to_datetime(t.created_time, utc=True, format="ISO8601"), "side": t.taker_outcome_side,
                      "price": t.yes_price_dollars.astype(float) * 100, "n": t.count_fp.astype(float), "id": t.trade_id}).drop_duplicates("id").sort_values("time")
    t["hour"] = t.time.dt.floor("h")
    return t.groupby(["ticker", "hour", "side"], as_index=False).agg(first=("price", "first"), last=("price", "last"), n=("n", "sum"))


def fetch(series, keep=lambda m: True, days=4, window=None, start=START, end=None):
    """Settled questions since the archive ended, and their trades in the last days before betting ended, or in the window asked for. Written to a folder that is thrown away."""
    ms, end = {}, end or max(END, pd.Timestamp.now(tz="UTC").normalize())                    # up to today, so that newer ideas see newer months
    for s in series:
        for p in ("historical/markets?", "markets?status=settled&"):
            ms |= {m["ticker"]: m for m in pages(f"{p}series_ticker={s}", "markets") if m.get("result") in ("yes", "no") and start <= pd.Timestamp(m["close_time"]) < end + pd.Timedelta(days=1)}
    ms = [m for m in ms.values() if float(m.get("volume_fp") or 0) >= 20 and keep(m)]
    moved = pd.Timestamp(json.loads(heat.get(f"{club.API}/historical/cutoff"))["trades_created_ts"])

    gone = []

    def ask(m):
        a, b = window(m) if window else (pd.Timestamp(m["close_time"]) - pd.Timedelta(days=days), pd.Timestamp(m["close_time"]) + pd.Timedelta(seconds=1))
        where = (["historical/trades"] if a < moved else []) + (["markets/trades"] if b >= moved else [])                # older trades are kept in another place
        try:
            return [t for p in where for t in pages(f"{p}?ticker={m['ticker']}&min_ts={int(a.timestamp())}&max_ts={int(b.timestamp())}", "trades")]
        except urllib.error.HTTPError as e:
            if e.code != 404:
                raise
            gone.append(m["ticker"])                                                          # without trades there is no price, so no bet either
            return []
    with ThreadPoolExecutor(5) as pool:                                                       # at most about 15 questions a second
        trades = [{k: t.get(k) for k in USED} for got in pool.map(ask, ms) for t in got]
    if gone:
        print("CHECK trades that couldn't be found for", len(gone), "of", len(ms), "answers, such as", gone[:3], flush=True)
        if len(gone) > max(3, len(ms) // 100):
            raise ValueError(f"trades missing for {len(gone)} of {len(ms)} answers")
    print(series, len(ms), "answers,", len(trades), "trades", flush=True)
    where = Path(tempfile.mkdtemp())
    d = pd.DataFrame({"ticker": [m["ticker"] for m in ms], "event_ticker": [m["event_ticker"] for m in ms], "series": [m["ticker"].split("-")[0] for m in ms], "title": [m.get("title") or "" for m in ms],
                      "yes_sub_title": [m.get("yes_sub_title") or "" for m in ms], "result": [m["result"] for m in ms], "open_time": pd.to_datetime([m["open_time"] for m in ms], utc=True, format="ISO8601"),
                      "close_time": pd.to_datetime([m["close_time"] for m in ms], utc=True, format="ISO8601"), "volume": [float(m["volume_fp"]) for m in ms]})
    d.to_parquet(where / "markets.parquet")
    hours(trades).to_parquet(where / "hours.parquet")
    return where / "markets.parquet", where / "hours.parquet", ms


def bets_of(module, files=None):
    """The bets an experiment makes, from the archive or from other files, without judging or saving anything."""
    got, was = [], (B.run, B.prepare, B.MARKETS, B.HOURS)
    B.run = lambda id, name, d, *a, **k: got.append(d)
    if files:
        B.MARKETS, B.HOURS, B.prepare = files[0], files[1], B.db
    try:
        module.main()
    finally:
        B.run, B.prepare, B.MARKETS, B.HOURS = was
    return got[0]


def verdict(id, name, old, new):
    rates, need = bills.rates(), B.bar(B.tried(id))
    early, hidden, new = old[old["at"] < B.SPLIT], old[old["at"] >= B.SPLIT], new[(new["at"] >= START) & (new["at"] < END)]

    def test(opened):
        alone = B.judge(new, rates, 2, need=need)
        res = B.judge(pd.concat([early, new]), rates, need=need)
        luck, fresh = res["checks"][1], alone["checks"][1]["got"]
        luck["ok"] = bool(luck["ok"] and fresh <= need and alone["ahead"] > 0)            # until 31 December 2026 5% was enough, which let 1 in 30 worthless ideas through: the old bets were lucky, or nobody would look again
        res |= {"kind": "bets", "unit": "bets", "from": str(early["at"].min())[:10], "levels": {"0": B.level(early), "1": B.level(new)}, "alone": {"bets": len(new), "luck": fresh, "won": alone["won"], "paid": alone["paid"]},
                "sealed": opened, "line": []}                                                       # a line of so few bets would give single ones away
        if all(k["ok"] for k in res["checks"]) and opened is None:
            r = B.judge(hidden, rates, 1, need=need)
            res["sealed"] = {**{k: v for k, v in r.items() if k != "line"}, "ok": bool(r["checks"][1]["ok"] and r["checks"][2]["ok"])}
        return res
    publish(id, name, ["Old months, 2021 to June 2025", "New months, February to December 2026"], "Average gain on a question that pays $1, after fees", test)


def cities(files, ms, places=club.CITY):
    """The many-city rain question, bet on the way club.py does live."""
    c, was = B.db(), (B.MARKETS, B.HOURS)
    B.MARKETS, B.HOURS = files
    try:
        rows, agree = [], []
        for st in places:
            mine = [m for m in ms if m["ticker"].startswith("KXRAIN-") and club.place(m) == st]
            if not mine:
                continue
            k = "K" + {"DJT": "PBI"}.get(st, st)                                                    # Palm Beach has a new code there and the old one in the archive
            r = club.rained(k, END.tz_convert(None))
            f = rain.wet(heat.forecasts(k, first=2024)) if len(r) else None
            if r.empty:
                print(st, "has no reports in the archive", flush=True)                              # left out: nothing to learn its chances from
                continue
            both = pd.concat([f.rename("f"), r.rename("r")], axis=1).dropna()
            for m in mine:
                day = heat.when(m["ticker"])
                past = both[(both.index < day - pd.Timedelta(days=1)) & (both.index >= day - pd.Timedelta(days=rain.SPAN))]
                if day in r.index:
                    agree.append((r[day] > 0) == (m["result"] == "yes"))
                if len(past) >= 200 and day in f.index:
                    rows.append({"ticker": m["ticker"], "event": f"{st} {day.date()}", "at": (day - pd.Timedelta(hours=2)).tz_localize("UTC"), "chance": rain.chance(f[day], past.f.to_numpy(), (past.r > 0).to_numpy(float))})
            print(st, len(mine), flush=True)
        print("CHECK our rain reports agree with how the city questions were settled:", round(float(np.mean(agree)), 4), len(agree))
        return B.fill(c, B.choose(c, pd.DataFrame(rows).dropna()))
    finally:
        B.MARKETS, B.HOURS = was


def two(id, name, module, series):
    a, b, _ = fetch(series, days=8)
    verdict(id, name, bets_of(module), bets_of(module, (a, b)))


def main_rain():
    a, b, _ = fetch(["KXRAINNYC"])
    ny = bets_of(rain, (a, b))
    a, b, ms = fetch(["KXRAIN"], lambda m: club.place(m) in club.CITY)
    verdict("rain_again", "Chance of rain, with new months", bets_of(rain), pd.concat([ny, cities((a, b), ms)]))


def young(id, name, series, table, groups, note="Average gain on a question that pays $1, after fees", start=START, hours_open=6, **window):
    """A first look at questions too young to have hidden months. table(ms) gives ticker, event, at, chance. If every check passes, the hidden part is what happens live from then on."""
    a, b, ms = fetch(series, start=start, **window)
    c, was = B.db(), (B.MARKETS, B.HOURS)
    B.MARKETS, B.HOURS = a, b
    try:
        d = B.fill(c, B.choose(c, table(ms).dropna()), hours_open)
    finally:
        B.MARKETS, B.HOURS = was
    rates, need = bills.rates(), B.bar(B.tried(id))
    publish(id, name, list(groups), note, lambda opened: {**B.judge(d, rates, need=need), "kind": "bets", "unit": "bets", "from": str(d["at"].min())[:10],
                                                         "levels": {str(k): B.level(d[g(d)]) for k, g in enumerate(groups.values())}, "sealed": None, "line": []})
