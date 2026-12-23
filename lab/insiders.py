"""Do company bosses buying their own stock tell you anything?

Written down on 23 December 2026, before any of this was run. Nothing below may be changed after seeing a result; a new version is a new
experiment that counts as another try.

Why it might work   Bosses sell for many reasons, but mostly buy for one. Studies find that several buying at once says more than one alone.
Signal              Three different officers or directors of a company each buy at least $10,000 of its stock on the open market, all reported
                    within 30 days. Owners who are neither officer nor director don't count. Left out: groups where four in five purchases
                    share one price and date, which are share plans rather than decisions, and shares under $3.
Trade               The filing's date is day 0. Buy at the close of the NEXT trading day, so everyone had seen it, and hold 63 trading days.
                    One trade per company per 90 days. The stock must trade $2 million a day. Costs 0.25% each way: these are small companies.
Compared with       The 50 stocks most like it that day in trading volume, recent return and jumpiness. Bosses tend to buy after a fall, and
                    fallen stocks often bounce anyway. That bounce must not be mistaken for the bosses knowing something.
Checks              costs (money left at double costs), luck (daily gain over lookalikes, p <= 1%), SPY (skud's usual rule, at most 1/20 of the
                    money per trade), eras (ahead in 3 of 4 stretches). Years 2016 to 2022.
Hidden years        2023 on, opened once and only if everything above passes: p <= 5% and the SPY rule again.
Also shown          The same for one boss and for two. This is for understanding only and cannot pass anything.

Filings: SEC insider transactions data sets. Prices: Alpaca, kept in the runner's private cache.
"""
import gzip
import io
import json
import re
import time
import urllib.error
import urllib.request
import zipfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from skud import checks, engine as E
from skud.alpaca import bars, fetch, keys, sign_in
from skud.store import ROOT, now

NEED, WINDOW, LEAST, LOWEST, WAIT, HOLD, LIQUID, COST, LIKE, MOST = 3, 30, 10_000, 3.0, 90, 63, 2e6, 0.0025, 50, 20
SEALED = pd.Timestamp("2023-01-01")
CACHE, OUT = ROOT / "cache-lab", ROOT / "data" / "lab-insiders.json"
SEC = "https://www.sec.gov/files/{}/data/insider-transactions-data-sets/{}_form345.zip"     # the folder changed in mid 2026


# ---------- filings

def read_quarter(blob):
    """(purchases by officers and directors, every (symbol, filing day) that filed a form 4)"""
    z = zipfile.ZipFile(io.BytesIO(blob))
    names = {n.split("/")[-1].upper(): n for n in z.namelist()}

    def table(name, cols):
        t = pd.read_csv(z.open(names[name + ".TSV"]), sep="\t", dtype=str, usecols=lambda c: c.upper() in cols, quoting=3, on_bad_lines="skip")
        return t.rename(columns=str.upper)
    sub = table("SUBMISSION", {"ACCESSION_NUMBER", "FILING_DATE", "DOCUMENT_TYPE", "ISSUERCIK", "ISSUERTRADINGSYMBOL"})
    sub = sub[sub.DOCUMENT_TYPE.str.strip() == "4"].copy()
    sub["symbol"] = sub.ISSUERTRADINGSYMBOL.fillna("").str.upper().str.strip().str.replace("-", ".", regex=False)
    sub = sub[sub.symbol.str.fullmatch(r"[A-Z]{1,5}(\.[A-Z])?") & ~sub.symbol.isin(["NONE", "NA", "N.A", "NULL"])]
    sub["filed"] = pd.to_datetime(sub.FILING_DATE, format="%d-%b-%Y", errors="coerce")
    own = table("REPORTINGOWNER", {"ACCESSION_NUMBER", "RPTOWNERCIK", "RPTOWNER_RELATIONSHIP"})
    own = own[own.RPTOWNER_RELATIONSHIP.fillna("").str.upper().str.contains("OFFICER|DIRECTOR")]
    own = own.sort_values("RPTOWNERCIK").drop_duplicates("ACCESSION_NUMBER")             # a joint filing is one decision
    tr = table("NONDERIV_TRANS", {"ACCESSION_NUMBER", "TRANS_DATE", "TRANS_CODE", "TRANS_SHARES", "TRANS_PRICEPERSHARE", "TRANS_ACQUIRED_DISP_CD"})
    tr = tr[(tr.TRANS_CODE == "P") & (tr.TRANS_ACQUIRED_DISP_CD == "A")].copy()
    tr["price"] = pd.to_numeric(tr.TRANS_PRICEPERSHARE, errors="coerce")
    tr["value"] = tr.price * pd.to_numeric(tr.TRANS_SHARES, errors="coerce")
    tr = tr.dropna(subset=["value"]).groupby("ACCESSION_NUMBER").agg(value=("value", "sum"), price=("price", "median"), day=("TRANS_DATE", "first")).reset_index()
    b = tr[tr.value >= LEAST].merge(own, on="ACCESSION_NUMBER").merge(sub, on="ACCESSION_NUMBER").dropna(subset=["filed"])
    b = b.rename(columns={"ISSUERCIK": "cik", "RPTOWNERCIK": "boss"})[["cik", "symbol", "filed", "boss", "value", "price", "day"]]
    return b, sub[["symbol", "filed"]].dropna().drop_duplicates("symbol")


