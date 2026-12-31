"""Prediction markets: yes-or-no questions that pay $1 if right. Shared tools for the experiments.

Prices  Every Kalshi trade from June 2021 to January 2026, published by Trevor Stephens and Andrew Becker on Hugging Face (TrevorJS/kalshi-trades,
        CC-BY 4.0). Nothing from the dataset is saved in this repo: only results.

prepare() boils 154 million trades down to one row per market, hour and side, kept in the runner's private cache.

How a bet is counted, the same in every experiment:
  one bet per question     A question often has several answers (six temperature ranges for one day). Only the best-looking one is bought.
  a real price             A bet is filled at a price somebody really paid for that side AFTER the decision, within the next six hours, and only if it is
                           no worse than the limit. If nobody traded that side, there is no bet.
  fees                     Kalshi's: 7% x price x (1 - price) for each $1 question. Checked again at double fees plus one cent.
  held to the end          Every bet is kept until the question is settled.
The checks:
  costs     money left at double fees plus a cent
  luck      at least 100 bets and p <= 1%, stricter as more ideas are tried (see bar), and it must hold two ways: from the daily results, and against 20,000 made-up histories in which every price paid was exactly fair
  cash      earns more on the money tied up than government bills would have
  eras      ahead in at least 3 of 4 equal stretches
  hidden    July 2025 to January 2026, opened once and only on a pass: the same luck bar and the cash rule again
"""
import json
import math

import duckdb
import numpy as np
import pandas as pd

from skud import bills, checks
from skud.store import ROOT

from .hub import files, grab
from .insiders import CACHE, publish

DATA = "datasets/TrevorJS/kalshi-trades"
MARKETS, HOURS = CACHE / "bets-markets.parquet", CACHE / "bets-hours.parquet"
SERIES = "regexp_extract(ticker, '^([^-]+)', 1)"


def db():
    c = duckdb.connect()
    c.execute("SET TimeZone='UTC'; SET memory_limit='10GB'; SET preserve_insertion_order=false")
    c.execute(f"SET temp_directory='{CACHE}/tmp'")
    return c


def prepare():
    CACHE.mkdir(exist_ok=True)
    c = db()
    names = files(DATA.split("/", 1)[1])
    if not MARKETS.exists():
        got = [grab(DATA, n, CACHE / n) for n in names if n.startswith("markets")]
        c.execute(f"""COPY (SELECT ticker, event_ticker, {SERIES} AS series, title, yes_sub_title, result, open_time, close_time, volume FROM read_parquet({[str(g) for g in got]})
                      WHERE volume >= 20 AND result IN ('yes', 'no')) TO '{MARKETS}' (FORMAT parquet, COMPRESSION zstd)""")
        for g in got:
            g.unlink()
    if not HOURS.exists():
        parts = []
        for n in [n for n in names if n.startswith("trades")]:
            f, out = grab(DATA, n, CACHE / n), CACHE / f"part-{n}"
            c.execute(f"""COPY (SELECT ticker, date_trunc('hour', created_time) AS hour, taker_side AS side, arg_min(yes_price, created_time) AS first, arg_max(yes_price, created_time) AS last,
                          sum(count) AS n FROM read_parquet('{f}') t WHERE ticker IN (SELECT ticker FROM '{MARKETS}') GROUP BY ALL) TO '{out}' (FORMAT parquet, COMPRESSION zstd)""")
            f.unlink()
            parts.append(str(out))
            print(n, flush=True)
        # An hour can be split between two files, which are in order of time.
        c.execute(f"""COPY (SELECT ticker, hour, side, arg_min(first, file) AS first, arg_max(last, file) AS last, sum(n)::BIGINT AS n FROM
                      (SELECT *, filename AS file FROM read_parquet({parts}, filename=true)) GROUP BY ALL ORDER BY ticker, hour) TO '{HOURS}' (FORMAT parquet, COMPRESSION zstd)""")
        for p in parts:
            (CACHE / p.split("/")[-1]).unlink()
    return c


SPLIT, WINDOW, NEED, EDGE, KEEP, TRIES = pd.Timestamp("2025-07-01", tz="UTC"), 6, .01, .08, .05, 20000


