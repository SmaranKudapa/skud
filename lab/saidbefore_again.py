"""Prediction markets: what they said last time, on months the first look never bet on.

Written down on 30 December 2026, after saidbefore.py and before any of this was run. Nothing below may be changed after seeing a result.

Why           saidbefore.py came out 2.7 cents a bet ahead on 1,814 bets from April to December 2026 and stayed ahead at double fees, but its luck was 0.9% and the bar is 0.3%. It never bet before April, because
              its curve was learning. Those months are the only ones of this idea that nobody has looked at.
New months    1 November 2025 to 31 March 2026, with exactly the rules of saidbefore.py: the same looks, the same five things, the same edge. Learning starts in June 2025 instead of September, so that there is something
              to learn from by November.
Old months    April to December 2026, worked out again just as before.
Verdict       Both together must pass every check in bets.py. As the old months were why we are looking again, the new months ALONE must also be ahead with at most a 5% chance of luck.
Beside it     What the price alone would have earned on the same days, for both stretches. If that does as well, the history isn't what helps. This decides nothing.
Private       As in later.py.
"""
import json

import pandas as pd

from skud import bills

from . import bets as B, club, heat, later, saidbefore as S
from .insiders import publish

LEARN, BEGIN = pd.Timestamp("2025-06-01", tz="UTC"), pd.Timestamp("2025-11-01", tz="UTC")


def stretch(c, ms, begin, end):
    """The bets between two dates, with the history and with the price alone, learned from the questions given."""
    was, S.BETS = S.BETS, begin
    try:
        t = S.table(ms)
        t = t[t["at"] < end]
        d = t.merge(B.last_price(c, t, hours=24), on=["ticker", "at"]).assign(price=lambda x: S.logit(x.seen))
        return S.bought(c, d, S.chances(d, S.COLS)), S.bought(c, d, S.chances(d, ["price"]))
    finally:
        S.BETS = was


def main():
    series = [s["ticker"] for s in json.loads(heat.get(f"{club.API}/series"))["series"] if "MENTION" in s["ticker"]]
    a, b, ms = later.fetch(series, S.usable, window=lambda m: (S.moment(m["ticker"], 8), S.moment(m["ticker"]) + pd.Timedelta(hours=6)), start=LEARN)
    c, was = B.db(), (B.MARKETS, B.HOURS)
    B.MARKETS, B.HOURS = a, b
    try:
        new, plain_new = stretch(c, ms, BEGIN, S.BETS)
        old, plain_old = stretch(c, [m for m in ms if pd.Timestamp(m["close_time"]) >= S.FIRST], S.BETS, later.END)
    finally:
        B.MARKETS, B.HOURS = was
    rates, need = bills.rates(), B.bar(B.tried("saidbefore_again"))
    short = lambda d: {k: round(v, 4) if isinstance(v, float) else v for k, v in B.judge(d, rates, need=need).items() if k in ("bets", "won", "paid", "ahead")}
    print("::notice::CHECK new months with history", short(new), "price alone", short(plain_new), "| old months with history", short(old), "price alone", short(plain_old), "| both in", new.event.nunique(), "and", old.event.nunique(), "speeches")

    def test(opened):
        alone, res = B.judge(new, rates, 2, need=need), B.judge(pd.concat([new, old]), rates, need=need)
        luck, fresh = res["checks"][1], alone["checks"][1]["got"]
        luck["ok"] = bool(luck["ok"] and fresh <= .05 and alone["ahead"] > 0)
        return res | {"kind": "bets", "unit": "bets", "from": str(new["at"].min())[:10], "levels": {"0": B.level(new), "1": B.level(old)}, "alone": {"bets": len(new), "luck": fresh, "won": alone["won"], "paid": alone["paid"]}, "sealed": None, "line": []}
    publish("saidbefore_again", "What they said last time, on new months", ["New months, November 2025 to March 2026", "First look, April to December 2026"], "Average gain on a question that pays $1, after fees", test)


if __name__ == "__main__":
    main()
