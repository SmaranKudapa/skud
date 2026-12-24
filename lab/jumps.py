"""Prediction markets: does the crowd overreact?

Written down on 24 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Why it might work   News makes people pile in, and in many markets prices swing too far before settling.
Why it might not    In a yes-or-no question a big move is usually somebody learning the answer.
Bet                 Every day at 17:00 UTC, if an answer's price moved 20 cents or more in a day and is now between 10 and 90 cents, bet against the move. Pay
                    at most 2 cents more than the last price. The first time per question only, and the biggest move if there are several.
Everything else     Prices, fees, checks and hidden months as in bets.py.
"""
import numpy as np

from . import bets as B


def main():
    c = B.prepare()
    d = B.daily_look(c, "a.seen BETWEEN .10 AND .90 AND abs(a.seen - b.before) >= .20 - 1e-9")
    d["move"] = d.seen - d.before
    d["side"] = np.where(d.move > 0, "no", "yes")
    d["limit"] = np.where(d.side == "yes", d.seen, 1 - d.seen) + .02
    d = d.assign(size=-d.move.abs()).sort_values(["at", "size"]).drop_duplicates("event")
    got = B.fill(c, d)
    B.run("jumps", "Betting against sudden moves", got, {"Moved 20 to 29 cents": lambda x: x.move.abs() < .295, "30 to 44 cents": lambda x: (x.move.abs() >= .295) & (x.move.abs() < .445), "45 or more": lambda x: x.move.abs() >= .445})


if __name__ == "__main__":
    main()