def bar(tried):
    """The luck needed when `tried` ideas have been tested. Try enough useless ideas and one will look good, so from the 11th on 10% is divided by their number.
    Corrected on 31 December 2026: that is not 1 in 10 over the whole search, as it said here. The shares add up, to about .22 after 33 ideas, before the hidden months have their say. Ideas written since then are judged by fresh.py."""
    return min(NEED, .10 / max(tried, 1))


def tried(id):
    """How many ideas have been tested so far, this one included."""
    from .ranked import place
    return place("questions.json", "queue.txt", id)


def fee(p):
    """For a question that pays $1, at price p."""
    return .07 * p * (1 - p)


def last_price(c, wants, hours=48):
    """The last price before each decision, of either side. wants: ticker, at."""
    c.register("w", wants[["ticker", "at"]].drop_duplicates())
    return c.execute(f"""SELECT w.ticker, w."at", arg_max(last, (hour, n)) / 100.0 AS seen FROM w JOIN '{HOURS}' h ON h.ticker = w.ticker AND h.hour < date_trunc('hour', w."at")
                         AND h.hour >= w."at" - INTERVAL {hours} HOUR GROUP BY ALL""").df()


def fill(c, wants, window=WINDOW):
    """wants: ticker, event, side, at, limit (most to pay, 0 to 1). Adds what was paid, when, and whether it won."""
    w = wants.reset_index(drop=True).reset_index(names="id")
    c.register("w", w[["id", "ticker", "side", "at", "limit"]])
    got = c.execute(f"""SELECT id, arg_min(price, hour) AS paid, min(hour) AS bought FROM (SELECT w.id, h.hour, (CASE WHEN w.side = 'yes' THEN h.first ELSE 100 - h.first END) / 100.0 AS price, w."limit"
                        FROM w JOIN '{HOURS}' h ON h.ticker = w.ticker AND h.side = w.side AND h.hour >= w."at" AND h.hour < w."at" + INTERVAL {window} HOUR AND h.n >= 10)
                        WHERE price <= "limit" + 1e-9 GROUP BY id""").df()
    m = c.execute(f"SELECT ticker, result, close_time AS closed FROM '{MARKETS}' WHERE ticker IN (SELECT ticker FROM w)").df()
    d = w.merge(got, on="id").merge(m, on="ticker")
    d["won"] = (d.result == d.side).astype(float)
    return d[d.bought < d.closed]


def choose(c, table, edge=EDGE, keep=KEEP):
    """table: ticker, event, at, chance (of yes, from the data). Compares with the last price and wants the best answer per question, if it looks at least
    `edge` too cheap after fees. The limit leaves `keep` of that edge."""
    d = table.merge(last_price(c, table), on=["ticker", "at"])
    d = d[(d.seen >= .05) & (d.seen <= .95)]
    yes, no = d.chance - d.seen - fee(d.seen), d.seen - d.chance - fee(d.seen)
    d["side"], d["edge"] = np.where(yes >= no, "yes", "no"), np.maximum(yes, no)
    fair = np.where(d.side == "yes", d.chance, 1 - d.chance)
    d["limit"] = fair - fee(fair) - keep
    return d[d.edge >= edge].sort_values("edge").drop_duplicates("event", keep="last")


