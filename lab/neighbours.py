"""Prediction markets: one answer out of line with its neighbours.

Written down on 24 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Question            Any question asked as a ladder: above 60, above 65, above 70. The chances must fall step by step, and usually do so smoothly.
Research            Market makers such as Susquehanna and Citadel Securities price a whole ladder at once and trade the step that is out of line, the way options at neighbouring prices are kept in line (Breeden and
                    Litzenberger, 1978). A 2026 study of 766 million Polymarket trades (arXiv 2612.15568) finds prices are worst where little is traded.
Why it might be missed   Most people look at one step, not at the ladder.
Why it might not    The odd step may be the one with news, its neighbours may be old prices, and professional market makers on Kalshi do exactly this all day.
Chance              On the bell curve's scale, a straight line between the step below and the step above, at this step's number. Both must have traded within three hours before 17:00 UTC and be between 3 and 97 cents.
Bet                 At 17:00 UTC, the step furthest out of line in a question if it is 8 cents too cheap after fees, limit leaving 5. Once per question.
Everything else     Prices, fees, checks and hidden months as in bets.py.
"""
import re

import numpy as np
import pandas as pd

from . import bets as B

UP = re.compile(r"\b(above|over|more than|greater than|at least|or more|or above|or higher|exceed)", re.I)
DOWN = re.compile(r"\b(below|under|less than|fewer than|at most|or less|or below|or lower|or fewer)", re.I)


def step(ticker, words):
    """The number on the ladder, for a question of the kind "above X" only."""
    m = re.search(r"-T?(-?\d+(?:\.\d+)?)$", ticker)
    words = words or ""
    return float(m[1]) if m and UP.search(words) and not DOWN.search(words) and " to " not in words else np.nan


def fair(steps, seen):
    """What each step should cost by the two next to it. steps rising, seen the prices. Ends are left out."""
    s, p, out = np.asarray(steps, float), np.asarray(seen, float), np.full(len(steps), np.nan)
    z = np.array([bell_back(q) for q in p])
    for k in range(1, len(s) - 1):
        if .03 <= p[k - 1] <= .97 and .03 <= p[k + 1] <= .97 and p[k - 1] >= p[k + 1] and s[k - 1] < s[k] < s[k + 1]:
            w = (s[k] - s[k - 1]) / (s[k + 1] - s[k - 1])
            out[k] = B.bell(z[k - 1] * (1 - w) + z[k + 1] * w)
    return out


def bell_back(p):
    from statistics import NormalDist
    return NormalDist().inv_cdf(min(max(p, .001), .999))


def table(look, words):
    look = look.assign(step=[step(t, words.get(t)) for t in look.ticker]).dropna(subset=["step"]).sort_values(["event", "at", "step"])
    rows = []
    for (event, at), g in look.groupby(["event", "at"], sort=False):
        if len(g) >= 3:
            rows.append(g.assign(chance=fair(g.step, g.seen)))
    return pd.concat(rows).dropna(subset=["chance"]) if rows else look.assign(chance=np.nan).iloc[:0]


def picks(d):
    """The first day on which a question has a step far enough out of line, and its worst step that day."""
    yes, no = d.chance - d.seen - B.fee(d.seen), d.seen - d.chance - B.fee(d.seen)
    d = d.assign(side=np.where(yes >= no, "yes", "no"), edge=np.maximum(yes, no))
    own = np.where(d.side == "yes", d.chance, 1 - d.chance)
    d["limit"] = own - B.fee(own) - B.KEEP
    d = d[(d.edge >= B.EDGE) & (d.seen >= .05) & (d.seen <= .95)]
    return d.assign(size=-d.edge).sort_values(["at", "size"]).drop_duplicates("event")


def main():
    c = B.prepare()
    look = B.daily_look(c)
    words = c.execute(f"SELECT ticker, coalesce(yes_sub_title, '') || ' ' || coalesce(title, '') AS w FROM '{B.MARKETS}'").df().set_index("ticker").w.to_dict()
    d = table(look, words)
    want = picks(d)
    early = want[want["at"] < B.SPLIT]
    print("CHECK steps with two neighbours", len(d), "| research bets wanted", len(early), "| most common", early.ticker.str.split("-").str[0].value_counts().head(8).to_dict())
    B.run("neighbours", "One step of the ladder out of line", B.fill(c, want), {"Looked too cheap": lambda x: x.side == "yes", "Looked too dear": lambda x: x.side == "no"})


if __name__ == "__main__":
    main()
