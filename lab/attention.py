"""Does a sudden jump in people reading a company's Wikipedia page tell you anything about its stock?

Written down on 23 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Why it might work   People look up what they are thinking of buying. Studies of search traffic found small rises in the two weeks after a jump
                    in attention, fading later.
Signal              A company's page is read at least 3 times as much over 7 days as in a usual week of the 8 weeks before. The page must
                    normally get 100 readers a day. Then nothing more from that company for 60 days.
Trade               Counts come out the day after, so that is day 0. Buy at the close of the next trading day, hold 10 trading days.
                    The stock must trade $10 million a day. Costs 0.1% each way.
Compared with       The 50 stocks most like it that day in trading volume, recent return and jumpiness.
Checks, hidden years  The same as the bosses test: costs, luck (p <= 1%), SPY, eras on 2016 to 2022, then 2023 on, once, only on a pass.
Also shown          Jumps of 1.5 and 6 times. For understanding only.
Known weakness      Companies come from today's Wikidata, so some that disappeared are missing. The lookalikes come from the same list.

Page views: Wikimedia. Which company has which page: Wikidata.
"""
import json
import time
import urllib.error
import urllib.parse
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from skud.alpaca import fetch, keys, sign_in

from . import insiders as L

LEVELS, MAIN, USUAL, QUIET, HOLD, LIQUID, COST = (1.5, 3, 6), 3, 100, 60, 10, 1e7, 0.001
WHO = {"User-Agent": "Skud Research/1.0 (https://github.com/SmaranKudapa/skud)", "Accept": "application/json"}
ASK = """SELECT ?t ?a WHERE { VALUES ?x { wd:Q13677 wd:Q82059 } ?c p:P414 ?s . ?s ps:P414 ?x ; pq:P249 ?t .
         ?a schema:about ?c ; schema:isPartOf <https://en.wikipedia.org/> }"""


def patient(url, tries=5):
    for k in range(tries):
        try:
            return fetch(url, WHO)
        except (urllib.error.URLError, TimeoutError) as e:
            if getattr(e, "code", 0) == 404:
                return None
            if k == tries - 1:
                raise
            time.sleep((60 if getattr(e, "code", 0) == 429 else 5) * (k + 1))


def companies():
    """{ticker: page}. A ticker used by several companies is left out."""
    got = patient("https://query.wikidata.org/sparql?format=json&query=" + urllib.parse.quote(ASK))["results"]["bindings"]
    pages = {}
    for r in got:
        pages.setdefault(r["t"]["value"].strip().upper().replace("-", "."), set()).add(urllib.parse.unquote(r["a"]["value"].split("/wiki/")[1]))
    return {t: p.pop() for t, p in pages.items() if len(p) == 1 and t.replace(".", "").isalpha() and len(t) <= 6}


def views(page, last):
    got = patient("https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/en.wikipedia/all-access/user/"
                  f"{urllib.parse.quote(page, safe='')}/daily/20150701/{last:%Y%m%d}")
    return {r["timestamp"][:8]: r["views"] for r in got["items"]} if got else {}


def jumps(reads, need):
    """reads: days x tickers. The first day each page passes `need` times its usual week, dated a day later, when the count is out."""
    week = reads.rolling(7).sum()
    usual = (reads.rolling(56).sum() / 8).shift(7)
    hit = ((week >= need * usual) & (usual >= 7 * USUAL)).to_numpy()
    out = []
    for j, s in enumerate(reads.columns):
        quiet = -1
        for t in np.flatnonzero(hit[:, j]):
            if t > quiet:
                out.append({"symbol": s, "filed": reads.index[t] + pd.Timedelta(days=1)})
                quiet = t + QUIET
    return pd.DataFrame(out, columns=["symbol", "filed"])


def main():
    last = pd.Timestamp(datetime.now(timezone.utc).date())
    L.CACHE.mkdir(exist_ok=True)
    f = L.CACHE / "views.pkl"
    if f.exists():
        reads = pd.read_pickle(f)
    else:
        part = L.CACHE / "views-so-far.pkl"
        pages, got = pd.read_pickle(part) if part.exists() else (companies(), {})
        print(len(pages), "companies with a page,", len(got), "already here", flush=True)
        try:
            for s in pages:                                                                     # one at a time and slowly: Wikimedia asks bots to go easy
                if s not in got:
                    got[s] = views(pages[s], last)
                    time.sleep(0.4)
        finally:
            pd.to_pickle((pages, got), part)
        reads = pd.DataFrame({s: v for s, v in got.items() if len(v) > 100}, dtype=np.float32)
        reads.index = pd.to_datetime(reads.index)
        reads = reads.sort_index()
        reads.to_pickle(f)
    print(reads.shape[1], "pages with readers,", reads.index[0].date(), "to", reads.index[-1].date(), flush=True)
    host, headers = sign_in(*keys())
    ev, years = {n: jumps(reads, n) for n in LEVELS}, {}
    for y in range(2016, last.year + 1):
        years[y] = ({n: e[e.filed.dt.year == y] for n, e in ev.items()}, *L.prices(y, list(reads.columns), host, headers, last))
        print(y, {n: len(e) for n, e in years[y][0].items()}, "jumps,", years[y][1].shape[1], "stocks with prices", flush=True)
    spy = L.spy_returns(host, headers, last)
    L.publish("attention", "Everyone reading a company's Wikipedia page", ["1.5 times usual", "3 times usual", "6 times usual"],
              "Average gain over similar stocks in the two weeks after, before fees",
              lambda opened: L.experiment(years, spy, opened, LEVELS, MAIN, HOLD, LIQUID, COST))


if __name__ == "__main__":
    main()
