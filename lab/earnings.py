"""Prediction markets: will the company earn more than the analysts expect? What its earlier answers and the wording say, next to the price.

Written down on 31 December 2026, before any price was compared with an answer. Nothing below may be changed after seeing a result.

Question      Polymarket's "Will X beat quarterly earnings?", some 110 a month since October 2025, on 11 to 21 days of a month. Yes only if the profit a share is MORE than the estimate written in the question, to the cent. Usually answered within a day of the report.
Why it might  Whoever beat last time beats more often again, and four plain things stand in the wording that a reader easily passes over: whether profit is counted by the book (GAAP, with every one-off cost in it) or adjusted, whether the estimate is below zero, and
              how small it is (at 3 cents a share a tie is likely, and a tie loses).
Seen already  Answers and wording of 1,599 questions up to December 2026, no price: 74% beat. After a beat 78%, after a miss 55%. Adjusted 79%, by the book 63%. Estimate below zero 54%. Forecast month by month from earlier months only, the four things were closer to
              the truth than the plain share of beats by 4.1 standard errors by day (3.4 to June 2026, 2.5 since). THE FORM BELOW WAS CHOSEN AFTER SEEING THOSE ANSWERS, all months of 2026 included. So 2025 and 2026 can only sort, and the proof may use nothing but reports
              estimated for 2027.
Why it might  A draft from Stockholm (299 of these questions, autumn 2025, seen as a summary) finds the price well calibrated and right 77% of the time a day ahead. Large, informed traders bet here (CEPR DP22236, summary). Then our four things are in the price, and
not           half a vote for them only costs money.
Facts         A logistic curve through four things, learned anew at the start of each month from questions answered before it, at least 200 of them:
              own      the company's share of beats in questions answered more than 40 days before the decision, pulled to 3 in 4 as if by 4 more answers, as log-odds
              book     1 if the question says GAAP and not non-GAAP
              size     the log of the estimate without its sign, between 1 cent and $5
              loss     1 if the estimate is below zero
Chance        Half the facts and half the price: the mean of their log-odds. Nothing about the price is learned or fitted, so our own answers can't bend the weight. The price is the last trade of the 48 hours before the decision, 5 to 95 cents.
Bet           At 17:00 UTC two days before the day the question names as the likely day of the report. The better side, if it looks 5 cents too cheap after fees, limit leaving 3, filled within 24 hours at a price somebody really paid for that side (10 or more in that
              hour). A question asked twice for the same company and day counts once, the first one made.
Fees          Kalshi's 7% rule as everywhere in this lab, more than Polymarket asks.
Judged        By fresh.py. Step 1 on questions of 2025 and 2026, step 2 on reports named for 1 January 2027 or later. Bets of the same days are one round.
Data          Polymarket's public lists and trades, no key, a request every half second. Names of traders aren't kept, nothing is stored, and only totals are shown.
"""
import json
import re
import time
from urllib.parse import urlencode

import numpy as np
import pandas as pd

from . import bets as B, fresh as F, heat, later
from .saidbefore import curve

GAMMA, DATA = "https://gamma-api.polymarket.com", "https://data-api.polymarket.com/v2/trades"
SPLIT, FIRST, DAY = pd.Timestamp("2027-01-01", tz="UTC"), pd.Timestamp("2025-09-01"), pd.Timedelta(days=1)
COLS, LEAST, EDGE, KEEP, HOURS, PAUSE = ["own", "book", "size", "loss"], 200, .05, .03, 24, .5
SAYS = re.compile(r"estimated to release earnings on ([A-Z][a-z]+ \d{1,2}, \d{4}).*?relevant quarter is ([^\d]*)([\d,]*\.?\d+)", re.S)


def read(e):
    """One question from Polymarket's list, or None if it isn't one of ours."""
    who = re.fullmatch(r"Will .*\(([A-Z.\-]+)\) beat quarterly earnings\?", e["title"].strip())
    m = (e.get("markets") or [None])[0]
    said = SAYS.search(m.get("description") or "") if who and m else None
    if not said:
        return None
    size = float(said[3].replace(",", "")) * (-1 if re.search(r"[(\-\u2013\u2212]", said[2]) else 1)
    end = json.loads(m.get("outcomePrices") or "[]") if m.get("closed") else []
    named = pd.Timestamp(said[1], tz="UTC")
    return {"ticker": m["conditionId"], "who": who[1], "named": named, "at": named - 2 * DAY + pd.Timedelta(hours=17), "made": pd.Timestamp(e["startDate"]), "size": np.log(np.clip(abs(size), .01, 5)), "loss": float(size < 0),
            "book": float(not re.search("non-GAAP EPS", m["description"], re.I)), "closed": pd.to_datetime(m.get("closedTime"), utc=True), "won": float(end[0]) if end and set(map(float, end)) == {0.0, 1.0} else np.nan}


def questions(last):
    """Every question of the kind whose list date is past, answered or not."""
    tag, rows = json.loads(heat.get(f"{GAMMA}/tags/slug/earnings"))["id"], []
    for a in pd.date_range(FIRST, last, freq="7D"):
        k = 0
        while True:                                                                                      # 50 a page, larger ones are only served compressed
            q = urlencode({"limit": 50, "offset": k, "closed": "true", "tag_id": tag, "order": "id", "ascending": "true", "end_date_min": f"{a:%Y-%m-%d}T00:00:00Z", "end_date_max": f"{a + 6 * DAY:%Y-%m-%d}T23:59:59Z"})
            got = json.loads(heat.get(f"{GAMMA}/events?{q}"))
            rows += [r for r in map(read, got) if r]
            k += len(got)
            time.sleep(PAUSE)
            if len(got) < 50:
                break
    return tidy(pd.DataFrame(rows))


