"""Prediction markets: yes-or-no questions that pay $1 if right. Shared tools for the experiments.

Prices  Every Kalshi trade from June 2021 to January 2026, published by Trevor Stephens and Andrew Becker on Hugging Face (TrevorJS/kalshi-trades,
        CC-BY 4.0). Kalshi's own API is for members' trading only, so it is never used. Nothing from the dataset is saved in this repo: only results.

prepare() boils 154 million trades down to one row per market, hour and side, kept in the runner's private cache.
"""
import io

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
    """Prints how questions are worded and what the data that could answer them looks like. No outcomes."""
    from .doors import ask
    c = prepare()
    pd.set_option("display.width", 250, "display.max_rows", 500, "display.max_colwidth", 110)
    for s in ("HIGHNY", "KXHIGHNY", "KXHIGHAUS", "KXHIGHLAX", "KXRAINNYC", "RAINNYC", "RAINSEA", "TSAW", "KXTSAW", "CPI", "CPICORE", "KXCPI", "KXCPIYOY", "KXCPICORE", "CPIYOY", "KXNETFLIXRANKSHOW", "KXAAAGASW", "HURCAT"):
        d = c.execute(f"""SELECT ticker, title, yes_sub_title, open_time, close_time, volume FROM '{MARKETS}' WHERE series = '{s}' AND event_ticker IN
                          (SELECT event_ticker FROM '{MARKETS}' WHERE series = '{s}' GROUP BY 1 ORDER BY hash(event_ticker) LIMIT 2) ORDER BY ticker""").df()
        print("\n##", s, len(d))
        print(d.head(12).to_string(index=False, header=False))
    page = ask("https://www.tsa.gov/travel/passenger-volumes", 200000)
    i = page.find("<table")
    print("LOOK TSA", page[i:i + 900], len(page), [y for y in range(2019, 2027) if f"passenger-volumes/{y}" in page])
    print("LOOK TSA 2023", (lambda p: p[p.find("<table"):][:700])(ask("https://www.tsa.gov/travel/passenger-volumes/2023", 200000)))
    n = ask("https://www.clevelandfed.org/-/media/files/webcharts/inflationnowcasting/nowcast_month.json", 200000)
    print("LOOK NOWCAST", n[600:4200])
    for st, day in (("KNYC", "2021-08-09"), ("KNYC", "2023-01-09"), ("KMDW", "2024-07-09"), ("KNYC", "2020-08-09")):
        t = ask(f"https://mesonet.agron.iastate.edu/cgi-bin/request/mos.py?station={st}&model=NBS&sts={day}T00:00Z&ets={day}T23:59Z&format=csv", 200000)
        d = pd.read_csv(io.StringIO(t))
        print("LOOK NBS", st, day, d.runtime.unique(), "\n", d[d.runtime == d.runtime.max()][["ftime", "txn", "xnd", "p06", "p12", "tmp"]].head(18).to_string())


if __name__ == "__main__":
    main()
