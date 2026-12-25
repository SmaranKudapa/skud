"""Prediction markets: when several proven winners buy the same answer, is it still cheap half a day later?

Written down on 25 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Question            Every Polymarket question from 2024 to April 2026, except the ones about where a coin's price goes in the next minutes or hours.
Research            "Who Wins and Who Loses in Prediction Markets?" (University of Tokyo, 2026): what the most profitable traders bought came true far more often than its price said. Reichenbach and Walther, "Testing Market
                    Efficiency and Market Selection" (2026): 61 to 85% of the traders who passed a strict test of skill stayed ahead afterwards.
Data                Polymarket-v1 by Time Seventeen (Qin and Yang, arXiv 2606.04217): every trade on the public blockchain with both accounts, cleaned. CC BY-NC 4.0, so for research only. Nothing from it is saved here, only results, and no
                    account is ever named. If this passes, its use with real money needs their permission or the raw blockchain.
Why it might work   Who is good can only be worked out from the full record of a million accounts, and three of them agreeing says more than one.
Why it might not    The same second paper finds that copying a single winner's trade stopped paying within seconds by late 2025. Another public test of following winners lost money.
Proven              Worked out anew at the start of each month, from questions whose last trade was at least 3 days earlier, at a price within 3 cents of the right answer. For each account and question: money made for each dollar traded.
                    At least 25 questions, and an average more than 3 standard errors above zero.
Signal              In one day (the files end a day at 16:00 UTC), at least three proven accounts each put $100 or more, net, on the same answer of a question, and no proven account did so against it.
Bet                 The first price from 12 hours after the end of that day to 24 hours after which somebody really paid for that answer, if from 5 to 95 cents. Once per question, and once per group of questions with only one right answer.
Fees                Kalshi's 7% rule plus one cent, for all years, though Polymarket asked nothing until 2026.
Everything else     Checks and hidden months (from July 2025) as in bets.py.
"""
import os
import shutil

import pandas as pd

from skud.store import ROOT

from . import bets as B
from .hub import files, grab
from .insiders import CACHE

DATA, FIRST, LEAST, T, SIZE, AGREE = "TimeSeventeen/Polymarket-v1", "2024_01_01", 25, 3, 100, 3
HERE = ROOT / "cache-wallets"

# A trade of either answer is turned into the first answer's shares: buying "no" at 11 cents is selling "yes" at 89. The taker gets D x shares, the maker the opposite.
CLEAN = """SELECT hash(condition_id) AS k, {group} AS g, block_timestamp AS t, hash(maker) AS maker, hash(taker) AS taker, D::DOUBLE AS d, p_event AS p, usdc_amount / price AS n, usdc_amount AS v,
           ((winning_outcome_label = outcome_label) = (outcome_seq = 1))::INT AS won, coalesce(category_refined, category) AS subject
           FROM read_parquet('{file}') WHERE resolution_status = 'resolved' AND winning_outcome_label IS NOT NULL AND price > 0 AND price < 1 AND D IN (-1, 1)
           AND market_slug NOT LIKE '%updown%' AND market_slug NOT LIKE '%up-or-down%'"""


def db():
    HERE.mkdir(exist_ok=True)
    c = B.db()
    c.execute(f"SET temp_directory='{HERE}/tmp'")
    return c


def boil(c, day, sources):
    """One day's trades, down to what each account did in each question, and what each side cost when. sources: [(file, has groups)]."""
    c.execute("CREATE OR REPLACE TEMP TABLE x AS " + " UNION ALL ".join(CLEAN.format(file=f, group="hash(neg_risk_market_id)" if many else "hash(condition_id)") for f, many in sources))
    c.execute(f"""COPY (SELECT w, k, sum(q)::DOUBLE AS q, sum(c)::DOUBLE AS c, sum(v)::DOUBLE AS v FROM (SELECT taker AS w, k, d * n AS q, -d * n * p AS c, v FROM x UNION ALL SELECT maker, k, -d * n, d * n * p, v FROM x)
                  GROUP BY ALL) TO '{HERE}/flow-{day}.parquet' (FORMAT parquet, COMPRESSION zstd)""")
    c.execute(f"COPY (SELECT k, any_value(g) AS g, any_value(won) AS won, any_value(subject) AS subject, max(t) AS last, arg_max(p, t) AS p FROM x GROUP BY k) TO '{HERE}/ask-{day}.parquet' (FORMAT parquet)")
    c.execute(f"""COPY (SELECT k, d::INT AS side, arg_min(CASE WHEN d > 0 THEN p ELSE 1 - p END, t) AS paid, min(t) AS t, t // 3600 AS hour FROM x GROUP BY ALL) TO '{HERE}/paid-{day}.parquet' (FORMAT parquet)""")


def collect(c):
    days = {}
    for f in files(DATA):
        folder, name = f.split("/")[0], f.split("/")[-1][:10]
        if folder in ("daily_aligned", "daily_aligned_multi") and name >= FIRST:
            days.setdefault(name, []).append((f, folder.endswith("multi")))
    for i, day in enumerate(sorted(days)):
        if not (HERE / f"paid-{day}.parquet").exists():
            got = [(grab("datasets/" + DATA, f, HERE / f.replace("/", "-")), many) for f, many in days[day]]
            boil(c, day, got)
            for f, _ in got:
                os.unlink(f)
        if i % 100 == 0:
            print(day, flush=True)
    return sorted(days)


