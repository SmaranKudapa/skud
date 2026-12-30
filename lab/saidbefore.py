"""Prediction markets: does the crowd forget what this speaker said last time?

Written down on 30 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Question            "Will Apple say 'tariff' on its next earnings call?" All of Kalshi's questions about words: companies, politicians, shows.
Research            Foley and others (arXiv 2611.41813, November 2026) read the last two earnings calls of each company with a language model, mixed the result with Kalshi's price up to a week before, and came out
                    5.4 cents a bet ahead on 1,154 bets. Most of what the model added a week ahead was already in the plain history of the word: had this company said it before? They never say what betting
                    on the history alone would have earned. Somebody who repeated the study without its text model got 0.8 cents behind from the price alone.
Our short cut       Transcripts cost money. Kalshi's own old answers don't: when the same word was asked about the same speaker before, the settled answer says whether it was said.
Why it might not    mentions.py and words.py: always betting "no" stopped paying in July 2026. The history is one click away for everybody. The prices of the paper were quotes, ours are trades that really happened.
What is looked at   For each question 7, 4, 3, 2 and 1 days before the date in its name, at 17:00 UTC, all of it settled before that moment:
                      own      share of yes among the last 8 answers for this word and this speaker, pulled towards one half as if by 2 more answers
                      last     whether the newest of those was yes or no
                      others   share of yes for this word among all other speakers in the 60 days before, pulled towards one half as if by 4 more answers
                      talker   share of yes among the last 40 answers of this speaker, pulled towards one half as if by 10 more
                      price    the last one in the 24 hours before
Chance              A logistic curve through those five and a constant, one for each number of days left, fitted anew on the first of each month to questions settled by then (from September 2025 on, at least 500).
Bet                 From 1 April 2026 on, only on words this speaker was asked about before: the first time a side looks 5 cents or more too cheap after fees, paying at most what leaves 3. One bet per question.
Luck                Words of one speech win and lose together, so the check by day counts too. bets.judge takes the worse of the two.
Beside it           The same with the price alone. If that does as well, history has nothing to do with it.
Everything else     Fees and checks as in bets.py. Private as in later.py. Too young for hidden months: a pass would earn it a place among the live paper bets.
"""
import json
import re

import numpy as np
import pandas as pd

from skud import bills

from . import bets as B, club, heat, later
from .insiders import publish

DAY = pd.Timedelta(days=1)
LOOKS, FIRST, BETS = (7, 4, 3, 2, 1), pd.Timestamp("2025-09-01", tz="UTC"), pd.Timestamp("2026-04-01", tz="UTC")
EDGE, KEEP, LEAST = .05, .03, 500
COLS = ["price", "own", "last", "others", "talker"]


def moment(ticker, days=1):
    d = heat.when(ticker)
    return pd.NaT if pd.isna(d) else (d - days * DAY + pd.Timedelta(hours=17)).tz_localize("UTC")


def usable(m):
    at = moment(m["ticker"])
    return not pd.isna(at) and pd.Timestamp(m["open_time"]) < at < pd.Timestamp(m["close_time"])


def word(text):
    return re.sub(r"[^a-z0-9+/ ]", "", (text or "").lower()).strip()


def logit(p):
    p = np.clip(p, .02, .98)
    return np.log(p / (1 - p))


def table(ms):
    """One row per question and look, with everything that was known then except the price."""
    m = pd.DataFrame([{"ticker": x["ticker"], "event": x["event_ticker"], "series": x["ticker"].split("-")[0], "word": word(x.get("yes_sub_title")), "won": float(x["result"] == "yes"),
                       "open": pd.Timestamp(x["open_time"]), "closed": pd.Timestamp(x["close_time"])} for x in ms])
    m = m[m.word != ""].sort_values("closed").reset_index(drop=True)
    keyed = {k: (g.closed.astype("datetime64[ns, UTC]").astype("int64").to_numpy(), g.won.to_numpy()) for by in (["series", "word"], ["word"], ["series"]) for k, g in ((("/".join(by),) + k, g) for k, g in m.groupby(by))}
    none, rows = (np.zeros(0, "int64"), np.zeros(0)), []
    for q in m.itertuples():
        for left in LOOKS:
            at = moment(q.ticker, left)
            if not q.open < at < q.closed:
                continue
            now, own, every, talk = at.value, *(keyed.get(k, none) for k in (("series/word", q.series, q.word), ("word", q.word), ("series", q.series)))
            i, j, k = (np.searchsorted(x[0], now) for x in (own, every, talk))
            mine, since = own[1][max(0, i - 8):i], np.searchsorted(every[0], now - 60 * DAY.value)
            recent = own[1][np.searchsorted(own[0], now - 60 * DAY.value):i]                         # this speaker's own answers don't count as other people's
            t, y, n = talk[1][max(0, k - 40):k], every[1][since:j].sum() - recent.sum(), (j - since) - len(recent)
            rows.append({"ticker": q.ticker, "event": q.event, "at": at, "left": left, "asked": len(mine), "own": logit((mine.sum() + 1) / (len(mine) + 2)), "last": 2 * mine[-1] - 1 if len(mine) else 0.0,
                         "others": logit((y + 2) / (n + 4)), "talker": logit((t.sum() + 5) / (len(t) + 10)), "won": q.won, "closed": q.closed})
    return pd.DataFrame(rows)