def signals(buys, need):
    """The day each company first has `need` different bosses buying within the window, then nothing more from it for WAIT days."""
    out = []
    for cik, g in buys.sort_values("filed").groupby("cik", sort=False):
        quiet = pd.Timestamp.min
        for day in g.filed.drop_duplicates():
            if day < quiet:
                continue
            w = g[(g.filed <= day) & (g.filed > day - pd.Timedelta(days=WINDOW))]
            if w.boss.nunique() < need:
                continue
            same = w.groupby(["price", "day"]).size().max() / len(w)
            if w.price.iloc[-1] < LOWEST or (need > 1 and same >= 0.8):
                continue
            out.append({"symbol": w.symbol.iloc[-1], "filed": day})
            quiet = day + pd.Timedelta(days=WAIT)
    return pd.DataFrame(out, columns=["symbol", "filed"])


# ---------- the test

def trades(events, close, dollars):
    """Follows each signal and its lookalikes. Returns one row per trade: (first day, its daily returns, the lookalikes' daily average)."""
    days, cols = close.index, {s: j for j, s in enumerate(close.columns)}
    P = close.to_numpy(float)
    R = np.full(P.shape, np.nan)
    R[1:] = np.clip(P[1:] / P[:-1] - 1, -0.5, 0.5)
    logs = pd.DataFrame(np.log1p(np.where(np.isnan(R), np.nan, R)))
    sixty, jumpy = logs.rolling(60, min_periods=55).sum().to_numpy(), logs.rolling(60, min_periods=55).std().to_numpy()
    volume = dollars.rolling(60, min_periods=55).median().to_numpy()
    out, no_price, thin = [], 0, 0
    for s, filed in zip(events.symbol, events.filed):
        t = days.searchsorted(filed, side="right") - 1                                 # last close on or before the filing day
        j = cols.get(s)
        if t < 60 or t + 2 >= len(days) or j is None or np.isnan(P[t, j]):
            no_price += 1
            continue
        if not (volume[t, j] >= LIQUID):
            thin += 1
            continue
        ok = (volume[t] >= LIQUID) & np.isfinite(sixty[t]) & np.isfinite(jumpy[t]) & ~np.isnan(P[t])
        X = np.column_stack([np.log(np.where(ok, volume[t], 1)), np.where(ok, sixty[t], 0), np.log(np.where(ok & (jumpy[t] > 0), jumpy[t], 1))])
        X = (X - X[ok].mean(0)) / (X[ok].std(0) + 1e-12)
        gap = np.where(ok, ((X - X[j]) ** 2).sum(1), np.inf)
        gap[j] = np.inf
        near = np.argsort(gap)[:LIKE]
        near = near[np.isfinite(gap[near])]
        a, b = t + 2, min(t + 2 + HOLD, len(days))                                     # bought at the close of t+1
        mine = R[a:b, j]
        alive = ~np.isnan(mine)
        end = len(mine) if alive.all() else int(np.argmin(alive))                       # no more prices: taken over or gone, out at the last one
        if end == 0 or len(near) < 10:
            no_price += 1
            continue
        like = R[a:a + end][:, near]
        out.append((days[a:a + end], mine[:end], np.nanmean(like, axis=1)))
    return out, {"signals": len(events), "no_price": no_price, "thin": thin, "trades": len(out)}


