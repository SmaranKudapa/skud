"""Prediction markets: does the bot that made $5,500 betting "they won't say it" still have an edge after its author told everybody?

Written down on 25 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Question            "Will he say 'tariff' in tomorrow's speech?" All of Kalshi's questions about words, several hundred series.
It worked for       Dan McInerney, with real money: $5,516 made over a couple of months on 2,717 questions, always on "no" (his write-up and github.com/DanMcInerney/kalshi-analysis, 2026). In his data, 10,105 questions from May
                    2025 to February 2026, "no" won 58% of the time and the gain grew from month to month. The Wall Street Journal found the same lean in 35,000 questions.
Why it might be gone He says so himself: more money came in, prices got better, and he stopped. His orders waited for somebody to come to him, at a quarter of the fee. We pay the price on the table and the full fee.
                    Words.py tested a narrower version, on the few such questions from before July 2025: 33 bets.
Months              29 January to 23 December 2026 only, which nobody here has looked at. No hidden months: a pass would earn it a place among the live paper bets.
Bet                 At 17:00 UTC on the day before the date in the question's name, if betting is still open: "no" on every word last seen (within six hours) between 15 and 85 cents. At most a cent more than the last
                    price suggests, filled within six hours. The date in the name is known when a question opens. When it closed is not, so his "24 hours before the end" can't be copied exactly.
Luck                Words of one speech win and lose together, so the check by day counts, not only the one by bet. bets.judge takes the worse of the two.
Everything else     Fees and checks as in bets.py. Private as in later.py.
"""
import json

import pandas as pd

from skud import bills

from . import bets as B, club, heat, later
from .insiders import publish

DAY, LOOK = pd.Timedelta(days=1), pd.Timedelta(hours=6)


def moment(ticker):
    """When the bet on this question would be made."""
    d = heat.when(ticker)
    return pd.NaT if pd.isna(d) else (d - DAY + pd.Timedelta(hours=17)).tz_localize("UTC")


def usable(m):
    at = moment(m["ticker"])
    return not pd.isna(at) and pd.Timestamp(m["open_time"]) < at < pd.Timestamp(m["close_time"])


def picks(seen):
    """seen: ticker, event, at, seen (price of yes)."""
    d = seen[(seen.seen >= .15) & (seen.seen <= .85)]
    return d.assign(side="no", limit=1 - d.seen + .01)


def main():
    series = [s["ticker"] for s in json.loads(heat.get(f"{club.API}/series"))["series"] if "MENTION" in s["ticker"]]
    a, b, ms = later.fetch(series, usable, window=lambda m: (moment(m["ticker"]) - LOOK, moment(m["ticker"]) + LOOK))
    ask = pd.DataFrame([{"ticker": m["ticker"], "event": m["event_ticker"], "at": moment(m["ticker"])} for m in ms])
    c, was = B.db(), (B.MARKETS, B.HOURS)
    B.MARKETS, B.HOURS = a, b
    try:
        d = B.fill(c, picks(ask.merge(B.last_price(c, ask, hours=6), on=["ticker", "at"])))
    finally:
        B.MARKETS, B.HOURS = was
    half = pd.Timestamp("2026-07-01", tz="UTC")
    print("CHECK series", len(series), "| questions still open the day before", len(ms), "| bets", len(d), "| speeches", d.event.nunique(), "| paid", round(float(d.paid.mean()), 3))
    rates, need = bills.rates(), B.bar(B.tried("mentions"))
    groups = {"February to June": d["at"] < half, "July to December": d["at"] >= half}
    publish("mentions", "They won’t say it, after the secret was out", list(groups), "Average gain on a question that pays $1, after fees",
            lambda opened: {**B.judge(d, rates, need=need), "kind": "bets", "unit": "bets", "from": str(d["at"].min())[:10], "levels": {str(k): B.level(d[g]) for k, g in enumerate(groups.values())}, "sealed": None, "line": []})


if __name__ == "__main__":
    main()