def judge(d, rates, seed=0, cost=None, need=NEED):
    """d: one row per bet with paid, won, at, bought, closed. cost: fee per question, if not the usual one."""
    d = d.sort_values("at")
    f = fee(d.paid) if cost is None else cost(d.paid)
    gain = (d.won - d.paid - f).to_numpy()
    day = pd.Series(gain, d.closed.dt.date).groupby(level=0).sum()
    z = float(day.mean() / day.std() * math.sqrt(len(day))) if len(day) > 20 and day.std() > 0 else 0.0
    g, p = np.random.default_rng(seed), d.paid.to_numpy()
    if len(p) > 3000:                                                                       # so many bets add up to a bell curve
        luck = max(checks.tail(z), checks.tail(float(gain.sum() / math.sqrt((p * (1 - p)).sum()))))
    else:
        fair = np.concatenate([((g.random((1000, len(p))) < p) - p).sum(1) for _ in range(TRIES // 1000)]) if len(p) else np.zeros(1)
        luck = max(checks.tail(z), float((1 + (fair >= gain.sum() - 1e-9).sum()) / (1 + len(fair))))
    held = np.maximum((d.closed - d.bought).dt.total_seconds() / 86400, 1).to_numpy() / 365
    stake = d.paid.to_numpy() + f.to_numpy()
    a_year = float(gain.sum() / (stake * held).sum()) if len(d) else 0.0
    days = pd.DatetimeIndex(sorted(set(d["at"].dt.tz_convert(None).dt.normalize())))
    cash = float(bills.daily(rates, days).mean() * 252) if len(days) else 0.0
    parts = [float(q.mean()) for q in np.array_split(gain, 4)] if len(gain) >= 40 else [0.0] * 4
    worse = float((gain - f - .01).sum() / max(stake.sum(), 1e-9))
    pot = np.cumprod(1 + .02 * gain / stake) if len(d) else np.ones(1)
    return {"checks": [{"check": "costs", "ok": worse > 0, "got": worse, "buys": len(d)}, {"check": "luck", "ok": luck <= need and len(d) >= 100, "got": luck, "z": z, "need": need},
                       {"check": "cash", "ok": a_year > cash, "got": a_year, "need": cash}, {"check": "eras", "ok": sum(q > 0 for q in parts) >= 3, "got": sum(q > 0 for q in parts)}],
            "bets": len(d), "won": float(d.won.mean()) if len(d) else 0.0, "paid": float(d.paid.mean()) if len(d) else 0.0, "ahead": float(gain.mean()) if len(d) else 0.0,
            "per_dollar": float(gain.sum() / max(stake.sum(), 1e-9)), "line": [round(float(v), 4) for v in pot[np.linspace(0, len(pot) - 1, 90).astype(int)]]}


def level(d, cost=None):
    f = fee(d.paid) if cost is None else cost(d.paid)
    return {"n": len(d), "ahead": float((d.won - d.paid - f).mean()) if len(d) else 0.0}


def run(id, name, d, groups, note="Average gain on a question that pays $1, after fees", cost=None):
    """d: every filled bet, hidden months included. They are only looked at on a pass. groups: {label: row filter} to show, research months only."""
    rates, early, need = bills.rates(), d[d["at"] < SPLIT], bar(tried(id))

    def test(opened):
        res = {**judge(early, rates, cost=cost, need=need), "kind": "bets", "unit": "bets", "from": str(early["at"].min())[:10], "levels": {str(k): level(early[keep(early)], cost) for k, keep in enumerate(groups.values())},
               "sealed": opened}
        if all(k["ok"] for k in res["checks"]) and opened is None:
            r = judge(d[d["at"] >= SPLIT], rates, 1, cost, need)
            res["sealed"] = {**{k: v for k, v in r.items() if k != "line"}, "ok": bool(r["checks"][1]["ok"] and r["checks"][2]["ok"])}
        return res
    publish(id, name, list(groups), note, test)


def daily_look(c, where="true"):
    """Every open market at 17:00 UTC each day it traded in the three hours before: ticker, event, at, price now and a day earlier."""
    return c.execute(f"""WITH q AS (SELECT ticker, hour, arg_max(last, n) / 100.0 AS p FROM '{HOURS}' GROUP BY ALL),
        a AS (SELECT ticker, date_trunc('day', hour) + INTERVAL 17 HOUR AS "at", arg_max(p, hour) AS seen FROM q WHERE hour(hour) BETWEEN 14 AND 16 GROUP BY ALL),
        b AS (SELECT ticker, date_trunc('day', hour + INTERVAL 7 HOUR) + INTERVAL 41 HOUR AS "at", arg_max(p, hour) AS before FROM q GROUP BY ALL)
        SELECT a.ticker, m.event_ticker AS event, a."at", a.seen, b.before FROM a LEFT JOIN b USING (ticker, "at") JOIN '{MARKETS}' m USING (ticker) WHERE a."at" < m.close_time AND {where}""").df()


def past_errors(errors, at, days, least):
    """Errors already known at `at`, from the last `days` days, or None if there are too few. errors: Series by the time each became known."""
    e = errors[(errors.index < at) & (errors.index >= at - pd.Timedelta(days=days))].to_numpy()
    return e if len(e) >= least else None


def bell(x):
    return .5 * (1 + np.vectorize(math.erf)(np.asarray(x, float) / math.sqrt(2)))


if __name__ == "__main__":
    prepare()