def ready(c):
    """asks: one row per question. pairs: what each account made on each question by the end."""
    c.execute(f"""CREATE OR REPLACE TABLE asks AS SELECT k, any_value(g) AS g, any_value(won) AS won, any_value(subject) AS subject, max(last) AS last, arg_max(p, last) AS p FROM '{HERE}/ask-*.parquet' GROUP BY k""")
    c.execute(f"""CREATE OR REPLACE TABLE pairs AS SELECT w, last, (q * won + c) / v AS made FROM (SELECT w, k, sum(q) AS q, sum(c) AS c, sum(v) AS v FROM '{HERE}/flow-*.parquet' GROUP BY ALL) JOIN asks USING (k)
                  WHERE v >= 1 AND abs(p - won) <= .03""")


def proven(c, start):
    """Accounts that had proved themselves by `start` (seconds)."""
    c.execute(f"""CREATE OR REPLACE TEMP TABLE good AS SELECT w FROM pairs WHERE last < {start} - 3 * 86400 GROUP BY w
                  HAVING count(*) >= {LEAST} AND stddev_samp(made) > 0 AND avg(made) / (stddev_samp(made) / sqrt(count(*))) > {T}""")
    return c.execute("SELECT count(*) FROM good").fetchone()[0]


def signals(c, day):
    return c.execute(f"""SELECT k, sum(q > 0)::INT AS up, sum(q < 0)::INT AS down, sum(CASE WHEN q > 0 THEN -c / q ELSE 1 - c / -q END) / count(*) AS theirs FROM '{HERE}/flow-{day}.parquet' JOIN good USING (w)
                         WHERE abs(q) >= 1 AND q * c < 0 AND (CASE WHEN q > 0 THEN -c ELSE -q - c END) >= {SIZE} GROUP BY k
                         HAVING (up >= {AGREE} AND down = 0) OR (down >= {AGREE} AND up = 0)""").df()


def end(day):
    return pd.Timestamp(day.replace("_", "-"), tz="UTC") + pd.Timedelta(hours=16)


def bets(c, days):
    out, month, count = [], None, {}
    for i, day in enumerate(days[:-2]):
        if day[:7] != month:
            month = day[:7]
            count[month] = proven(c, int((pd.Timestamp(month.replace("_", "-") + "-01", tz="UTC") - pd.Timedelta(hours=8)).timestamp()))
        s = signals(c, day)
        if s.empty:
            continue
        at = end(day)
        a, b = int(at.timestamp()) + 12 * 3600, int(at.timestamp()) + 24 * 3600
        c.register("s", s.assign(side=(s.up > 0).map({True: 1, False: -1})))
        near = [f"{HERE}/paid-{x}.parquet" for x in days[i + 1:i + 3]]
        out.append(c.execute(f"""SELECT s.k, s.side, s.theirs, asks.g, asks.won AS yes, asks.subject, asks.last, arg_min(h.paid, h.t) AS paid, min(h.t) AS t FROM s JOIN asks USING (k)
                                 JOIN read_parquet({near}) h ON h.k = s.k AND h.side = s.side AND h.t >= {a} AND h.t < {b} GROUP BY ALL""").df().assign(at=at))
    print("CHECK proven accounts at the start of the month:", {m: n for m, n in count.items() if m[-2:] in ("01", "07")})
    d = pd.concat(out)
    d = d[(d.paid >= .05) & (d.paid <= .95)].sort_values(["at", "t", "k"]).drop_duplicates("k").drop_duplicates("g")
    d["bought"], d["closed"] = pd.to_datetime(d.t, unit="s", utc=True), pd.to_datetime(d["last"], unit="s", utc=True)
    d["won"] = (d.yes == (d.side > 0)).astype(float)
    return d


def cost(p):
    return B.fee(p) + .01


def main():
    c = db()
    days = collect(c)
    ready(c)
    print("CHECK questions", c.execute("SELECT count(*) FROM asks").fetchone()[0], "| accounts x questions", c.execute("SELECT count(*) FROM pairs").fetchone()[0], flush=True)
    d = bets(c, days)
    early = d[d["at"] < B.SPLIT]
    print("CHECK research bets", len(early), "| the winners' own price, before any cost:", round(float((early.won - early.theirs).mean()), 4), "| twelve hours later:", round(float((early.won - early.paid).mean()), 4))
    B.run("wallets", "Follow accounts that have proved themselves", d, {"Sports": lambda x: x.subject.fillna("").str.contains("sport|nba|nfl|mlb|nhl|soccer|tennis|esport", case=False), "Politics": lambda x: x.subject.fillna("").str.contains("politic|election", case=False),
          "Priced under 50 cents": lambda x: x.paid < .5, "Priced over 50 cents": lambda x: x.paid >= .5}, cost=cost)
    shutil.rmtree(HERE)


if __name__ == "__main__":
    main()
