"""The 1,000 most traded US companies, as the list stood at the start of each year.

A list made today would only hold survivors and look far too good. So each year's list is made from what was known the day before it
starts: every company with insider filings in the year before (SEC, in companies.json.gz), ranked by trading in the last three months. Companies
that later failed or were bought are in it. Their prices stop when they do.

Prices: Alpaca, since 2016, so the first list is for 2017. Finished years are kept in the runner's private cache, never in the repo.
"""
import gzip
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from .alpaca import bars, fetch, keys, sign_in
from .store import ROOT

FIRST, COUNT, LOWEST = 2017, 1000, 5.0
CACHE = ROOT / "cache-big"
SEEN = Path(__file__).with_name("companies.json.gz")
FIELDS = {"open": "o", "high": "h", "low": "l", "close": "c", "volume": "v", "vwap": "vw"}


def today():
    return pd.Timestamp(datetime.now(ZoneInfo("America/New_York")).date())


def table(got, field):
    d = pd.DataFrame({s: {b["t"][:10]: b[field] for b in v} for s, v in got.items()}, dtype=np.float32).sort_index()
    d.index = pd.to_datetime(d.index)
    return d


def pull(host, headers, symbols, start, end, asof):
    """Daily bars for many names. asof: whoever had the ticker on that day."""
    part = lambda s: bars(fetch, host, headers, symbols=",".join(s), timeframe="1Day", start=start, end=end, asof=asof, adjustment="all")[0]
    out = {}
    with ThreadPoolExecutor(3) as x:
        for got in x.map(part, [symbols[i:i + 100] for i in range(0, len(symbols), 100)]):
            out |= got
    return out


def rank(close, volume):
    """Names by usual dollars traded a day, busiest first. Leaves out cheap ones and any that didn't trade at the end."""
    dollars = (close * volume).median().where((close.iloc[-1] >= LOWEST) & (close.notna().sum() >= 0.8 * len(close)))
    return list(dollars.dropna().sort_values(ascending=False).index)


def choose(got, count=COUNT):
    return rank(table(got, "c"), table(got, "v"))[:count]


def year(y, host, headers, last):
    """{open, high, low, close, volume, vwap}: the names on year y's list, from 18 months before it to a month after."""
    f, over = CACHE / f"{y}.pkl", last > pd.Timestamp(y + 1, 2, 5)
    if over and f.exists():
        return pd.read_pickle(f)
    g, end = CACHE / f"names-{y}.json", min(last - pd.Timedelta(days=1), pd.Timestamp(y + 1, 1, 31)).strftime("%Y-%m-%d")
    if g.exists():
        names = json.loads(g.read_text())
    else:
        seen = {int(k): v for k, v in json.loads(gzip.decompress(SEEN.read_bytes())).items()}
        names = choose(pull(host, headers, seen[min(y - 1, max(seen))], f"{y - 1}-10-01", f"{y - 1}-12-31", f"{y - 1}-12-31"))
        if len(names) < 0.9 * COUNT:
            raise SystemExit(f"Only {len(names)} names for {y}. Refusing to test on that.")
        CACHE.mkdir(exist_ok=True)
        g.write_text(json.dumps(names))
    got = pull(host, headers, names, max(f"{y - 2}-07-01", "2016-01-01"), end, f"{y - 1}-12-31")
    out = {k: table(got, v).reindex(columns=names) for k, v in FIELDS.items()}
    if over:
        pd.to_pickle(out, f)
    return out


def years(last=None):
    """{year: tables} for every list so far, and SPY's daily returns."""
    last = last or today()
    host, headers = sign_in(*keys())
    out = {y: year(y, host, headers, last) for y in range(FIRST, last.year + 1)}
    spy = table(pull(host, headers, ["SPY"], "2016-01-01", (last - pd.Timedelta(days=1)).strftime("%Y-%m-%d"), None or f"{last.year}-01-02"), "c")["SPY"]
    return out, spy.pct_change().fillna(0)
