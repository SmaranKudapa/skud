"""Prediction markets: is the third place and below still too dear, on months nobody here had looked at?

Written down on 29 December 2026, before any of this was run. Beforehand only bets were counted, on questions drawn by lot, never who won. Nothing below may be changed after seeing a result.

Why this is a second look   thirds.py came out 2.2 cents a bet ahead on 2,260 bets to June 2025 and missed its luck bar by a little (0.6% where 0.34% was needed). It had been picked as the best of 67 rules, so its old months flatter it. Only new months can tell.
Research            Buergi, Deng and Whelan (2026) find cheap answers on Kalshi too dear, and say the mistake may be shrinking. Options have the same habit: small traders lose on far-away strikes for the same day (Beckmeyer, Branger and Gayda, 2023).
Why it might work   As in thirds.py: small money is spread over answers that are neither first nor second, and somebody who sells to it ties up about 77 cents to win 23.
Why it might not    There are far more professionals on Kalshi in 2026 than in the old months. And in weather, half of the new bets, the old lead was only 1.0 cents.
New months          29 January to 23 December 2026. Kinds asked every day or week with four or more answers, chosen by name before any price was seen:
                      markets and the economy   every question of the series in PRICES: stock index ranges, oil, gold, silver, natural gas, two currencies, the 10-year yield, US pump prices, airport passengers, jobless claims.
                      temperatures              daily highs and lows of twenty cities, one question in three, drawn by a fixed code from its name. That keeps weather at about half of the new bets, and the other two thirds stay unseen, for checking a pass.
                    Left out: crypto and stock index levels by the hour, because fetching them takes longer than GitHub allows and the same day would count many times.
Bet                 Exactly the rule and the way of filling in thirds.py, through the same code. A question is followed for its last 15 days at most.
Verdict             As in later.py: old months to June 2025 and new months together must pass every check in bets.py, and the new months ALONE must be ahead with at most a 5% chance of luck. Only then are the hidden months (July 2025 to January 2026) opened.
Could it pass?      About 2,100 new bets are expected, some 4,300 with the old ones. At 2.2 cents a bet the luck check alone would be passed about three times in four. The costs check is harder: at double fees and a cent a bet must be worth about 2.1 cents, so all
                    in all it passes about every second time if the old lead is real, and about one time in four if the truth is 1.5 cents.
Private             As in later.py: fetched for the test, kept nowhere, only totals are shown.
"""
import json
import tempfile
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

from . import askmill as K, bets as B, club, heat, later
from .thirds import RULE

PRICES = "KXINX KXNASDAQ100 KXWTI KXGOLDD KXSILVERD KXNATGASD KXUSDJPY KXEURUSD KXTNOTED KXWTIW KXGOLDW KXSILVERW KXNATGASW KXTNOTEW KXAAAGASD KXAAAGASW KXTSAW KXTSAD KXJOBLESSCLAIMS".split()
HEAT = ("KXHIGHNY KXHIGHCHI KXHIGHMIA KXHIGHAUS KXHIGHDEN KXHIGHPHIL KXHIGHLAX KXHIGHTSFO KXHIGHTPHX KXHIGHTATL KXHIGHTSEA KXHIGHTBOS KXHIGHTDAL KXHIGHTDC KXHIGHTLV KXHIGHTHOU KXHIGHTMIN KXHIGHTOKC KXHIGHTNOLA KXHIGHTSATX "
        "KXLOWTNYC KXLOWTCHI KXLOWTMIA KXLOWTAUS KXLOWTDEN KXLOWTPHIL KXLOWTLAX KXLOWTSFO KXLOWTPHX KXLOWTATL KXLOWTSEA KXLOWTBOS KXLOWTDAL KXLOWTDC KXLOWTLV KXLOWTHOU KXLOWTMIN KXLOWTOKC KXLOWTNOLA KXLOWTSATX").split()
SPAN = pd.Timedelta(days=15)


def drawn(event):
    """Every question about prices and numbers, one in three about temperatures."""
    return event.split("-")[0] in PRICES or zlib.crc32(event.encode()) % 3 == 0


def answers(series):
    def ask(s):
        return [m for p in ("historical/markets?", "markets?status=settled&") for m in later.pages(f"{p}series_ticker={s}", "markets")
                if m.get("result") in ("yes", "no") and later.START <= pd.Timestamp(m["close_time"]) < later.END and float(m.get("volume_fp") or 0) >= 20 and drawn(m["event_ticker"])]
    with ThreadPoolExecutor(5) as pool:
        return list({m["ticker"]: m for got in pool.map(ask, series) for m in got}.values())


def tables(ms):
    """The two tables of the archive for these answers, in a folder that is thrown away. Trades are boiled down one answer at a time, because all of them at once don't fit in memory."""
    moved = pd.Timestamp(json.loads(heat.get(f"{club.API}/historical/cutoff"))["trades_created_ts"])

    def ask(m):
        z = pd.Timestamp(m["close_time"])
        a, b = max(pd.Timestamp(m["open_time"]), z - SPAN), z + pd.Timedelta(seconds=1)
        where = (["historical/trades"] if a < moved else []) + (["markets/trades"] if b >= moved else [])
        got = [{k: t.get(k) for k in later.USED} for p in where for t in later.pages(f"{p}?ticker={m['ticker']}&min_ts={int(a.timestamp())}&max_ts={int(b.timestamp())}", "trades")]
        return later.hours(got) if got else None
    with ThreadPoolExecutor(5) as pool:
        got = [h for h in pool.map(ask, ms) if h is not None]
    where, stamp = Path(tempfile.mkdtemp()), lambda k: pd.to_datetime([m[k] for m in ms], utc=True, format="ISO8601")
    pd.DataFrame({"ticker": [m["ticker"] for m in ms], "event_ticker": [m["event_ticker"] for m in ms], "series": [m["ticker"].split("-")[0] for m in ms], "result": [m["result"] for m in ms],
                  "open_time": stamp("open_time"), "close_time": stamp("close_time"), "volume": [float(m["volume_fp"]) for m in ms]}).to_parquet(where / "markets.parquet")
    pd.concat(got, ignore_index=True).to_parquet(where / "hours.parquet")
    return where / "markets.parquet", where / "hours.parquet"


def bets(files):
    """The bets of the mill's rule on other files than the archive."""
    was = B.MARKETS, B.HOURS
    B.MARKETS, B.HOURS = files
    try:
        d = K.ready(K.build(B.db()))
        b = K.picks(RULE, d)
        return b.assign(heat=d.series[b.index].isin(HEAT))
    finally:
        B.MARKETS, B.HOURS = was


def main():
    old = K.picks(RULE, K.table())
    ms = answers(PRICES + HEAT)
    print("CHECK new months:", len(ms), "answers of", len({m["event_ticker"] for m in ms}), "questions, series without any:", sorted(set(PRICES + HEAT) - {m["ticker"].split("-")[0] for m in ms}), flush=True)
    new = bets(tables(ms))
    print("CHECK new bets", len(new), "| last days", new.closed.dt.date.nunique(), "| on temperatures", int(new.heat.sum()), flush=True)
    later.verdict("thirds_again", "Third place and below, with new months", old, new)


if __name__ == "__main__":
    main()
