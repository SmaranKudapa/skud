"""How would a life do on average, and not just the one that happens to be running? Every kind of life is started on many past days and followed. Written down on 26 December 2026, before any of it was run.

This tests no new idea and lets nothing pass. It only shows how much of a life is luck. No hidden time is touched: stocks stop at the end of 2022, Kalshi's questions in June 2025, news at the end of October 2026.

Stocks    a year each, started every fifth trading day, 2009 to 2022
  skud    70% in up to 20 strategies, chosen anew each year from earlier years only (team.py), out of ideas that were random or published. The ones it holds today can't be used: they were kept BECAUSE they did well in these very years.
          30% in the near misses. top: the first three of each year's choice. steady: half SPY
  near    SPY, long bonds for the last three days of a month, the month-end pick, and sharp dips. Split-off companies and December's dumped stocks are left out: their prices are too patchy that far back. These ideas were kept because
          they came close on these same years, so this one looks better than it is
News      full, quick and bad with the rules of skud/lives.py, minute by minute, May to October 2026, which is all the news there is for free. 0.1% off for every order, as in instant.py. A year is put together from random weeks of it
  monkey  random stocks out of those that were in the news in these months, as many as full buys, close to close
  mix     half skud, half full, each drawn from its own time
Kalshi    three months each, started every third day, with the very code that bets now (stakes.py, climb.py) on past rain in New York, highs in eight cities, airport passengers and mortgage rates. Paid is what a side cost
          in the first hour after the decision in which anybody traded, and never for more contracts than changed hands in that hour. If only the other side was bought, the usual gap between the two is added. No bet if nobody traded.
          The forecaster can't be replayed: it would know how things turned out. There were fewer questions a day then than now
  From $5 all nine ways, without starting over. What it learns, it learns within its three months

Corrected the same day after the first run: at first a side could only be bought if somebody else bought that very side soon after. Those who did often knew something, so even the monkey came out even, although it must lose about what
          the fees cost. Now it only takes a trade on either side. The monkey is the check: it should lose, about as much as it pays in fees.

Shown     the average, the middle one, what one in ten falls short of or beats, how many end early (30% lost, or below $1), and how far off the average may be: twice its error, counting only time that doesn't overlap. For Kalshi also the average of the newest
          year of starts, because the crowd learns: what paid in 2022 needn't pay now.

python -m lab.replay stocks|news|kalshi
"""
import json
import math
import sys

import numpy as np
import pandas as pd

from skud.store import ROOT, now

YEAR, MONTHS3, COST, LOST, NEW = 252, 90, .001, .70, "2024-04-01"


def say(ends, whole, start, over=None):
    """ends: what each life was worth at the end. whole: how many of them don't overlap."""
    e = np.asarray(ends, float)
    return {"average": round(float(e.mean()), 2), "middle": round(float(np.median(e)), 2), "low": round(float(np.quantile(e, .1)), 2), "high": round(float(np.quantile(e, .9)), 2), "ahead": round(float((e > start).mean()), 3),
            "give": round(float(2 * e.std() / math.sqrt(max(whole, .25))), 2), "lives": len(e), "over": None if over is None else round(float(np.mean(over)), 3)}


def live(paths, start=10000):
    """paths: daily returns, one row a life. A life that has lost 30% sells and stays there. Gives (ends, which ended early)."""
    v = np.cumprod(1 + np.asarray(paths), 1)
    dead = v < LOST
    over = dead.any(1)
    return np.where(over, v[np.arange(len(v)), dead.argmax(1)], v[:, -1]) * start, over


def windows(r, step=5):
    return np.lib.stride_tricks.sliding_window_view(np.asarray(r), YEAR)[::step]


