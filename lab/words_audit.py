"""How much of the old word result came from a question that nobody could have asked? Totals only, nothing is decided here.

Written down on 31 December 2026, before it was run. This is the repair of a mistake, not a new try of an old idea.

The mistake    saidbefore.py and saidbefore_again.py kept only questions still open at 17:00 UTC the day before their date, and then bet on them up to 7 days before. A question that ends as soon as the word is said can close before that. It was left out, its YES
               with it, though somebody betting 7 to 2 days before would have held it. As 4,148 of 4,186 bets were on NO, that can only have helped.
What is done   The bets of saidbefore_again.py for all its months, with exactly its rules: once as it was, once with every question that was open at the look itself. The curve learns from the same questions as the bets are made on. The difference is the mistake.
Beside it      Where the repaired bets come from: company calls, Trump, other kinds still asked since 1 December 2026, and kinds no longer asked (mostly sports). A description of used months. No kind may be picked because of it.
What follows   If the repaired result has less than half the gain or no longer passes the luck check, the page of the old test must say so. words_live.py isn't touched, because it only ever sees open questions.

    python -m lab.words_audit
"""
import json

import numpy as np
import pandas as pd

from skud import bills

from . import bets as B, later, saidbefore as S, words_live as W

BEGIN, ALIVE = pd.Timestamp("2025-11-01", tz="UTC"), pd.Timestamp("2026-12-01", tz="UTC")


def open_at_a_look(m):
    a, b = pd.Timestamp(m["open_time"]), pd.Timestamp(m["close_time"])
    return any(not pd.isna(at) and a < at < b for at in (S.moment(m["ticker"], k) for k in S.LOOKS))


def made(c, ms):
    was, S.BETS = S.BETS, BEGIN
    try:
        t = S.table(ms)
        d = t.merge(B.last_price(c, t, hours=24), on=["ticker", "at"]).assign(price=lambda x: S.logit(x.seen))
        return {a: S.bought(c, d, S.chances(d, cols)) for a, (_, cols) in W.ARMS.items()}
    finally:
        S.BETS = was


def kind(tickers, alive):
    name = tickers.str.split("-").str[0]
    return np.select([name.str.contains("EARN"), name.str.contains("TRUMP"), name.isin(alive)], ["companies", "Trump", "others still asked"], "no longer asked")


def main():
    a, b, ms = later.fetch(W.series(), open_at_a_look, window=lambda m: (S.moment(m["ticker"], 8), S.moment(m["ticker"]) + pd.Timedelta(hours=6)), start=pd.Timestamp("2025-06-01", tz="UTC"))
    kept, alive = [m for m in ms if S.usable(m)], {m["ticker"].split("-")[0] for m in ms if pd.Timestamp(m["close_time"]) >= ALIVE}
    yes = lambda x: round(sum(m["result"] == "yes" for m in x) / max(len(x), 1), 3)
    left = [m for m in ms if not S.usable(m)]
    print("::notice::AUDIT questions", len(ms), "left out", len(left), "| yes among the kept", yes(kept), "among the left out", yes(left))
    c, was, rates, need = B.db(), (B.MARKETS, B.HOURS), bills.rates(), B.bar(B.tried("saidbefore_again"))
    B.MARKETS, B.HOURS = a, b
    try:
        for say, use in (("as it was", kept), ("repaired", ms)):
            for arm, d in made(c, use).items():
                r = B.judge(d, rates, need=need)
                g = d.assign(gain=W.gain(d), kind=kind(d.ticker, alive))
                parts = {k: {"bets": len(x), "speeches": int(x.event.nunique()), "cents": round(float(x.gain.mean()) * 100, 1), "z": round(float((s := x.groupby("event").gain.sum()).mean() / s.std() * len(s) ** .5), 2) if x.event.nunique() > 20 else None} for k, x in g.groupby("kind")}
                print(f"::notice::AUDIT {say}, {arm}:", json.dumps({"bets": r["bets"], "cents": round(r["ahead"] * 100, 2), "luck": r["checks"][1]["got"], "need": need, **({"where": parts} if say == "repaired" else {})}))
    finally:
        B.MARKETS, B.HOURS = was


if __name__ == "__main__":
    main()
