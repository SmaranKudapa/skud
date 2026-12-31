"""The fund mill: short rules about WHEN to hold a fund or a group of funds, dozens at a time.

Written down on 29 December 2026, before the first rule was run. The steps are in sieve.py and are never changed after seeing a result.

Why        Five ideas about when to hold one big fund (debt auctions, two month-ends, Fed days, a drifted mix) passed 2003 to 2022 and missed the hidden years. All five came from studies that had already seen those years, and each used up one of the
           few tries that luck allows. Here the years are split once more, so that a rule has to repeat itself on ten later years before the hidden ones are touched, and odd ideas cost nothing.
Why not    Coqueret and Lopez-Lira, "The Cross-Section of Trading Days" (2026), tried hundreds of facts about trading days: a mix of them was good until 1994 and no better than holding from 1995 to 2025. Expect most rules to fail.
Rules      lab/fundmill.txt, one a line: name | direction | funds, joined by + | rule | why somebody should keep losing the money.
           The fund's own prices: o h l c, r (the day's return). Closes of others: the names in FUNDS. From outside: vix, baa (how much more risky companies pay than the government), slope (long less short interest rates), oil. These are used a day late.
           lag(x, n), mean(x, n), high(x, n), low(x, n), gain(x, n) (change over n days, 0.05 is 5%), wild(x, n) (how much it swings a day).
           The calendar, always about the day on which the money is EARNED, as it is known beforehand: day (trading day of the month, from 1), left (trading days left in it, 0 on the last), date, month, weekday (0 is Monday), quarter (1 to 3: month in the
           quarter), eve (1 before a holiday), after (1 after one), expiry (trading days to the third Friday, 0 on it, negative after), light (hours of daylight in New York), dark (1 while days get shorter), vote (0 in years of a presidential election, 1 to 3 after), odd (1 on a Friday the 13th).
Trade      Decided at a close, bought at the NEXT one, 0.05% each way. Several funds share the money equally. Idle money earns what short government bills pay.
Judged on  What the days held made more than the same funds make on any day. Always holding scores nothing.
Step 1     2003 to 2012.   Step 2   2013 to 2022, luck: see luck(), straightened twice on 31 December 2026.   Step 3   2023 on: 1% luck and the SPY rule.
At least   9 separate spells in steps 1 and 2 (a rule about one month of the year has ten), 3 in the hidden years, or it isn't judged.

Prices: Tiingo, kept only in the runner's private cache, never saved in the repo. FRED (Cboe, Moody's, US Treasury, EIA). Bill rates: US Treasury.
"""
import io
import json
import os
import sys
import time
import urllib.request

import numpy as np
import pandas as pd

from skud import bills, checks
from skud.store import ROOT

from . import sieve as S

LIST, KEPT, SHOWN, CACHE = ROOT / "lab" / "fundmill.txt", ROOT / "data" / "fundmill.json", ROOT / "site" / "fundmill.json", ROOT / "cache-funds"
FIELDS, COST, FEW = ("name", "way", "funds", "rule", "why"), .0005, 9
START, EXAM, HIDDEN = pd.Timestamp("2003-01-01"), pd.Timestamp("2013-01-01"), pd.Timestamp("2023-01-01")
FUNDS = "spy qqq iwm dia mdy efa eem ewj ewg ewu ewh ewy ewa ewz fxi xle xlf xlk xlv xlp xlu xly xli xlb tlt ief lqd hyg gld slv uso ung dba uup vnq smh xbi xhb xrt kre iyt gdx".split()
OUTSIDE = {"vix": "VIXCLS", "baa": "BAA10Y", "slope": "T10Y3M", "oil": "DCOILWTICO"}
CALENDAR = "day left date month weekday quarter eve after expiry light dark vote odd".split()
WORDS = {*"ohlcr", *FUNDS, *OUTSIDE, *CALENDAR}


def lag(x, n):
    return x.shift(n)


def gain(x, n):
    return x / x.shift(n) - 1


BLOCKS = {"lag": lag, "mean": lambda x, n: x.rolling(n).mean(), "high": lambda x, n: x.rolling(n).max(), "low": lambda x, n: x.rolling(n).min(), "gain": gain, "wild": lambda x, n: (x / x.shift(1) - 1).rolling(n).std()}


def test(x):
    if not set(x["funds"].split("+")) <= set(FUNDS):
        raise ValueError(f"{x['name']}: unknown fund")
    S.check(x["rule"], WORDS, BLOCKS)


def lines(text):
    return S.lines(text, FIELDS, test)


