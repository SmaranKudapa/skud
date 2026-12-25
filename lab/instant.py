"""Buying a stock the minute good news about it comes in: does it pay?

Written down on 25 December 2026, before any of this was run. Nothing below may be changed after seeing a result. The practice accounts use the same rule from 28 December.

Why it might work   Prices don't take in all news at once. Lopez-Lira and Tang (2023) found that what a language model thinks of a headline says something about the next day, mostly for smaller companies.
Why it might not    Others are faster. Alpaca's free headlines come in batches, on the hour and the half hour, so most news has been out for some minutes, and much of the move is over.
News       every headline Alpaca gives about one company, except those that only describe a price, and takeovers (the lists in headlines.py)
Good       FinBERT's chance of good minus chance of bad is at least 0.9
Stocks     any US stock at $2 or more that trades at least $5 million a day, averaged over the 20 days before
Buy        at the first price from one full minute after the headline came in. News from outside trading hours, or from the last ten minutes, is bought at 9:31 the next morning. A stock isn't bought again while it is held
Sell       at the close of the next trading day after buying
Costs      0.1% each way
Compared   with SPY from the same minute to the same close
Checks     costs (double). Luck: each day's average lead gets a random sign, 20,000 times, with the bar in ranked.py. SPY: half the money goes into each day's news, evenly. Eras: four parts of the time.
Months     May to October 2026. That is all there is, so a pass here means less than one over many years
Hidden     November and December 2026, opened once and only on a pass: p <= 5% and more than SPY
Also shown sold after half an hour, sold at the same day's close, news from trading hours only, and bad news (0.9 the other way)

Headlines belong to their publisher. They are read and scored, never stored or shown. Prices: Alpaca.
"""
import os
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from zoneinfo import ZoneInfo

import numpy as np
import pandas as pd

from skud import checks
from skud.alpaca import bars, fetch

from . import headlines as H, ranked
from .insiders import publish
from .insurance import luck

HOST, NY, FIRST, SEALED, COST = "https://data.alpaca.markets", ZoneInfo("America/New_York"), "2026-04-30", pd.Timestamp("2026-11-01"), .001


def head():
    return {"APCA-API-KEY-ID": os.environ["ALPACA_NEWS_ID"].strip(), "APCA-API-SECRET-KEY": os.environ["ALPACA_NEWS_SECRET"].strip()}


def when(at, days):
    """The minute at which a headline is acted on. at: UTC time. days: {date: (open, close)} in New York time. None if there is no day left."""
    t = pd.Timestamp(at).tz_convert(NY).ceil("min") + pd.Timedelta(minutes=1)
    for a, b in days:
        if t <= b - pd.Timedelta(minutes=10):
            return max(t, a + pd.Timedelta(minutes=1))
    return None


def daily(names, start, end):
    out = {}
    for i in range(0, len(names), 100):
        out |= H.some(HOST, head(), names[i:i + 100], timeframe="1Day", start=start, end=end, adjustment="split")
    f = lambda k: pd.DataFrame({s: pd.Series({x["t"][:10]: x[k] for x in b}) for s, b in out.items()}).sort_index()
    return f("c"), f("v")


def events(news, marks, days, busy, close):
    """[(symbol, minute, mark)] in order, only stocks that are allowed. busy: dollars a day, known the evening before."""
    out = []
    for x, m in zip(news, marks):
        if abs(m) < H.GOOD:
            continue
        t = when(x["at"], days)
        if t is None or x["symbol"] not in close:
            continue
        d = str(t.date())
        before = close.index.searchsorted(d) - 1
        if before >= 20 and close[x["symbol"]].iloc[before] >= H.CHEAP and busy[x["symbol"]].iloc[before] >= H.BUSY:
            out.append((x["symbol"], t, m))
    return sorted(out, key=lambda e: (e[1], -abs(e[2]), e[0]))


def trades(found, minute, dates, good=True):
    """One row for every buy. minute: {(date, symbol): prices by minute, SPY too}."""
    out, busy = [], {}
    for s, t, m in found:
        d = str(t.date())
        k = dates.index(d)
        if (m > 0) != good or busy.get(s, -1) >= k or k + 1 >= len(dates):
            continue
        b, spy, b2, spy2 = (minute.get(q) for q in ((d, s), (d, "SPY"), (dates[k + 1], s), (dates[k + 1], "SPY")))
        if b is None or b2 is None or spy is None or spy2 is None or t.floor("min") > b.index[-1]:
            continue
        i = b.index.searchsorted(t)
        t0 = b.index[i]
        if t0 - t > pd.Timedelta(minutes=30):
            continue
        now = lambda p, q: float(p.open.iloc[min(p.index.searchsorted(q), len(p) - 1)])
        buy, base, half = now(b, t0), now(spy, t0), t0 + pd.Timedelta(minutes=30)
        row = {"day": d, "end": dates[k + 1], "symbol": s, "hours": t0.time() > pd.Timestamp("09:32").time()}
        for n, p, q in (("half", now(b, half) if half < b.index[-1] else b.close.iloc[-1], now(spy, half) if half < spy.index[-1] else spy.close.iloc[-1]), ("same", b.close.iloc[-1], spy.close.iloc[-1]), ("next", b2.close.iloc[-1], spy2.close.iloc[-1])):
            row[n], row[n + "_spy"] = p / buy - 1, q / base - 1
        out.append(row)
        busy[s] = k + 1
    return pd.DataFrame(out)


