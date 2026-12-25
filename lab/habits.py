"""Prediction markets: does the same question keep being priced wrong the same way?

Written down on 24 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Question            Every question asked again and again, whatever it is about.
Research            A study of 103,003 settled Kalshi questions (Subramanian, "Prediction market efficiency: evidence from Kalshi", 2026) finds prices fair in some subjects and off in others, and that a simple correction learned from the past improves
                    them. Stanford's Bartlett (2026) finds people overpay for "yes" where the answer is mostly "no".
Why it might be missed   Correcting takes the full record of every past question of a kind, and nobody shows it.
Why it might not    A study of Polymarket (arXiv 2612.15568, 2026) finds that such corrections don't beat the price once they are used on new questions.
Learning            For each kind of question (Kalshi's series) and five price bands (5 to 20 cents, 40, 60, 80, 95): how much more or less often than its price "yes" came true, one figure per past question. Only questions
                    settled before the moment of the bet count. That figure is pulled towards zero as if 50 more questions had been priced exactly right.
Bet                 One day after a question opens, if it is still open: price plus the learned error against the price. 4 cents too cheap after fees, limit leaving 2, because learned errors that have been pulled towards zero
                    are small. One answer per question.
Everything else     Prices, fees, checks and hidden months as in bets.py.
"""
import numpy as np
import pandas as pd

from . import bets as B

BANDS, PULL, EDGE, KEEP = [.05, .20, .40, .60, .80, .95], 50, .04, .02


def learned(d):
    """d: ticker, event, series, at, closed, seen, won (yes = 1). Adds the chance as learned from questions of the same kind and price already settled at `at`."""
    d = d[(d.seen >= BANDS[0]) & (d.seen <= BANDS[-1])].copy()
    d["band"] = np.digitize(d.seen, BANDS[1:-1])
    d["off"] = d.won - d.seen
    d["chance"] = np.nan
    for _, g in d.groupby(["series", "band"], sort=False):
        e = g.groupby("event").agg(off=("off", "mean"), closed=("closed", "max")).sort_values("closed")
        total, ends = np.concatenate([[0], np.cumsum(e.off.to_numpy())]), e.closed.to_numpy()
        n = np.searchsorted(ends, g["at"].to_numpy(), side="left")
        d.loc[g.index, "chance"] = np.clip(g.seen.to_numpy() + total[n] / (n + PULL), .01, .99)
    return d


def main():
    c = B.prepare()
    m = c.execute(f"""SELECT ticker, event_ticker AS event, series, open_time + INTERVAL 1 DAY AS "at", close_time AS closed, (result = 'yes')::DOUBLE AS won FROM '{B.MARKETS}'
                      WHERE close_time > open_time + INTERVAL 1 DAY""").df()
    d = m.merge(B.last_price(c, m, hours=24), on=["ticker", "at"])
    d = learned(d)
    print("CHECK questions priced a day after opening", len(d), "| kinds", d.series.nunique())
    want = B.choose(c, d[["ticker", "event", "at", "chance"]], edge=EDGE, keep=KEEP)
    early = want[want["at"] < B.SPLIT]
    print("CHECK research bets wanted", len(early), "| most common", early.ticker.str.split("-").str[0].value_counts().head(8).to_dict())
    B.run("habits", "Kinds of question that are often priced wrong", B.fill(c, want), {"Bet on yes": lambda x: x.side == "yes", "Bet on no": lambda x: x.side == "no"})


if __name__ == "__main__":
    main()