def tidy(d):
    d = d.dropna(subset=["won", "closed"]).sort_values(["named", "made", "ticker"])
    return d.drop_duplicates("ticker").drop_duplicates(["who", "named"]).reset_index(drop=True)


def facts(d):
    """The chance of a beat from the four things, each month from what was answered before it began."""
    d, own = d.copy(), []
    for r in d.itertuples():
        old = d.won[(d.who == r.who) & (d.closed < r.at - 40 * DAY)]
        p = (old.sum() + 3) / (len(old) + 4)
        own.append(np.log(p / (1 - p)))
    d["own"], d["facts"] = own, np.nan
    month = d["at"].dt.tz_convert(None).dt.to_period("M")
    for m in sorted(month.unique()):
        past = d[d.closed < pd.Timestamp(m.start_time, tz="UTC")]
        if len(past) >= LEAST:
            w = curve(past[COLS].to_numpy(float), past.won.to_numpy(float))
            d.loc[month == m, "facts"] = 1 / (1 + np.exp(-(w[0] + d.loc[month == m, COLS].to_numpy(float) @ w[1:])))
    return d.dropna(subset=["facts"])


def mix(facts, seen):
    odds = lambda p: np.log(p / (1 - p))
    return 1 / (1 + np.exp(-(odds(np.clip(facts, .02, .98)) + odds(np.clip(seen, .01, .99))) / 2))


def trades(ticker, at):
    """What was really traded from two days before the decision to a day after. Buying yes and selling no meet the same offers, so both count as a buyer of yes."""
    q, out = {"condition_id": ticker, "limit": 1000, "start": int((at - 2 * DAY).timestamp()), "end": int((at + pd.Timedelta(hours=HOURS + 1)).timestamp())}, []
    while True:
        got = json.loads(heat.get(f"{DATA}?{urlencode(q)}"))
        for i, t in enumerate(got["data"]):
            yes = t["outcome"].lower() == "yes"
            out.append({"ticker": ticker, "created_time": pd.Timestamp(t["timestamp"], unit="s", tz="UTC").isoformat(), "taker_outcome_side": "yes" if (t["side"] == "BUY") == yes else "no", "yes_price_dollars": t["price"] if yes else 1 - t["price"],
                        "count_fp": t["size"], "trade_id": f"{ticker} {q.get('cursor', '')} {i}"})
        time.sleep(PAUSE)
        q["cursor"] = (got.get("pagination") or {}).get("next_cursor")
        if not q["cursor"]:
            return out


def bets(d, folder=None):
    """d: questions with facts. The bets that were really filled."""
    import tempfile
    from pathlib import Path
    folder = Path(folder or tempfile.mkdtemp())
    d = d[d["at"] >= d.made]                                                                             # the question has to exist
    d = d[d.closed > d["at"]]                                                                            # and still be open: that is known at the decision
    rows = [t for r in d.itertuples() for t in trades(r.ticker, r.at)]
    empty = pd.DataFrame({"ticker": [], "event": [], "side": [], "at": pd.Series(dtype="datetime64[ns, UTC]"), "bought": pd.Series(dtype="datetime64[ns, UTC]"), "closed": pd.Series(dtype="datetime64[ns, UTC]"), "paid": [], "won": []})
    if not rows:
        return empty
    later.hours(rows).to_parquet(folder / "hours.parquet")
    pd.DataFrame({"ticker": d.ticker, "result": np.where(d.won == 1, "yes", "no"), "close_time": d.closed}).to_parquet(folder / "markets.parquet")
    was, c = (B.MARKETS, B.HOURS), B.db()
    B.MARKETS, B.HOURS = folder / "markets.parquet", folder / "hours.parquet"
    try:
        t = d.merge(B.last_price(c, d), on=["ticker", "at"])
        t = pd.DataFrame({"ticker": t.ticker, "event": t.ticker, "at": t["at"], "chance": mix(t.facts, t.seen)})
        got = B.fill(c, B.choose(c, t, EDGE, KEEP), HOURS)
    finally:
        B.MARKETS, B.HOURS = was
    print("COUNT", len(d), "questions with facts,", len(t), "with a price,", len(got), "bets filled", flush=True)
    return got if len(got) else empty


def main(now=None):
    now = now or pd.Timestamp.now(tz="UTC")
    d = facts(questions(now.tz_convert(None).normalize()))
    old = d[(d.named < SPLIT) & (d["at"] < SPLIT)]
    of = lambda who: lambda x: x.side == who

    def new():
        return bets(d[(d.named >= SPLIT) & (d["at"] >= SPLIT) & (d["at"] + 2 * DAY < now)]), now
    F.run("earnings", "Will the company beat the estimate?", bets(old), new, ["Bet that it beats", "Bet that it doesn't"], [of("yes"), of("no")], since="2027-01-01", split=SPLIT)


if __name__ == "__main__":
    main()