def calendar(days):
    """Facts about each trading day that were known long before."""
    s, d = pd.Series(np.arange(len(days)), days), {}
    month = s.groupby([days.year, days.month])
    d["day"], d["left"] = month.cumcount() + 1, month.transform("size") - month.cumcount() - 1
    last = days[-1]
    ahead = len(pd.bdate_range(last + pd.Timedelta(days=1), last + pd.offsets.MonthEnd(0))) if last != last + pd.offsets.MonthEnd(0) else 0
    d["left"] = d["left"] + np.where((days.year == last.year) & (days.month == last.month), ahead, 0)      # the running month isn't over yet
    d["date"], d["month"], d["weekday"], d["quarter"] = days.day, days.month, days.day_of_week, (days.month - 1) % 3 + 1
    n = np.array([np.busday_count(a, b) for a, b in zip(days[:-1].values.astype("M8[D]"), days[1:].values.astype("M8[D]"))])      # 2 when a weekday between them was a holiday
    d["eve"], d["after"] = np.append(n > 1, False).astype(int), np.append(False, n > 1).astype(int)
    first = pd.DatetimeIndex([x.replace(day=1) for x in days])
    third = first + pd.to_timedelta((4 - first.day_of_week) % 7 + 14, "D")
    d["expiry"] = np.busday_count(days.values.astype("M8[D]"), third.values.astype("M8[D]"))
    turn = lambda x: 24 / np.pi * np.arccos(np.clip(-np.tan(np.radians(40.7)) * np.tan(np.radians(-23.44) * np.cos(2 * np.pi * (x + 10) / 365.25)), -1, 1))
    d["light"], d["dark"] = turn(days.day_of_year.to_numpy()), (turn(days.day_of_year.to_numpy() + 1) < turn(days.day_of_year.to_numpy())).astype(int)
    d["vote"], d["odd"] = days.year % 4, ((days.day_of_week == 4) & (days.day == 13)).astype(int)
    return pd.DataFrame({k: np.asarray(v, float) for k, v in d.items()}, days)


def held(x, own, others, cal):
    """1 on the days whose return a rule earns, one column per fund. own: {fund: table of o h l c}."""
    code, out = S.check(x["rule"], WORDS, BLOCKS), {}
    for f in x["funds"].split("+"):
        t = own[f]
        words = {**{k: others[k] for k in others}, **{k: cal[k].shift(-2) for k in CALENDAR}, **{k: t[k] for k in "ohlc"}, "r": t["c"].pct_change(fill_method=None)}
        got = eval(code, {"__builtins__": {}}, words | BLOCKS)
        out[f] = pd.Series(np.asarray(got, float) > 0, cal.index).astype(float).where(t["c"].notna()).shift(2)
    return pd.DataFrame(out)


def book(pos, r, idle, first, last):
    """Daily numbers of one rule between two dates: lead over always holding the same funds as much, own result, costs."""
    k = (pos.index >= first) & (pos.index < last)
    p, x = pos[k].copy(), r.loc[pos.index[k], pos.columns]
    live = p.notna() & x.notna()
    p, x, i = p.where(live, 0.0), x.where(live, 0.0), idle[k].to_numpy()
    n = live.sum(axis=1).clip(lower=1).to_numpy()
    over = x.sub(i, axis=0).where(live, 0.0)
    usual, share = over.sum() / live.sum().clip(lower=1), 1 / n
    turn = p.diff().abs().fillna(p.abs()).sum(axis=1).to_numpy() * share
    extra = (p * (over - usual)).sum(axis=1).to_numpy() * share
    own = (p * x).sum(axis=1).to_numpy() * share + i * (1 - p.sum(axis=1).to_numpy() * share)
    spells = int(((p.sum(axis=1) > 0) & (p.sum(axis=1).shift(1).fillna(0) == 0)).sum())
    return pd.DataFrame({"extra": extra, "fee": turn * COST, "own": own - turn * COST}, p.index), spells, p.to_numpy(), (over - usual).where(live, 0.0).to_numpy() * share[:, None]


def seen(d, spells):
    x = (d.extra - d.fee).to_numpy()
    return {"ahead": round(float(x.mean() * 252), 4), "z": round(float(x.mean() / x.std() * np.sqrt(len(x))), 2) if x.std() > 0 else 0.0, "spells": spells, "fees": round(float(d.fee.mean() * 252), 4), "paid": round(float((d.extra - 2 * d.fee).mean() * 252), 4)}


def swing(x, back=5):
    """How much a day's lead swings, with what it remembers of the last days (Newey and West, 1987). Leads of industries whose prices are partly old go on for a day or two, and counted as fresh days they looked too sure:
    with a memory of 0.2 a blind lead passed at 1% in 2.9% of cases (31 December 2026)."""
    e = x - x.mean()
    return float(np.sqrt(max((e @ e + 2 * sum((1 - k / (back + 1)) * (e[k:] @ e[:-k]) for k in range(1, back + 1))) / len(x), 1e-12 * x.var() + 1e-300)))