def portfolio(done, days, cost=COST):
    """Daily results of holding every open trade: (gain over lookalikes, the portfolio's own return), both after costs."""
    at = {d: k for k, d in enumerate(days)}
    lead, own, n = np.zeros(len(days)), np.zeros(len(days)), np.zeros(len(days))
    for d, mine, like in done:
        fee, inside = 2 * cost / len(d), np.array([x in at for x in d])                    # a trade can outlive the last day counted
        k = [at[x] for x in d[inside]]
        lead[k] += (mine - like - fee)[inside]
        own[k] += mine[inside] - fee
        n[k] += 1
    return np.divide(lead, n, out=np.zeros_like(lead), where=n > 0), own / np.maximum(n, MOST), n


def judge(done, days, spy):
    lead, own, n = portfolio(done, days)
    on = n > 0
    z = float(lead[on].mean() / lead[on].std() * on.sum() ** 0.5) if on.sum() > 20 and lead[on].std() > 0 else 0.0
    two = E.stats(portfolio(done, days, 2 * COST)[1])["yearly"]
    ok, said = checks.beats_spy(own, spy)
    parts = [float(q.mean()) for q in np.array_split(lead[on], 4)] if on.sum() > 4 else [0.0] * 4
    c = [{"check": "costs", "ok": bool(two > 0), "got": two}, {"check": "luck", "ok": bool(checks.tail(z) <= 0.01), "got": checks.tail(z), "z": z},
         {"check": "spy", "ok": ok, **said}, {"check": "eras", "ok": sum(q > 0 for q in parts) >= 3, "got": sum(q > 0 for q in parts)}]
    return {"checks": c, "stats": E.stats(own), "spy": E.stats(spy), "z": z}, own


def per_trade(done):
    """Average gain over lookalikes per trade, before costs, with its margin of error."""
    x = np.array([np.prod(1 + m) - np.prod(1 + l) for _, m, l in done])
    return {"n": len(x), "ahead": float(x.mean()) if len(x) else 0.0, "margin": float(2 * x.std() / max(len(x), 1) ** 0.5), "won": float((x > 0).mean()) if len(x) else 0.0}


def experiment(years, spy, opened=None):
    """years: {year: ({1: events, 2: events, 3: events}, close, dollars)}. spy: daily returns as a Series. Sealed years are only touched on a pass."""
    def run(need, keep):
        done, tally = [], {}
        for y, (ev, close, dollars) in years.items():
            if keep(y):
                d, t = trades(ev[need], close, dollars)
                done += d
                tally = {k: tally.get(k, 0) + v for k, v in t.items()}
        return done, tally
    early, late = lambda y: y < SEALED.year, lambda y: y >= SEALED.year
    # A trade opened late in 2022 would run into the hidden years, so it is cut off there.
    trim = lambda done: [(d[d < SEALED], m[d < SEALED], l[d < SEALED]) for d, m, l in done if (d < SEALED).any()]
    levels = {}
    for need in (1, 2, NEED):
        done, tally = run(need, early)
        done = trim(done)
        levels[need] = {**per_trade(done), **tally}
    days = spy.index[(spy.index >= f"{min(years)}-01-01") & (spy.index < SEALED)]
    res, own = judge(done, days, spy[days].to_numpy())
    pts = np.linspace(0, len(days) - 1, 90).astype(int)
    res |= {"levels": levels, "from": str(days[0].date()), "line": [round(float(v), 4) for v in np.cumprod(1 + own)[pts]],
            "spy_line": [round(float(v), 4) for v in np.cumprod(1 + spy[days].to_numpy())[pts]], "sealed": opened}
    if all(k["ok"] for k in res["checks"]) and opened is None:
        done, tally = run(NEED, late)
        days = spy.index[spy.index >= SEALED]
        r, _ = judge(done, days, spy[days].to_numpy())
        res["sealed"] = {**r, **tally, "ok": bool(r["checks"][1]["got"] <= 0.05 and r["checks"][2]["ok"]), "at": now()}
    return res


# ---------- getting the data

