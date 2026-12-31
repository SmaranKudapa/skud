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

Filings: SEC insider transactions data sets, collected by get_filings.py. Prices: Alpaca, kept in the runner's private cache.
"""
import gzip
import json
import time
import urllib.error
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from zoneinfo import ZoneInfo
from pathlib import Path

import numpy as np
import pandas as pd

from skud import bills, checks, engine as E
from skud.alpaca import bars, fetch, keys, sign_in
from skud.store import ROOT, now

NEED, WINDOW, LEAST, LOWEST, WAIT, HOLD, LIQUID, COST, LIKE, MOST = 3, 30, 10_000, 3.0, 90, 63, 2e6, 0.0025, 50, 20
SEALED = pd.Timestamp("2023-01-01")
CACHE = ROOT / "cache-lab"
FILINGS = Path(__file__).with_name("filings.json.gz")


# ---------- filings

def load(blob):
    """(purchases by officers and directors, every (ticker, year) that filed) from what get_filings.py collected."""
    got = json.loads(gzip.decompress(blob))
    buys = pd.DataFrame([b for q in got.values() for b in q["buys"]], columns=["cik", "symbol", "filed", "boss", "value", "price", "day"])
    buys["filed"] = pd.to_datetime(buys.filed)
    return buys, {(s, y) for q in got.values() for s, y in q["seen"].items()}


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

def measures(close, dollars):
    """What lookalikes are matched on: daily returns, 60-day return, jumpiness and usual trading volume."""
    P = close.to_numpy(float)
    R = np.full(P.shape, np.nan)
    R[1:] = np.clip(P[1:] / P[:-1] - 1, -0.5, 0.5)
    logs = pd.DataFrame(np.log1p(R))
    return (P, R, logs.rolling(60, min_periods=55).sum().to_numpy(), logs.rolling(60, min_periods=55).std().to_numpy(), dollars.rolling(60, min_periods=55).median().to_numpy())


def lookalikes(m, t, j, liquid, shun=None):
    """Columns of the stocks most like j at the close of day t. shun: True for columns that may not serve."""
    P, _, sixty, jumpy, volume = m
    ok = (volume[t] >= liquid) & np.isfinite(sixty[t]) & np.isfinite(jumpy[t]) & ~np.isnan(P[t])
    X = np.column_stack([np.log(np.where(ok, volume[t], 1)), np.where(ok, sixty[t], 0), np.log(np.where(ok & (jumpy[t] > 0), jumpy[t], 1))])
    X = (X - X[ok].mean(0)) / (X[ok].std(0) + 1e-12)
    gap = np.where(ok, ((X - X[j]) ** 2).sum(1), np.inf)
    gap[j] = np.inf
    if shun is not None:
        gap[shun] = np.inf
    near = np.argsort(gap)[:LIKE]
    return near[np.isfinite(gap[near])]


def trades(events, close, dollars, hold=HOLD, liquid=LIQUID, shun=None):
    """Follows each signal and its lookalikes. shun: names that may not serve as lookalikes. Returns one row per trade: (first day, its daily
    returns, the lookalikes' daily average)."""
    days, cols = close.index, {s: j for j, s in enumerate(close.columns)}
    m = P, R, _, _, volume = measures(close, dollars)
    avoid = None if shun is None else np.asarray(close.columns.isin(shun))
    out, no_price, thin = [], 0, 0
    for s, filed in zip(events.symbol, events.filed):
        t = days.searchsorted(filed, side="right") - 1                                 # last close on or before the filing day
        j = cols.get(s)
        if t < 60 or t + 2 >= len(days) or j is None or np.isnan(P[t, j]):
            no_price += 1
            continue
        if not (volume[t, j] >= liquid):
            thin += 1
            continue
        near = lookalikes(m, t, j, liquid, avoid)
        a, b = t + 2, min(t + 2 + hold, len(days))                                     # bought at the close of t+1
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


def judge(done, days, spy, cost=COST, cash=None, need=.01, strict=False):
    """strict, for tests written from the evening of 31 December 2026 on: luck is asked after one unlucky trade more, as bad as the worst one here and never better than a quarter lost. Sixty takeovers that nearly always
    close, worth nothing on average, passed at 1% in 10% of cases without it, because none of the few that break happened to be among them."""
    lead, own, n = portfolio(done, days, cost)
    idle = None if cash is None else bills.daily(cash, days)
    own = own if idle is None else own + idle * np.maximum(1 - n / MOST, 0)
    on = n > 0
    sure = lead[on]
    if strict and len(sure):
        sure = np.r_[sure, min(-.25, min(float((m - l).sum()) for _, m, l in done)) / n[on].mean()]
    z = float(sure.mean() / sure.std() * len(sure) ** 0.5) if on.sum() > 20 and sure.std() > 0 else 0.0
    two = E.stats(portfolio(done, days, 2 * cost)[1])["yearly"]
    ok, said = checks.beats_spy(own, spy, idle)
    parts = [float(q.mean()) for q in np.array_split(lead[on], 4)] if on.sum() > 4 else [0.0] * 4
    c = [{"check": "costs", "ok": bool(two > 0), "got": two}, {"check": "luck", "ok": bool(checks.tail(z) <= need), "got": checks.tail(z), "z": z, "need": need},
         {"check": "spy", "ok": ok, **said}, {"check": "eras", "ok": sum(q > 0 for q in parts) >= 3, "got": sum(q > 0 for q in parts)}]
    return {"checks": c, "stats": E.stats(own), "spy": E.stats(spy), "z": z}, own


def per_trade(done):
    """Average gain over lookalikes per trade, before costs, with its margin of error."""
    x = np.array([np.prod(1 + m) - np.prod(1 + l) for _, m, l in done])
    return {"n": len(x), "ahead": float(x.mean()) if len(x) else 0.0, "margin": float(2 * x.std() / max(len(x), 1) ** 0.5), "won": float((x > 0).mean()) if len(x) else 0.0}


def experiment(years, spy, opened=None, levels=(1, 2, NEED), main=NEED, hold=HOLD, liquid=LIQUID, cost=COST, cash=None, late=0.05, bar=.01, strict=False):
    """years: {year: ({level: events}, close, dollars, maybe names to shun as lookalikes)}. spy: daily returns as a Series. Sealed years are only touched on a pass. Only the
    main level is tested; the others are there to look at. cash: rates from skud.bills, paid on idle money. late: how small p must be in the hidden years. bar: the same for the
    research years. New experiments pass ranked.bar(id) and strict=True."""
    def run(need, keep):
        done, tally = [], {}
        for y, (ev, close, dollars, *shun) in years.items():
            if keep(y):
                d, t = trades(ev[need], close, dollars, hold, liquid, *shun)
                done += d
                tally = {k: tally.get(k, 0) + v for k, v in t.items()}
        return done, tally
    early, hidden = lambda y: y < SEALED.year, lambda y: y >= SEALED.year
    # A trade opened late in 2022 would run into the hidden years, so it is cut off there.
    trim = lambda done: [(d[d < SEALED], m[d < SEALED], l[d < SEALED]) for d, m, l in done if (d < SEALED).any()]
    said = {}
    for need in levels:
        done, tally = run(need, early)
        said[need] = {**per_trade(trim(done)), **tally}
    done = trim(run(main, early)[0])
    days = spy.index[(spy.index >= f"{min(years)}-01-01") & (spy.index < SEALED)]
    res, own = judge(done, days, spy[days].to_numpy(), cost, cash, bar, strict)
    pts = np.linspace(0, len(days) - 1, 90).astype(int)
    res |= {"levels": said, "from": str(days[0].date()), "line": [round(float(v), 4) for v in np.cumprod(1 + own)[pts]],
            "spy_line": [round(float(v), 4) for v in np.cumprod(1 + spy[days].to_numpy())[pts]], "sealed": opened}
    if all(k["ok"] for k in res["checks"]) and opened is None:
        done, tally = run(main, hidden)
        days = spy.index[spy.index >= SEALED]
        r, _ = judge(done, days, spy[days].to_numpy(), cost, cash, bar, strict)
        res["sealed"] = {**r, **tally, "ok": bool(r["checks"][1]["got"] <= late and r["checks"][2]["ok"]), "at": now()}
    return res


# ---------- getting the data

def today():
    """Today in New York. In the evening it is already tomorrow in UTC, and Alpaca refuses prices that are less than a day old."""
    return pd.Timestamp(datetime.now(ZoneInfo("America/New_York")).date())


def prices(year, symbols, host, headers, last, until=(4, 20)):
    f = CACHE / f"prices-{year}.pkl"
    if f.exists() and year < last.year:
        return pd.read_pickle(f)

    a, b = f"{year - 1}-09-15", min(pd.Timestamp(year + 1, *until), last - pd.Timedelta(days=1)).strftime("%Y-%m-%d")
    asof = min(pd.Timestamp(year, 12, 31), last - pd.Timedelta(days=1)).strftime("%Y-%m-%d")      # who had this ticker back then, not now
    parts = [symbols[i:i + 100] for i in range(0, len(symbols), 100)]
    one = lambda s: bars(fetch, host, headers, symbols=",".join(s), timeframe="1Day", start=a, end=b, asof=asof, adjustment="all")[0]
    rows = {}
    with ThreadPoolExecutor(3) as x:
        for got in x.map(one, parts):
            rows |= {s: {v["t"][:10]: (v["c"], v["c"] * v["v"]) for v in vs} for s, vs in got.items()}
    close = pd.DataFrame({s: {d: v[0] for d, v in r.items()} for s, r in rows.items()}, dtype=np.float32).sort_index()
    dollars = pd.DataFrame({s: {d: v[1] for d, v in r.items()} for s, r in rows.items()}, dtype=np.float32).reindex_like(close)
    close.index = dollars.index = pd.to_datetime(close.index)
    pd.to_pickle((close, dollars), f)
    return close, dollars


def spy_returns(host, headers, last):
    got, _ = bars(fetch, host, headers, symbols="SPY", timeframe="1Day", start="2015-12-01", end=(last - pd.Timedelta(days=1)).strftime("%Y-%m-%d"), adjustment="all")
    return pd.Series({pd.Timestamp(b["t"][:10]): b["c"] for b in got["SPY"]}).pct_change().dropna()


def main():
    last = today()
    CACHE.mkdir(exist_ok=True)
    buys, seen = load(FILINGS.read_bytes())
    print(len(buys), "purchases by bosses,", buys.filed.min().date(), "to", buys.filed.max().date())
    host, headers = sign_in(*keys())
    ev = {n: signals(buys, n) for n in (1, 2, NEED)}
    years, g = {}, np.random.default_rng(0)
    for y in range(2016, last.year + 1):
        mine = {n: e[e.filed.dt.year == y] for n, e in ev.items()}
        # Everyone with two or more bosses buying, and a random 1,500 other companies that filed that year to compare with.
        around = sorted(s for s, year in seen if year == y)
        chosen = sorted(set(mine[2].symbol) | set(mine[NEED].symbol) | set(g.permutation(around)[:1500]))
        mine[1] = mine[1][mine[1].symbol.isin(chosen)]
        years[y] = (mine, *prices(y, chosen, host, headers, last))
        print(y, {n: len(e) for n, e in mine.items()}, "signals,", years[y][1].shape[1], "of", len(chosen), "stocks with prices", flush=True)
    spy = spy_returns(host, headers, last)
    publish("insiders", "Bosses buying their own stock", ["1 boss", "2 bosses", "3 or more"],
            "Average gain over similar stocks in the three months after, before fees", lambda opened: experiment(years, spy, opened))


def publish(id, name, labels, note, test):
    """Runs a test, keeping any earlier look at the hidden years, and saves the result."""
    out = ROOT / "data" / f"lab-{id}.json"
    before = json.loads(out.read_text()) if out.exists() else {}
    res = {"id": id, "name": name, "labels": labels, "note": note, "at": now(), **test(before.get("sealed"))}
    out.write_text(json.dumps(res, indent=1))
    print(json.dumps({k: v for k, v in res.items() if "line" not in k}, indent=1))


if __name__ == "__main__":
    main()