def curve(X, y):
    """A logistic curve, held back a little so that few examples can't bend it far."""
    A, w = np.column_stack([np.ones(len(X)), X]), np.zeros(X.shape[1] + 1)
    hold = np.eye(len(w))
    hold[0, 0] = 0
    for _ in range(30):
        p = 1 / (1 + np.exp(-A @ w))
        step = np.linalg.solve(A.T * (p * (1 - p)) @ A + hold + 1e-9 * np.eye(len(w)), A.T @ (y - p) - hold @ w)
        w += step
        if abs(step).max() < 1e-8:
            break
    return w


def chances(d, cols):
    """The chance of yes, each month from questions settled before it began."""
    out, month = pd.Series(np.nan, d.index), d["at"].dt.tz_convert(None).dt.to_period("M")
    for left in LOOKS:
        for when in sorted(month.unique()):
            begin = pd.Timestamp(when.start_time, tz="UTC")
            past, now = d[(d.left == left) & (d.closed < begin)], d[(d.left == left) & (month == when)]
            if len(past) >= LEAST and len(now):
                w = curve(past[cols].to_numpy(float), past.won.to_numpy(float))
                out[now.index] = 1 / (1 + np.exp(-(w[0] + now[cols].to_numpy(float) @ w[1:])))
    return out


def picks(d, chance):
    d = d.assign(chance=chance).dropna(subset=["chance"])
    d = d[(d["at"] >= BETS) & (d.asked > 0) & (d.seen >= .05) & (d.seen <= .95)]
    yes, no = d.chance - d.seen - B.fee(d.seen), d.seen - d.chance - B.fee(d.seen)
    d = d.assign(side=np.where(yes >= no, "yes", "no"), edge=np.maximum(yes, no))
    fair = np.where(d.side == "yes", d.chance, 1 - d.chance)
    return d.assign(limit=fair - B.fee(fair) - KEEP)[lambda x: x.edge >= EDGE]


def bought(c, d, chance):
    p = picks(d, chance)
    return B.fill(c, p[["ticker", "event", "at", "side", "limit", "seen", "last", "left"]]).sort_values("at").drop_duplicates("ticker")


def main():
    series = [s["ticker"] for s in json.loads(heat.get(f"{club.API}/series"))["series"] if "MENTION" in s["ticker"]]
    a, b, ms = later.fetch(series, usable, window=lambda m: (moment(m["ticker"], 8), moment(m["ticker"]) + pd.Timedelta(hours=6)), start=FIRST)
    c, was = B.db(), (B.MARKETS, B.HOURS)
    B.MARKETS, B.HOURS = a, b
    try:
        t = table(ms)
        d = t.merge(B.last_price(c, t, hours=24), on=["ticker", "at"]).assign(price=lambda x: logit(x.seen))
        full, plain = chances(d, COLS), chances(d, ["price"])
        bets, other = bought(c, d, full), bought(c, d, plain)
    finally:
        B.MARKETS, B.HOURS = was
    new = d[(d["at"] >= BETS) & (d.asked > 0) & full.notna()]
    off = {k: {left: round(float(((x[g.index] - g.won) ** 2).mean()), 4) for left, g in new.groupby("left")} for k, x in (("price", d.seen), ("price, straightened", plain), ("with history", full))}
    print("CHECK series", len(series), "| questions", len(ms), "| asked before", round(float((t.drop_duplicates("ticker").asked > 0).mean()), 2), "| looks with a price", len(new), "| how far off by days left", off)
    rates, need = bills.rates(), B.bar(B.tried("saidbefore"))
    print("CHECK price alone:", {k: v for k, v in B.judge(other, rates, need=need).items() if k in ("bets", "won", "paid", "ahead")}, "| with history:", len(bets), "bets in", bets.event.nunique(), "speeches")
    groups = {"Said last time": bets["last"] > 0, "Not said last time": bets["last"] < 0}
    publish("saidbefore", "What they said last time", list(groups), "Average gain on a question that pays $1, after fees",
            lambda opened: {**B.judge(bets, rates, need=need), "kind": "bets", "unit": "bets", "from": str(bets["at"].min())[:10], "levels": {str(k): B.level(bets[g]) for k, g in enumerate(groups.values())}, "sealed": None, "line": []})


if __name__ == "__main__":
    main()
