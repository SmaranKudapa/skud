"""Prediction markets: yes-or-no questions that pay $1 if right. Shared tools for the experiments.

Prices  Every Kalshi trade from June 2021 to January 2026, published by Trevor Stephens and Andrew Becker on Hugging Face (TrevorJS/kalshi-trades,
        CC-BY 4.0). Kalshi's own API is for members' trading only, so it is never used. Nothing from the dataset is saved in this repo: only results.

prepare() boils 154 million trades down to one row per market, hour and side, kept in the runner's private cache.
"""
import sys

import duckdb
import pandas as pd

from .hub import files, grab
from .insiders import CACHE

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


def main():
    """Prints what kinds of markets there are. Counts only: no outcomes."""
    c = prepare()
    pd.set_option("display.width", 250, "display.max_rows", 500, "display.max_colwidth", 90)
    print("LOOK", c.execute(f"SELECT count(*), min(close_time), max(close_time), sum(volume) FROM '{MARKETS}'").fetchall(), c.execute(f"SELECT count(*) FROM '{HOURS}'").fetchall(), HOURS.stat().st_size, MARKETS.stat().st_size)
    print(c.execute(f"""SELECT series, count(*) AS markets, count(DISTINCT event_ticker) AS events, sum(volume)::BIGINT AS volume, min(close_time)::DATE AS first, max(close_time)::DATE AS last,
                        any_value(title) AS title FROM '{MARKETS}' WHERE NOT regexp_matches(series, 'GAME|MATCH|SPREAD|TOTAL|NFL|NBA|MLB|NHL|NCAA|MVE|UFC|ATP|WTA|EPL|BTC|ETH|SOL|XRP|DOGE|INX|NASDAQ')
                        GROUP BY series HAVING events >= 25 ORDER BY events DESC LIMIT 260""").df().to_string())


if __name__ == "__main__":
    main()
