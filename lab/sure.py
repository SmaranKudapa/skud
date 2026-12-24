"""Prediction markets: do near-certain answers pay?

Written down on 24 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Why it might work   People overpay for long shots. A study of 300,000 Kalshi questions found cheap answers win less often than their price says, and
                    expensive ones a little more (Buergi, Deng and Whelan, 2025).
Why it might not    The gain is tiny and one loss wipes out ten or more wins. The study came out in 2025 and its authors used some of the same years.
Bet                 Every day at 17:00 UTC look at every open question. The first time an answer costs 90 to 97 cents, buy it, at most once per question.
Everything else     Prices, fees, checks and hidden months as in bets.py.
"""
import numpy as np

from . import bets as B


def main():
    c = B.prepare()
    d = B.daily_look(c, "(a.seen >= .90 OR a.seen <= .10)")
    d["side"], d["cost"] = np.where(d.seen >= .5, "yes", "no"), np.maximum(d.seen, 1 - d.seen)
    d = d[d.cost <= .97].sort_values(["at", "cost"]).drop_duplicates("event").assign(limit=.97)
    got = B.fill(c, d)
    got = got[got.paid >= .90]
    B.run("sure", "Near-certain answers", got, {"90 to 92 cents": lambda x: x.paid < .925, "93 to 95 cents": lambda x: (x.paid >= .925) & (x.paid < .955), "96 or 97 cents": lambda x: x.paid >= .955})


if __name__ == "__main__":
    main()