def judge(t, spy, need, opened=None):
    """t: the trades. spy: daily returns by date."""
    def test(k, limit):
        lead = (k.next - k.next_spy).groupby(k.day).mean() - 2 * COST
        own = ((k.next - 2 * COST).groupby(k.end).mean() / 2).reindex(spy.index[(spy.index >= k.day.min()) & (spy.index <= k.end.max())]).fillna(0)
        m, p = spy[own.index], luck(lead)
        ok, said = checks.beats_spy(own.to_numpy(), m.to_numpy())
        two, good = float(lead.mean() - 2 * COST), int(sum(v.mean() > 0 for v in np.array_split(lead.to_numpy(), 4)))
        return {"checks": [{"check": "costs", "ok": two > 0, "got": two * 126}, {"check": "luck", "ok": p <= limit, "got": p, "need": limit}, {"check": "spy", "ok": ok, **said}, {"check": "eras", "ok": good >= 3, "got": good}], "a_trade": float((k.next - k.next_spy).mean())}
    early, late = t[t.day < str(SEALED.date())], t[t.day >= str(SEALED.date())]
    res = {**test(early[early.end < str(SEALED.date())], need), "sealed": opened, "from": FIRST}
    if opened is None and all(c["ok"] for c in res["checks"]):
        r = test(late, .05)
        res["sealed"] = {**r, "ok": bool(r["checks"][1]["ok"] and r["checks"][2]["got"] > r["checks"][2]["need"])}
    return res


def gather(last):
    """Everything up to and including the date `last`. Later days are not even fetched."""
    cal = fetch("https://paper-api.alpaca.markets/v2/calendar?" + urllib.parse.urlencode({"start": "2026-03-01", "end": last}), head())
    days = [tuple(pd.Timestamp(f"{c['date']} {c[k]}", tz=NY) for k in ("open", "close")) for c in cal]
    span = [d.strftime("%Y-%m-%d") for d in pd.date_range(FIRST, last)]
    with ThreadPoolExecutor(4) as x:
        news = [n for part in x.map(lambda d: H.stories(HOST, head(), d + "T00:00:00Z", d + "T23:59:59Z"), span) for n in part]
    print(len(news), "headlines", flush=True)
    news = [n for n in news if H.re.fullmatch(r"[A-Z]{1,5}(\.[A-Z])?", n["symbol"]) and not H.PINNED.search(n["title"])]
    close, vol = daily(sorted({n["symbol"] for n in news} | {"SPY"}), "2026-03-01", last)
    busy = (close * vol).rolling(20, min_periods=20).mean()
    big = set(busy.columns[busy.max() >= H.BUSY])
    news = [n for n in news if n["symbol"] in big]
    print(len(news), "about stocks that trade enough", flush=True)
    import torch
    torch.set_num_threads(4)
    found = events(news, H.reader()([n["title"] for n in news]), days, busy, close)
    print(len(found), "strong ones", flush=True)
    dates = [str(a.date()) for a, _ in days]
    want = {}
    for s, t, _ in found:
        k = dates.index(str(t.date()))
        for d in dates[k:k + 2]:
            want.setdefault(d, {"SPY"}).add(s)
    ends = {str(a.date()): (a, b) for a, b in days}

    def day(d):
        a, b = (z.tz_convert("UTC") for z in ends[d])
        got = H.some(HOST, head(), sorted(want[d]), timeframe="1Min", start=a.strftime("%Y-%m-%dT%H:%M:%SZ"), end=(b - pd.Timedelta(minutes=1)).strftime("%Y-%m-%dT%H:%M:%SZ"), adjustment="split")
        return {(d, s): pd.DataFrame({"open": [q["o"] for q in v], "close": [q["c"] for q in v]}, pd.DatetimeIndex([q["t"] for q in v]).tz_convert(NY)) for s, v in got.items() if v}
    minute = {}
    with ThreadPoolExecutor(3) as x:
        for part in x.map(day, sorted(want)):
            minute |= part
    spy = close["SPY"].pct_change().dropna()
    return found, minute, dates, spy


def main():
    need = ranked.bar("instant")

    def test(opened):
        found, minute, dates, spy = gather("2026-10-30")
        good, bad = trades(found, minute, dates), trades(found, minute, dates, False)
        res = judge(good, spy, need, opened)
        if opened is None and all(c["ok"] for c in res["checks"]):
            found, minute, dates, spy = gather("2026-12-24")
            res = judge(trades(found, minute, dates), spy, need)
        see = lambda t, k: {"n": len(t), "ahead": float((t[k] - t[k + "_spy"]).mean())}
        print({k: round(float(good[k].std()), 4) for k in ("half", "same", "next")}, flush=True)
        return {**res, "unit": "trades", "bets": len(good), "levels": {"0": see(good, "next"), "1": see(good, "half"), "2": see(good, "same"), "3": see(good[good.hours], "next"), "4": see(bad, "next")}}
    publish("instant", "The minute good news comes in", ["Sold at the next day's close", "Sold after half an hour", "Sold at the same day's close", "News from trading hours only", "Bad news instead"], "Average lead over SPY per trade, before costs", test)


if __name__ == "__main__":
    main()
