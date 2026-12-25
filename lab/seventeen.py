"""Repeats the main findings of "Polymarket-v1 Database" (Boka Qin and Rui Yang, Time Seventeen, arXiv 2606.04217, 2026) from their own record of trades, and asks one question they didn't: did the early big trades beat the price they paid?

Data     TimeSeventeen/Polymarket-v1, CC BY-NC 4.0: research only, not for making money. Nothing from it is saved here. The questions with one yes and one no (their "Standard Binary"), without the up-or-down ones.
Repeated 1. Can you tell from the price move alone who was in a hurry, the buyer or the seller? (the "tick rule")
         2. Do cheap answers cost too much and dear ones too little?
         3. Is the first big trade in a question right more often than others? First trade of $100 or more that is also bigger than nine in ten of that question's trades. Questions with at least 30 trades.
Asked    Being right more often is no gain if the price was already higher. So: how often right, less the price paid. Only for trades before July 2025, because the months after that are Skud's hidden ones.
Not a test of a strategy, so it doesn't count as a try.   python -m lab.seventeen
"""
import os
import shutil

import pandas as pd

from skud.store import ROOT

from . import bets as B, wallets as W
from .hub import files, grab

HERE = ROOT / "cache-wallets"
RAW = """CREATE OR REPLACE TEMP TABLE x AS SELECT hash(condition_id) AS k, hash(asset_id) AS a, block_timestamp AS t, file_row_number AS n, price AS q, usdc_amount AS v, D::INT AS d, p_event AS p, (taker_direction = 'BUY') AS buy,
         (winning_outcome_label = outcome_label)::INT AS pays, ((winning_outcome_label = outcome_label) = (outcome_seq = 1))::INT AS won, resolution_status = 'resolved' AND winning_outcome_label IS NOT NULL AS known
         FROM read_parquet('{file}', file_row_number = true) WHERE price > 0 AND price < 1 AND D IN (-1, 1) AND market_slug NOT LIKE '%updown%' AND market_slug NOT LIKE '%up-or-down%'"""


def boil(c, day, file):
    c.execute(RAW.format(file=file))
    c.execute(f"""COPY (WITH m AS (SELECT a, t, n, buy, sign(q - lag(q) OVER (PARTITION BY a ORDER BY t, n)) AS s FROM x),
                  g AS (SELECT buy, last_value(nullif(s, 0) IGNORE NULLS) OVER (PARTITION BY a ORDER BY t, n ROWS UNBOUNDED PRECEDING) AS s FROM m)
                  SELECT sum(((s > 0) = buy)::INT)::BIGINT AS hit, count(*) AS n FROM g WHERE s IS NOT NULL) TO '{HERE}/tick-{day}.parquet' (FORMAT parquet)""")
    c.execute(f"""COPY (SELECT least(floor(q * 10), 9)::INT AS b, sum(q) AS q, sum(pays - q) AS gain, sum((d > 0) = (won = 1))::BIGINT AS hit, count(*) AS n FROM x WHERE known GROUP BY b) TO '{HERE}/dear-{day}.parquet' (FORMAT parquet)""")
    c.execute(f"COPY (SELECT k, floor(ln(v) * 20)::INT AS z, count(*) AS n FROM x WHERE v > 0 GROUP BY ALL) TO '{HERE}/size-{day}.parquet' (FORMAT parquet)")
    # The first trade above any line is always a new record for its question, so only the day's records are kept.
    c.execute(f"""COPY (SELECT k, t, n, v, d, p, won FROM (SELECT *, max(v) OVER (PARTITION BY k ORDER BY t, n ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING) AS top FROM x WHERE known) WHERE v >= 100 AND (top IS NULL OR v > top))
                  TO '{HERE}/record-{day}.parquet' (FORMAT parquet)""")


def answers(c):
    out = {"tick": c.execute(f"SELECT sum(hit) / sum(n), sum(n) FROM '{HERE}/tick-*.parquet'").fetchone(), "right": c.execute(f"SELECT sum(hit) / sum(n), sum(n) FROM '{HERE}/dear-*.parquet'").fetchone(),
           "dear": c.execute(f"SELECT b, sum(q) / sum(n) AS price, sum(gain) / sum(n) AS gain, sum(n) AS n FROM '{HERE}/dear-*.parquet' GROUP BY b ORDER BY b").df()}
    c.execute(f"""CREATE OR REPLACE TEMP TABLE line AS SELECT k, min(z) FILTER (up >= .9 * n) AS z, any_value(n) AS n FROM (SELECT k, z, sum(m) OVER (PARTITION BY k ORDER BY z) AS up, sum(m) OVER (PARTITION BY k) AS n FROM
                  (SELECT k, z, sum(n) AS m FROM '{HERE}/size-*.parquet' GROUP BY ALL)) GROUP BY k""")
    first = c.execute(f"""SELECT arg_min(d, (t, r.n)) AS d, arg_min(p, (t, r.n)) AS p, any_value(won) AS won, min(t) AS t FROM '{HERE}/record-*.parquet' r JOIN line USING (k) WHERE line.n >= 30 AND floor(ln(v) * 20) > line.z GROUP BY k""").df()
    first["right"] = ((first.d > 0) == (first.won == 1)).astype(float)
    first["paid"] = first.p.where(first.d > 0, 1 - first.p)
    return out | {"first": first}


def main(keep=lambda day: True):
    HERE.mkdir(exist_ok=True)
    c = W.db()
    days = [(f, f.split("/")[-1][:10]) for f in files(W.DATA) if f.startswith("daily_aligned/") and keep(f.split("/")[-1][:10])]
    for f, day in days:
        if not (HERE / f"record-{day}.parquet").exists():
            g = grab("datasets/" + W.DATA, f, HERE / "raw.parquet")
            boil(c, day, g)
            os.unlink(g)
    r = answers(c)
    print("DOOR 1. direction guessed from the price move: %.2f%% right on %d trades (the paper: 49.83%% on 202 million)" % (100 * r["tick"][0], r["tick"][1]))
    print("DOOR 2. gain of holding to the end, by price\n" + r["dear"].round(4).to_string())
    f = r["first"]
    print("DOOR 3. first big trades right: %.2f%% of %d (the paper: 52.29%% of 63,076). All trades: %.2f%% (50.18%%)" % (100 * f.right.mean(), len(f), 100 * r["right"][0]))
    e = f[f.t < B.SPLIT.timestamp()]
    gain = e.right - e.paid
    print("DOOR 4. before July 2025: right %.2f%%, average price paid %.2f cents, gain %.2f cents a bet, give or take %.2f, on %d, before any cost" % (100 * e.right.mean(), 100 * e.paid.mean(), 100 * gain.mean(), 100 * gain.std() / len(e) ** .5, len(e)), flush=True)
    shutil.rmtree(HERE)


if __name__ == "__main__":
    main()
