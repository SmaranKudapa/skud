"""The 1,000 most traded US companies, as the list stood at the start of each year.

A list made today would only hold survivors and look far too good. So each year's list is made from what was known the day before it
starts: every company with insider filings in the year before (SEC, in companies.json.gz), ranked by trading in the last three months. Companies
that later failed or were bought are in it. Their prices stop when they do.

Prices: Alpaca, since 2016, so the first list is for 2017. Finished years are kept in the runner's private cache, never in the repo.
"""
import gzip
import json
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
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


def pull(host, headers, symbols, start, end, asof, timeframe="1Day", adjustment="all"):
    """Daily bars for many names. asof: whoever had the ticker on that day."""
    part = lambda s: bars(fetch, host, headers, symbols=",".join(s), timeframe=timeframe, start=start, end=end, asof=asof, adjustment=adjustment)[0]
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


def pack(tables, f):
    """Plain numbers and text, so it opens whatever is installed."""
    t = tables["close"]
    part = f.with_name(f"part-{f.name}")                                 # a run stopped halfway must not leave half a year behind
    np.savez_compressed(part, days=t.index.strftime("%Y-%m-%d").to_numpy("U10"), names=np.array(list(t.columns), "U12"), **{k: v.reindex(t.index).to_numpy(np.float32) for k, v in tables.items()})
    part.replace(f)


def unpack(f):
    with np.load(f) as z:
        days, names = pd.to_datetime(z["days"]), list(z["names"])
        return {k: pd.DataFrame(z[k], days, names) for k in FIELDS}


def year(y, host, headers, last, now=None):
    """{open, high, low, close, volume, vwap}: the names on year y's list, from 18 months before it to a month after."""
    f, over = CACHE / f"{y}.npz", last > pd.Timestamp(y + 1, 2, 5)
    if over and f.exists():
        return unpack(f)
    g, stop = CACHE / f"names-{y}.json", pd.Timestamp(y + 1, 1, 31)
    end = stop.strftime("%Y-%m-%d") if last > stop else now or (last - pd.Timedelta(days=1)).strftime("%Y-%m-%d")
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
        pack(out, f)
    return out


def years(last=None, now=None):
    """{year: tables} for every list so far, and SPY's daily returns. now: a time to ask prices up to. Without it, up to yesterday."""
    last = last or today()
    host, headers = sign_in(*keys())
    out = {y: year(y, host, headers, last, now) for y in range(FIRST, last.year + 1)}
    spy = table(pull(host, headers, ["SPY"], "2016-01-01", now or (last - pd.Timedelta(days=1)).strftime("%Y-%m-%d"), f"{last.year - 1}-12-31"), "c")["SPY"]
    return out, spy.pct_change().fillna(0)


# ---------- the same list, in the shape every strategy is tested on