def luck(p, x):
    """plain(), made harder to fool by an attack on it (evening of 31 December 2026), for rules judged from then on. Two things are new. Days remember the last five (swing()). And one unlucky spell more is
    taken off: the worst stretch these funds had in all the years, as long as the rule usually holds, five days at most, as far as it goes beyond four times the usual swing (so a fund without cliffs loses little). Without it a blind rule passed at 1% in 9% of cases with a fund that creeps up and now and then falls off a cliff,
    just because it had missed the falls."""
    a, e = p - p.mean(0), x - x.mean(0)
    d, on = (a * e).sum(1), (p.sum(1) > 0).astype(int)
    if not d.std() > 0:
        return 1.0
    long = int(np.clip(round(on.sum() / max((np.diff(on, prepend=0) == 1).sum(), 1)), 1, 5))
    path = np.cumsum(np.r_[0, (e * p.max(0)).sum(1)])
    far = path[long:] - path[:-long]
    unlucky = min(0.0, float(far.min() + 4 * far.std()))
    return float(checks.tail((d.sum() + unlucky) / swing(d) / np.sqrt(len(d))))


def plain(p, x):
    """The check of 31 December 2026, morning. What was judged with it stands. How likely the gain is by luck: every day's (position less its average) x (return less its average), and how much that swings.
    Until 31 December 2026 the same days were moved about instead. That let blind rules which hold in wild weeks through 6 times too often, and busy days once a month 9 times (measured on made-up prices)."""
    d = ((p - p.mean(0)) * (x - x.mean(0))).sum(1)
    return float(checks.tail(d.mean() / d.std() * np.sqrt(len(d)))) if d.std() > 0 else 1.0


def steps(own, others, cal, r, idle, spy):
    def look(x, a, b):
        return book(held(x, own, others, cal), r, idle, a, b)

    def first(x):
        d, n, _, _ = look(x, START, EXAM)
        return (seen(d, n), d.extra - d.fee) if n >= FEW else f"only {n} spells"

    def exam(x):
        d, n, p, e = look(x, EXAM, HIDDEN)
        return {**seen(d, n), "p": round(luck(p, e), 5)} if n >= FEW else f"only {n} spells"

    def hidden(x):
        d, n, p, e = look(x, HIDDEN, pd.Timestamp("2100-01-01"))
        q, (ok, said) = luck(p, e), checks.beats_spy(d.own.to_numpy(), spy.reindex(d.index).fillna(0).to_numpy(), idle.reindex(d.index).to_numpy())
        return {**seen(d, n), "p": round(q, 5), "spy": ok, "yearly": round(said["got"], 4), "ok": bool(q <= .01 and ok and n >= 3)}
    return first, exam, hidden


def prices(symbol, key, fresh=3):
    """Adjusted open, high, low and close. Kept for a few days, because a free account gets 50 requests an hour."""
    f = CACHE / f"{symbol}.json"
    if not f.exists() or time.time() - json.loads(f.read_text())["at"] > fresh * 86400:
        q = urllib.request.Request(f"https://api.tiingo.com/tiingo/daily/{symbol}/prices?startDate=2002-01-01&columns=date,adjOpen,adjHigh,adjLow,adjClose", headers={"Authorization": f"Token {key}"})
        with urllib.request.urlopen(q, timeout=120) as a:
            rows = json.loads(a.read())
        if not isinstance(rows, list) or len(rows) < 500:
            raise SystemExit(f"Tiingo sent no prices for {symbol}. Trying again with the next run.")
        CACHE.mkdir(exist_ok=True)
        f.write_text(json.dumps({"at": time.time(), "rows": [[x["date"][:10], x["adjOpen"], x["adjHigh"], x["adjLow"], x["adjClose"]] for x in rows]}))
    d = pd.DataFrame(json.loads(f.read_text())["rows"], columns=["at", *"ohlc"])
    return d.set_index(pd.to_datetime(d["at"])).drop(columns="at").astype(float)


def load():
    from .heat import get
    key, own = os.environ["TIINGO_KEY"].strip(), {}
    for s in FUNDS:
        own[s] = prices(s, key)
    days = own["spy"].index
    own = {s: d.reindex(days) for s, d in own.items()}
    others = {s: d["c"] for s, d in own.items()}
    for k, name in OUTSIDE.items():
        d = pd.read_csv(io.StringIO(get(f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={name}&cosd=2001-06-01")), na_values=["."])
        others[k] = pd.Series(d.iloc[:, 1].to_numpy(float), pd.to_datetime(d.iloc[:, 0])).dropna().reindex(days.union(pd.to_datetime(d.iloc[:, 0]))).ffill().reindex(days).shift(1)      # out the next morning
    r = pd.DataFrame({s: d["c"].pct_change(fill_method=None) for s, d in own.items()})
    return steps(own, others, calendar(days), r, pd.Series(bills.daily(bills.rates(), days), days), r["spy"])


def main():
    S.run("a year", lines(LIST.read_text(encoding="utf-8")), KEPT, SHOWN, load)


if __name__ == "__main__":
    main() if len(sys.argv) < 2 else print(len(lines(LIST.read_text(encoding="utf-8"))), "rules, all readable")
