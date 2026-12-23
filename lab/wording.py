"""Do companies that leave their yearly report almost untouched do better than ones that rewrite it?

Written down on 23 December 2026, before any of this was run. Nothing below may be changed after seeing a result.

Why it might work   Lawyers copy last year's report and edit only what they must, so a rewrite can be a quiet warning. "Lazy Prices" (Cohen, Malloy
                    and Nguyen, 2020) found that companies changing least did better for months, because nobody compares the two versions.
Why it might not    The study ends in 2014 and has been widely read since.
Measure             Share of five-word-piece phrases that this year's 10-K and last year's have in common, leaving out numbers.
Signal              Among the most alike fifth. The cut-off comes from the year before, so it was known at the time. Skud never bets against a
                    stock, so it is the unchanged ones that are bought. Only reports filed January to September, so that each trade can finish.
Trade               Buy at the close of the day after filing. Hold 126 trading days. $2 million traded a day. Costs 0.25% each way.
Compared with       The 50 stocks most like it that day in trading volume, recent return and jumpiness.
Checks              costs, luck (p <= 1%), SPY, eras. Reports filed 2016 to 2022.
Hidden years        2023 on, opened once and only on a pass: p <= 5% and the SPY rule again.
Also shown          The middle, and the most rewritten fifth. For understanding only.

Reports: KL3M by the ALEA Institute (CC BY 4.0), from SEC filings. Tickers: ZipLime's earnings calendar (Apache 2.0). Prices: Alpaca.
"""
import json
import os
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from skud.alpaca import keys, sign_in

from . import hub, insiders as L

REPORTS, PIECES, KEEP, HOLD, SINCE = "datasets/alea-institute/kl3m-data-edgar-10-k", 5, 500, 126, "2014-01-01"
LEVELS = ("Rewritten", "In between", "Barely changed")
MIX = np.array([0x9E3779B97F4A7C15, 0xC2B2AE3D27D4EB4F, 0x165667B19E3779F9, 0xD6E8FEB86659FD93, 0xA0761D6478BD642F], np.uint64)


def sketch(tokens, words):
    """A small fingerprint of a report: the 500 lowest hashes of its phrases. words: True for word pieces that contain a letter."""
    t = tokens[words[tokens]].astype(np.uint64)
    if len(t) < 2000:
        return None                                                                         # a stub that points to another document
    h = np.zeros(len(t) - PIECES + 1, np.uint64)
    for k in range(PIECES):
        h = (h ^ (t[k:len(t) - PIECES + 1 + k] + np.uint64(1))) * MIX[k]
        h ^= h >> np.uint64(29)
    return np.unique(h)[:KEEP]


def alike(a, b):
    """Share of phrases two reports have in common, estimated from their fingerprints."""
    both = np.union1d(a, b)[:KEEP]
    return float((np.isin(both, a) & np.isin(both, b)).mean())


def read(job):
    """Fingerprints of every main 10-K document in one file."""
    import pyarrow.compute as pc
    import pyarrow.parquet as pq
    path, wanted, words = job
    here, out = L.CACHE / f"tmp-{os.getpid()}.parquet", []
    f = pq.ParquetFile(hub.grab(REPORTS, path, here))
    for g in range(f.num_row_groups):
        m = f.read_row_group(g, columns=["form", "document_type", "filing_date", "ciks"]).to_pandas()
        ok = m.form.isin(["10-K", "10-K405"]) & (m.document_type == "10-K") & (pd.to_datetime(m.filing_date) >= SINCE)
        ok &= np.array([any(c in wanted for c in x) for x in m.ciks], bool)
        if not ok.any():
            continue
        rows = np.flatnonzero(ok)
        t = f.read_row_group(g, columns=["tokens"]).column("tokens").take(rows)
        for i, r in enumerate(rows):
            s = sketch(pc.list_flatten(t.slice(i, 1)).to_numpy().astype(np.int64), words)
            if s is not None:
                out += [(c, pd.Timestamp(m.filing_date[r]), s) for c in m.ciks[r] if c in wanted]
    here.unlink()
    return out


def pairs(got):
    """How alike each report is to the same company's report about a year earlier."""
    out, by = [], {}
    for cik, day, s in sorted(got, key=lambda x: (x[0], x[1])):
        by.setdefault(cik, []).append((day, s))
    for cik, reports in by.items():
        for (d0, a), (d1, b) in zip(reports, reports[1:]):
            if 270 <= (d1 - d0).days <= 460:
                out.append((cik, d1, alike(a, b)))
    return pd.DataFrame(out, columns=["cik", "filed", "alike"])


def signals(p, year):
    """One year's reports split by last year's cut-offs."""
    before = p.alike[p.filed.dt.year == year - 1]
    low, high = before.quantile(.2), before.quantile(.8)
    e = p[(p.filed.dt.year == year) & (p.filed.dt.month <= 9)]
    return {"Rewritten": e[e.alike <= low], "In between": e[(e.alike > low) & (e.alike < high)], "Barely changed": e[e.alike >= high]}


def main():
    last = pd.Timestamp(datetime.now(timezone.utc).date())
    names = hub.calendar("announcements")[["cik", "announced_date_et", "symbol"]]
    names = names.assign(filed=pd.to_datetime(names.announced_date_et)).sort_values("filed")[["cik", "filed", "symbol"]]
    vocab = json.loads(hub.grab("alea-institute/kl3m-004-128k-cased", "tokenizer.json", L.CACHE / "words.json").read_text())
    vocab = vocab["model"]["vocab"] | {a["content"]: a["id"] for a in vocab.get("added_tokens", [])}
    words = np.zeros(1 << 18, bool)
    for w, i in vocab.items():
        words[i] = any(c.isascii() and c.isalpha() for c in w)
    save = L.CACHE / "fingerprints.pkl"
    for old in L.CACHE.glob("tmp-*"):
        old.unlink()
    done = pd.read_pickle(save) if save.exists() else {}
    wanted, todo = set(names.cik), [f for f in hub.files(REPORTS.removeprefix("datasets/")) if f not in done]
    print(int(words.sum()), "of", len(vocab), "word pieces have letters;", len(todo), "files to read", flush=True)
    with ProcessPoolExecutor(4) as x:
        for f, got in zip(todo, x.map(read, [(f, wanted, words) for f in todo])):
            done[f] = got
    pd.to_pickle(done, save)
    p = pairs([r for v in done.values() for r in v])
    p = pd.merge_asof(p.sort_values("filed"), names, on="filed", by="cik", tolerance=pd.Timedelta(days=200)).dropna(subset=["symbol"])
    print(len(p), "pairs of reports;", p.groupby(p.filed.dt.year).alike.describe()[["count", "25%", "50%", "75%"]].round(2).to_dict("index"), flush=True)
    host, headers = sign_in(*keys())
    spy, years = L.spy_returns(host, headers, last), {}
    for y in range(2016, last.year + 1):
        close, dollars = L.prices(y, sorted(set(p.symbol[p.filed.dt.year == y])), host, headers, last)
        years[y] = (signals(p, y), close, dollars)
        print(y, {k: len(v) for k, v in years[y][0].items()}, "reports,", close.shape[1], "stocks with prices", flush=True)
    L.publish("wording", "Reports that barely changed", list(LEVELS), "Average gain over similar stocks in the six months after, before fees",
              lambda opened: L.experiment(years, spy, opened, levels=LEVELS, main="Barely changed", hold=HOLD))


if __name__ == "__main__":
    main()