class Big:
    """A thousand places, each filled by one company a year at a time. Behaves like a Market everywhere the checks look.
    Rankings are worked out separately for each year, on that year's names only, so nobody can tell who will be on a later list."""

    def __init__(self, tables, spy, sealed_from, cash=None, name="big"):
        """tables: {year: closes}. spy: daily returns."""
        self.name, self.sealed_from, self.cache = name, pd.Timestamp(sealed_from), {}
        first = pd.Timestamp(min(tables), 1, 1)
        days = spy.index[(spy.index >= first) & (spy.index <= max(t.index[-1] for t in tables.values())) & (spy.index.year <= max(tables))]
        self.tables, place = {}, {}
        for y, t in sorted(tables.items()):                              # a company still on the list keeps its place, so staying in it costs nothing
            stay = {c: k for c, k in place.items() if c in t.columns}
            free = iter(sorted(set(range(t.shape[1])) - set(stay.values())))
            stay = {c: k for c, k in stay.items() if k < t.shape[1]}
            place = {c: stay[c] if c in stay else next(free) for c in t.columns}
            self.tables[y] = t[sorted(t.columns, key=place.get)]
        self.spy = spy.reindex(days).to_numpy(float)
        self.cash = np.zeros(len(days)) if cash is None else np.asarray(cash, float)
        N = max(t.shape[1] for t in self.tables.values())
        self.returns, dead = np.zeros((len(days), N)), np.ones((len(days), N), bool)
        self.spans = {}                                                  # {year: (first day, last day + 1)} on which that list is used to decide
        for y, t in self.tables.items():
            a, b = days.searchsorted(pd.Timestamp(y, 1, 1)), days.searchsorted(pd.Timestamp(y + 1, 1, 1))
            self.spans[y] = (a, b)
            r = t.pct_change(fill_method=None).clip(-.95, 3).reindex(days).to_numpy(float)
            lo, hi = a + 2 if y > min(tables) else a, min(b + 2, len(days))      # what is decided on the last two days is earned in the new year
            self.returns[lo:hi, :t.shape[1]], dead[lo:hi, :t.shape[1]] = np.nan_to_num(r[lo:hi]), np.isnan(r[lo:hi])
        alive = np.where(dead, np.nan, self.returns)
        with np.errstate(all="ignore"):
            self.day = np.nan_to_num(np.nanmean(alive, 1)) if len(days) else np.zeros(0)
        self.control = np.where(dead, self.day[:, None], self.returns)      # a random pick must not land on a company that is gone and earn nothing
        self.kind, self.groups = np.repeat(self.day[:, None], N, 1), np.zeros(N, int)
        last = self.tables[max(self.tables)]
        self.prices = pd.DataFrame(np.nan, days, [*last.columns, *(f"-{k}" for k in range(N - last.shape[1]))], dtype=np.float32)      # only its days and names are used

    def yardstick(self):
        return self.spy

    def names(self, t, earning=False):
        """Who sits in each place on day t: for what is decided that day, or for what is earned, which was decided two days before."""
        return list(self.tables[self.prices.index[max(t - 2, 0) if earning else t].year].columns)

    def research(self):
        """The same with the sealed years physically removed."""
        old = {y: t[t.index < self.sealed_from] for y, t in self.tables.items() if pd.Timestamp(y, 1, 1) < self.sealed_from}
        cut = pd.Series(self.spy, self.prices.index)
        cut = cut[cut.index < self.sealed_from]
        return Big(old, cut, self.sealed_from, self.cash[:len(cut)], self.name)

    def part(self, y, make):
        """That year's names as a small market of their own, for working out the rankings."""
        if y not in self.cache:
            self.cache[y] = make(self.tables[y].dropna(axis=0, how="all"), self.name, self.sealed_from)
        if len(self.cache[y].cache) > 20:                                 # a thousand names a table fills the memory quickly
            self.cache[y].cache.clear()
        return self.cache[y]

    def weights(self, decide, make, since=0):
        """decide(market) gives the weights at every close. Each list only counts for its own year. Years that end before day number since are left at zero."""
        W = np.zeros(self.returns.shape)
        for y, (a, b) in self.spans.items():
            if b <= since:
                continue
            p = self.part(y, make)
            w = pd.DataFrame(decide(p, p.prices.index.searchsorted(pd.Timestamp(y, 1, 1))), p.prices.index).reindex(self.prices.index[a:b]).fillna(0).to_numpy()
            W[a:b, :w.shape[1]] = w
        return W


def load(cash_of, until, sealed_from="2023-01-01"):
    """What the runs use. cash_of: days -> daily interest. until: the last finished day, taken from the other prices, so both end together."""
    now = (datetime.now(timezone.utc) - timedelta(minutes=20)).strftime("%Y-%m-%dT%H:%M:%SZ")
    tables, spy = years(now=now)
    m = Big({y: t["close"][t["close"].index <= until] for y, t in tables.items() if pd.Timestamp(y, 1, 1) <= until}, spy[spy.index <= until], sealed_from)
    fresh = np.isfinite(m.tables[max(m.tables)].iloc[-1]).mean()
    if m.prices.index[-1] != until or fresh < .8:
        raise SystemExit(f"Prices for the 1,000 companies aren't in yet for {until.date()}. Waiting for the next run.")
    m.cash = np.asarray(cash_of(m.prices.index), float)
    return m
