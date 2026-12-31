"""What could really be bought on Kalshi at a moment in the past: the best bid and offer, by the hour, from Kalshi's public API (no key).

offers.at(wants)   wants: ticker, at. Gives the same rows and
  yes_bid, yes_ask   the best bid and offer for yes at the last full hour that isn't later than `at`, 0 to 1. NaN where nobody offered anything.
  gap                between the two. A middle price means something only if it is small: an empty book gives "50 cents" for everything.
  yes_pay, no_pay    the WORST offer within the hour that follows, the price of a bet: whoever was not the first still got it. NaN if at some moment of it nothing was on offer.
  quoted             when these offers last changed or somebody traded. None at all: the question wasn't open yet, or nobody ever made an offer.

What the data says   One candle an hour with the first, highest, lowest and last bid and offer. Hours in which nothing changed are left out, and the offers stay as they were (checked on 31 December 2026: the next first offer was the old last one 245 times in 245).
What it doesn't say  HOW MUCH was on offer. No past order book is published. A bet must therefore be small, and a test that needs size must also ask for a real trade (bets.fill, later.fetch).
Settled questions    Those settled longer ago than Kalshi's cutoff are in a second place with other names for the same things. Both are asked. Questions that ended early are in it.
Not to be used       close_time of a settled question tells how it ended: one that ends early has mostly come true. The moment to look at must come from the opening or from the date in the question.
Private              Kalshi's prices are fetched for a test, kept nowhere, never printed or published. Only totals are.
"""
import json
import time
import urllib.error

import numpy as np
import pandas as pd

from . import club, heat

HOUR, BACK, PAUSE, SPAN = 3600, 30, .34, 200                                                   # seconds; days an unchanged offer may be old; seconds between questions to Kalshi; days in one request (5,000 hours are allowed)


def number(side, name):
    v = (side or {}).get(name + "_dollars", (side or {}).get(name))
    return np.nan if v is None else float(v)


def candles(ticker, start, end):
    """Seconds since 1970. One row an hour in which something changed: end, and the last, highest and lowest bid and offer."""
    rows = []
    for a in range(start, end + 1, SPAN * 24 * HOUR):
        span = f"start_ts={a}&end_ts={min(end, a + SPAN * 24 * HOUR - 1)}&period_interval=60"
        for path in (f"historical/markets/{ticker}/candlesticks?{span}", f"series/{ticker.split('-')[0]}/markets/{ticker}/candlesticks?{span}"):
            time.sleep(PAUSE)
            try:
                got = json.loads(heat.get(f"{club.API}/{path}"))["candlesticks"]
            except urllib.error.HTTPError as e:
                if e.code != 404:
                    raise
                continue
            rows += [(c["end_period_ts"], *(number(c[s], n) for s, n in (("yes_bid", "close"), ("yes_ask", "close"), ("yes_bid", "low"), ("yes_ask", "high")))) for c in got]
            break
        else:
            raise LookupError(f"Kalshi knows no question {ticker}")
    return pd.DataFrame(rows, columns=["end", "bid", "ask", "low", "high"]).drop_duplicates("end").sort_values("end").reset_index(drop=True)


def look(c, t):
    """c: candles. t: seconds since 1970. Only `*_pay` knows anything from after t, and no more than the one hour."""
    t = int(t) // HOUR * HOUR
    k = int(np.searchsorted(c.end.to_numpy(), t, side="right"))
    none = {"yes_bid": np.nan, "yes_ask": np.nan, "gap": np.nan, "yes_pay": np.nan, "no_pay": np.nan, "quoted": pd.NaT}
    if k == 0 or c.end[k - 1] < t - BACK * 24 * HOUR:
        return none
    bid, ask, low, high = c.bid[k - 1], c.ask[k - 1], c.bid[k - 1], c.ask[k - 1]
    if k < len(c) and c.end[k] <= t + HOUR:
        low, high = min(low, c.low[k]), max(high, c.high[k])
    bid, low, ask, high = (x if 0 < x < 1 else np.nan for x in (bid, low, ask, high))
    return {"yes_bid": bid, "yes_ask": ask, "gap": round(ask - bid, 4), "yes_pay": high, "no_pay": round(1 - low, 4), "quoted": pd.Timestamp(c.end[k - 1], unit="s", tz="UTC")}


def at(wants):
    """Asks Kalshi once a question, about three times a second. A thousand questions take about ten minutes."""
    w = wants.reset_index(drop=True)
    if not len(w):
        return w.assign(**look(pd.DataFrame({"end": []}), 0))
    when, out, now = [int(pd.Timestamp(t).timestamp()) for t in w["at"]], [None] * len(w), int(time.time())
    if max(when) // HOUR * HOUR + HOUR > now:
        raise ValueError("the hour after a moment must be over")
    for ticker, rows in w.groupby("ticker").groups.items():
        t = [when[i] for i in rows]
        c = candles(ticker, min(t) - BACK * 24 * HOUR, max(t) + HOUR)
        for i in rows:
            out[i] = look(c, when[i])
    return pd.concat([w, pd.DataFrame(out)], axis=1)