def weeks(r, g, n=4000):
    """Years put together from random weeks."""
    a = g.integers(0, len(r) - 4, (n, YEAR // 5 + 1))
    return np.asarray(r)[(a[:, :, None] + np.arange(5)).reshape(n, -1)[:, :YEAR]]


def save(part, out):
    f = ROOT / "site" / f"replay-{part}.json"
    f.write_text(json.dumps({"at": now(), **out}, separators=(",", ":")))
    print(f.read_text())


# ------------------------------------------------------------------------------------------------ stocks
def closeby(m):
    """Daily returns of the near misses, after costs."""
    from skud import engine as E

    from . import dips, longer, monthend
    p = m.prices.ffill()
    two = p[["SPY", "TLT"]].rename(columns=str.lower)
    last, pick = longer.ends(p.index)[0]["tlt"].to_numpy(), monthend.holding(two)["all"].to_numpy()
    dip = dips.book(p[[s.upper() for s in dips.FUNDS]].bfill()).shift(1).fillna(0).to_numpy() * dips.SLOTS * .15
    W = np.zeros(m.returns.shape)
    at = {s: list(m.prices.columns).index(s) for s in {"SPY", "TLT", *(s.upper() for s in dips.FUNDS)}}
    base = np.stack([pick[:, 0], pick[:, 1] + last], 1)
    base[base.sum(1) == 0] = (1, 0)
    base = base / base.sum(1, keepdims=True) * (1 - dip.sum(1, keepdims=True))
    W[:, at["SPY"]], W[:, at["TLT"]] = base[:, 0], base[:, 1]
    for j, s in enumerate(dips.FUNDS):
        W[:, at[s.upper()]] += dip[:, j]
    turn = np.abs(np.diff(W, axis=0, prepend=np.zeros((1, W.shape[1])))).sum(1)
    return (W * m.returns).sum(1) - turn * E.COST


def recipe(specs, m, most, first=None):
    """The team recipe, year by year with earlier years only: daily returns after costs. first: only the best few of each choice."""
    from skud import engine as E, team as T
    from skud.strategy import weights
    leads = np.array([T.lead(weights(s, m), m)[1] for s in specs], np.float32)
    out, start, was = {}, T.FIRST * E.YEAR, T.MOST
    T.MOST = most
    try:
        picks = {a: T.pick(leads, a) for a in range(start, len(m.returns), E.YEAR)}
    finally:
        T.MOST = was
    for k, n in {"all": most, "top": first or most}.items():
        W = np.zeros(m.returns.shape)
        for a, team in picks.items():
            for i in team[:n]:
                W[a:a + E.YEAR] += weights(specs[i], m)[a:a + E.YEAR] / len(team[:n])
        x, held, _ = E.daily(W, m.returns)
        out[k] = x + E.idle(held, m.cash)
    print("chosen a year:", [len(t) for t in picks.values()], flush=True)
    return out, start


def stocks():
    from skud import agents as A, run
    from skud.store import Store
    m = run.prices(False)
    if m.name != A.FULL:
        raise SystemExit("The older prices are missing")
    pool = A.unbred(A.history(Store(), m))[:1600]
    r = m.research()
    got, a = recipe([p["spec"] for p in pool], r, 20, 3)
    near, spy = closeby(r)[a:], r.yardstick()[a:]
    best, top = got["all"][a:], got["top"][a:]
    ways = {"skud": .7 * best + .3 * near, "top": top, "near": near, "steady": .5 * spy + .5 * best, "spy": spy}
    whole, out = len(spy) / YEAR, {}
    for k, x in ways.items():
        e, over = live(windows(x))
        out[k] = say(e, whole, 10000, over)
    keep = ROOT / "cache-lab"
    keep.mkdir(exist_ok=True)
    save("stocks", {"from": str(r.prices.index[a].date()), "to": str(r.prices.index[-1].date()), "ideas": len(pool), "ways": out, "days": [round(float(x), 5) for x in ways["skud"]]})


# ------------------------------------------------------------------------------------------------ news
def follow(found, minute, dates, good=True, quick=False):
    """One long life by the rules of skud/lives.py. Gives ({day: worth at the close}, {day: buys})."""
    half = pd.Timedelta(minutes=30)
    cash, pos, curve, bought, last = 10000.0, [], {}, {}, {}

    def price(d, s, t=None):
        b = minute.get((d, s))
        if b is None:
            return last.get(s)
        i = b.index.searchsorted(t) if t is not None else len(b)
        last[s] = float(b.open.iloc[i] if i < len(b) else b.close.iloc[-1])
        return last[s]

    def sell(p, d, t):
        nonlocal cash
        cash += p["n"] * price(d, p["s"], t) * (1 - COST)
        pos.remove(p)
    by = {}
    for s, t, m in found:
        if (m > 0) == good:
            by.setdefault(str(t.date()), {}).setdefault(t, []).append((abs(m), s))
    for d in dates:
        rested = lambda t: [p for p in pos if p["at"] + half <= t]
        for t in sorted(by.get(d, {})):
            if quick:
                for p in sorted(rested(t), key=lambda p: p["at"]):
                    sell(p, d, p["at"] + half)
            have = {p["s"] for p in pos}
            new = [s for _, s in sorted(by[d][t], key=lambda x: (-x[0], x[1])) if s not in have and (b := minute.get((d, s))) is not None and t.floor("min") <= b.index[-1] and b.index[b.index.searchsorted(t)] - t <= half]
            if not new:
                continue
            v = cash + sum(p["n"] * price(d, p["s"], t) for p in pos)
            one, left, night = v / 20, cash, t.strftime("%H:%M") <= "09:31"
            if night:
                left -= one * 10
            else:
                need = len(new) - int(max(0, left) / max(one * .9, 1))
                for p in sorted(rested(t), key=lambda p: p["at"])[:max(0, need)]:
                    sell(p, d, t)
                left = cash
            for s in new:
                size = min(one, left * .98)
                if size < max(15, one * .4):
                    break
                n = size * (1 - COST) / price(d, s, t)
                pos.append({"s": s, "n": n, "at": t, "day": d})
                cash, left = cash - size, left - size
                bought[d] = bought.get(d, 0) + 1
        for p in list(pos):
            if quick:
                sell(p, d, p["at"] + half)
            elif p["day"] < d:
                sell(p, d, None)
        curve[d] = cash + sum(p["n"] * price(d, p["s"]) for p in pos)
    return curve, bought


def news():
    from . import headlines as H, instant as I
    kept, real = {}, I.daily

    def daily(*a):
        kept["close"], kept["vol"] = real(*a)
        return kept["close"], kept["vol"]
    I.daily = daily
    found, minute, dates, spy = I.gather("2026-10-30")
    dates, g = [d for d in dates if d >= I.FIRST], np.random.default_rng(0)
    r = {}
    for k, a in {"full": (True, False), "quick": (True, True), "bad": (False, False)}.items():
        c, n = follow(found, minute, dates, *a)
        v = np.array([10000.0, *c.values()])
        r[k] = v[1:] / v[:-1] - 1
        if k == "full":
            buys = n
        print(k, "in one go:", round(v[-1]), "orders", sum(n.values()), flush=True)
    close, busy = kept["close"], (kept["close"] * kept["vol"]).rolling(20, min_periods=20).mean().shift(1)
    gain, fake = close.pct_change(fill_method=None).shift(-1), np.zeros((200, len(dates)))
    for i, d in enumerate(dates[:-1]):
        ok = gain.loc[d][(close.loc[d] >= H.CHEAP) & (busy.loc[d] >= H.BUSY)].dropna().to_numpy()
        n = min(20, buys.get(d, 0))
        if n and len(ok):
            fake[:, i + 1] = g.choice(ok, (200, n)).sum(1) / 20 - n / 20 * 2 * COST
    base = close["SPY"].pct_change().reindex(dates).fillna(0).to_numpy()
    whole, out = len(dates) / YEAR, {}
    r["spy"] = base
    for k, x in r.items():
        e, over = live(weeks(x, g))
        out[k] = say(e, whole, 10000, over)
    e, over = live(np.concatenate([weeks(x, g, 20) for x in fake]))
    out["monkey"] = say(e, whole, 10000, over)
    f = ROOT / "site" / "replay-stocks.json"
    if f.exists():
        skud = np.array(json.loads(f.read_text())["days"])
        e, over = live(.5 * weeks(skud, g) + .5 * weeks(r["full"], g))
        out["mix"] = say(e, whole, 10000, over)
    save("news", {"from": dates[0], "to": dates[-1], "ways": out})


# ------------------------------------------------------------------------------------------------ Kalshi
class Got(Exception):
    pass


def chances(module):
    """The table of chances an experiment worked out, without the rest of it."""
    from . import bets as B
    real = B.choose

    def stop(c, table, *a, **k):
        raise Got(table)
    B.choose = stop
    try:
        module.main()
    except Got as g:
        return g.args[0]
    finally:
        B.choose = real


def offers(c, wants):
    """What both sides would have cost in the first hour after the decision in which anybody traded, and how many contracts went. A side nobody bought is taken to cost a usual gap more than the other side's price says. wants: ticker, at, hours."""
    from . import bets as B
    c.register("w", wants[["ticker", "at", "hours"]].drop_duplicates("ticker"))
    d = c.execute(f"""WITH x AS (SELECT w.ticker, h.hour, max(CASE WHEN h.side = 'yes' THEN h.first END) / 100.0 AS yes, max(CASE WHEN h.side = 'no' THEN 100 - h.first END) / 100.0 AS no, sum(h.n) AS n FROM w JOIN '{B.HOURS}' h
                      ON h.ticker = w.ticker AND h.hour >= w."at" AND h.hour < w."at" + to_hours(w.hours::BIGINT) GROUP BY ALL)
                      SELECT ticker, arg_min(coalesce(yes, -1), hour) AS yes, arg_min(coalesce(no, -1), hour) AS no, arg_min(n, hour) AS n FROM x GROUP BY ticker""").df()
    return both(d)


def both(d):
    both_ = d[(d.yes >= 0) & (d.no >= 0)]
    gap = max(.01, float((both_.yes + both_.no - 1).mean())) if len(both_) else .02
    print("the two sides together cost a dollar and", round(gap, 4), "in", len(both_), "of", len(d), flush=True)
    return d.assign(yes=np.where(d.yes >= 0, d.yes, (1 - d.no + gap).round(2)), no=np.where(d.no >= 0, d.no, (1 - d.yes + gap).round(2)))


def three_months(first, days, asked, tables, ends):
    """One start: every life of stakes.py and all nine ways of climb.py, side by side. asked: {day: [(idea, key, {ticker: chance})]}. ends: {ticker: (yes or no, day it was known)}."""
    from . import climb as C, stakes as S
    book, look = {"lives": [], "tries": []}, lambda t: tables.get(t) or {"yes": [], "no": []}
    S.begin(book, first)
    for w in C.WAYS:
        book["tries"].append({"id": w, "how": w, "n": 1, "start": first, "ended": None, "why": None, "cash": C.START, "peak": C.START, "bets": [], "curve": []})
    for d in [*days, "9999"]:
        def known(t):
            return ends[t][0] if ends[t][1] <= d else None
        S.settle(book, known, d)
        C.settle(book, known, d)
        if d in asked:
            for idea, key, chance in asked[d]:
                S.take(book, idea, key, chance, chance, look, d)
            C.play(book, [(i, k, ch, {t: look(t) for t in ch}) for i, k, ch in asked[d]], look, d)
    return {x["how"]: (S.worth(x), bool(x["ended"]), len(x["bets"])) for x in book["lives"]}, {x["how"]: (S.worth(x), bool(x["ended"]), x["peak"]) for x in book["tries"]}


_job = {}


def _one(first):
    days = _job["days"]
    i = days.index(first)
    return three_months(first, days[i:i + MONTHS3], _job["asked"], _job["tables"], _job["ends"])


def kalshi():
    import multiprocessing as mp

    from . import airports, bets as B, climb as C, heat, mortgages, rain, stakes as S
    c, parts = B.prepare(), []
    for idea, mod, hours in (("rain", rain, 6), ("heat", heat, 6), ("airports", airports, 24), ("mortgages", mortgages, 16)):
        t = chances(mod).dropna(subset=["chance"])
        parts.append(t[["ticker", "event", "at", "chance"]].assign(idea=idea, hours=hours))
    d = pd.concat(parts)
    d["at"] = pd.to_datetime(d["at"], utc=True)
    d = d[d["at"] < B.SPLIT].drop_duplicates("ticker")
    c.register("k", d[["ticker"]])
    done = c.execute(f"SELECT ticker, result, close_time AS closed FROM '{B.MARKETS}' WHERE ticker IN (SELECT ticker FROM k)").df().set_index("ticker")
    d = d[d.ticker.isin(done.index)]
    d["closed"] = pd.to_datetime(d.ticker.map(done.closed), utc=True)
    d = d[(d.closed > d["at"]) & (d.closed < B.SPLIT)]
    tables = {}
    for t, yes, no, n in offers(c, d).itertuples(index=False):
        tables[t] = {"yes": [(float(yes), float(n))], "no": [(float(no), float(n))]}
    ends = {t: (done.result[t], str((x + pd.Timedelta(days=1)).date())) for t, x in zip(d.ticker, d.closed)}
    asked = {}
    for (at, idea, event), q in d.sort_values("at").groupby(["at", "idea", "event"]):
        asked.setdefault(str(at.date()), []).append((idea, event, dict(zip(q.ticker, q.chance))))
    n = pd.Series({k: len(v) for k, v in asked.items()})
    n.index = pd.to_datetime(n.index)
    n = n.reindex(pd.date_range(n.index.min(), n.index.max()), fill_value=0)
    print("questions a day by quarter:", {str(k): round(float(v), 1) for k, v in n.groupby(n.index.to_period("Q")).mean().items()}, "with an offer:", len(tables), "of", len(d), flush=True)
    many = n.rolling(30).mean() >= 3
    days = [str(x.date()) for x in n.index[n.index >= many.idxmax()]]                              # from when there were at least three a day
    _job.update(days=days, asked=asked, tables=tables, ends=ends)
    starts = days[:len(days) - MONTHS3 + 1:3]
    with mp.get_context("fork").Pool(4) as p:
        got = p.map(_one, starts, 4)
    whole, lives, five = len(days) / MONTHS3, {}, {}
    new = [k for k, a in enumerate(starts) if a >= NEW]
    for k in S.NAMES:
        if k != "forecaster":
            x = [g[0][k] for g in got]
            lives[k] = {**say([v[0] for v in x], whole, S.START, [v[1] for v in x]), "bets": round(float(np.mean([v[2] for v in x]))), "new": round(float(np.mean([x[i][0] for i in new])), 2)}
    for k in C.WAYS:
        x = [g[1][k] for g in got]
        peak = np.array([v[2] for v in x])
        five[k] = {**say([v[0] for v in x], whole, C.START, [v[1] for v in x]), "name": C.NAMES[k], "peak": round(float(np.median(peak)), 2), "best": round(float(peak.max()), 2), **{f"to{h}": round(float((peak >= h).mean()), 3) for h in (10, 25, 50, 100)}}
    save("kalshi", {"from": days[0], "to": days[-1], "new": NEW, "a_day": round(float(n[n.index >= days[0]].mean()), 1), "ways": lives, "five": five})


if __name__ == "__main__":
    {"stocks": stocks, "news": news, "kalshi": kalshi}[sys.argv[1]]()