def download(last):
    CACHE.mkdir(exist_ok=True)
    # What the SEC asks automated tools to send: https://www.sec.gov/os/accessing-edgar-data
    who = {"User-Agent": "Skud Research SmaranKudapa@users.noreply.github.com", "Accept-Encoding": "gzip, deflate", "Host": "www.sec.gov"}
    buys, seen = [], []
    for y in range(2015, last.year + 1):
        for q in range(1, 5):
            tag = f"{y}q{q}"
            f = CACHE / f"{tag}.pkl"
            if y == 2015 and q < 4 or pd.Timestamp(y, 3 * q, 1) > last:
                continue
            if not f.exists():
                try:
                    with urllib.request.urlopen(urllib.request.Request(SEC.format("structureddata" if tag < "2026q2" else "datastandardsinnovation", tag), headers=who), timeout=120) as r:
                        blob = r.read()
                        pd.to_pickle(read_quarter(gzip.decompress(blob) if r.headers.get("Content-Encoding") == "gzip" else blob), f)
                except urllib.error.HTTPError as e:
                    if e.code == 404 and y >= last.year - 1:
                        print(tag, "isn't out yet")
                        continue
                    said = e.read()[:3000].decode("utf8", "ignore")
                    raise SystemExit(f"The SEC answered {e.code} for {tag}: " + " ".join(re.sub(r"<[^>]+>|\s+", " ", said).split())[:600])
                time.sleep(0.5)
            b, s = pd.read_pickle(f)
            print(tag, len(b), "purchases by bosses,", len(s), "companies filing")
            buys.append(b)
            seen.append(s)
    return pd.concat(buys), pd.concat(seen)


def prices(year, symbols, host, headers, last):
    f = CACHE / f"prices-{year}.pkl"
    if f.exists() and year < last.year:
        return pd.read_pickle(f)

    def get(url, h, form=None):
        for k in range(6):
            try:
                return fetch(url, h, form)
            except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError) as e:
                if getattr(e, "code", 429) not in (429, 500, 502, 503, 504) or k == 5:
                    raise
                time.sleep(3 * (k + 1))
    a, b = f"{year - 1}-09-15", min(pd.Timestamp(year + 1, 4, 20), last - pd.Timedelta(days=1)).strftime("%Y-%m-%d")
    asof = min(pd.Timestamp(year, 12, 31), last - pd.Timedelta(days=1)).strftime("%Y-%m-%d")      # who had this ticker back then, not now
    parts = [symbols[i:i + 100] for i in range(0, len(symbols), 100)]
    one = lambda s: bars(get, host, headers, symbols=",".join(s), timeframe="1Day", start=a, end=b, asof=asof, adjustment="all")[0]
    rows = {}
    with ThreadPoolExecutor(3) as x:
        for got in x.map(one, parts):
            rows |= {s: {v["t"][:10]: (v["c"], v["c"] * v["v"]) for v in vs} for s, vs in got.items()}
    close = pd.DataFrame({s: {d: v[0] for d, v in r.items()} for s, r in rows.items()}, dtype=np.float32).sort_index()
    dollars = pd.DataFrame({s: {d: v[1] for d, v in r.items()} for s, r in rows.items()}, dtype=np.float32).reindex_like(close)
    close.index = dollars.index = pd.to_datetime(close.index)
    pd.to_pickle((close, dollars), f)
    return close, dollars


def main():
    last = pd.Timestamp(datetime.now(timezone.utc).date())
    buys, seen = download(last)
    host, headers = sign_in(*keys())
    ev = {n: signals(buys, n) for n in (1, 2, NEED)}
    years, g = {}, np.random.default_rng(0)
    for y in range(2016, last.year + 1):
        mine = {n: e[e.filed.dt.year == y] for n, e in ev.items()}
        # Everyone with two or more bosses buying, and a random 1,500 other companies that filed that year to compare with.
        around = sorted(set(seen.symbol[seen.filed.dt.year == y]))
        chosen = sorted(set(mine[2].symbol) | set(mine[NEED].symbol) | set(g.permutation(around)[:1500]))
        mine[1] = mine[1][mine[1].symbol.isin(chosen)]
        years[y] = (mine, *prices(y, chosen, host, headers, last))
        print(y, {n: len(e) for n, e in mine.items()}, "signals,", years[y][1].shape[1], "of", len(chosen), "stocks with prices", flush=True)
    got, _ = bars(fetch, host, headers, symbols="SPY", timeframe="1Day", start="2015-12-01", end=(last - pd.Timedelta(days=1)).strftime("%Y-%m-%d"), adjustment="all")
    spy = pd.Series({pd.Timestamp(b["t"][:10]): b["c"] for b in got["SPY"]}).pct_change().dropna()
    before = json.loads(OUT.read_text()) if OUT.exists() else {}
    res = {"id": "insiders", "name": "Bosses buying their own stock", "at": now(), **experiment(years, spy, before.get("sealed"))}
    OUT.write_text(json.dumps(res, indent=1))
    (ROOT / "site" / "lab.json").write_text(json.dumps([res], separators=(",", ":")))
    print(json.dumps({k: v for k, v in res.items() if "line" not in k}, indent=1))


if __name__ == "__main__":
    main()
