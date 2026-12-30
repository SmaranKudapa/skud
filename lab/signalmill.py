"""The signal mill: when Kalshi's odds about the economy move, do stocks and bonds follow later?

Written down on 30 December 2026, before the first rule was run and before any price was compared with any odds. The steps are in sieve.py and are never changed after seeing a result.

Why        Diercks, Katz and Wright of the Fed and Johns Hopkins (FEDS 2026-010) find Kalshi's prices about interest rates, inflation and jobs as good as Wall Street's own, or better. Kalshi also trades at night and at weekends, when American exchanges are shut or thin.
           If its odds move first, whoever reads them could buy funds before others do. We found nobody who tested that with money.
Why not    Professionals quote prices in both places, bond futures trade nearly around the clock, and 5 cents on Kalshi is a few thousand dollars while the bond market is trillions. Most likely the funds have moved already. Then the first number printed below, the echo, is about nothing.
Odds       For each theme, every question "above some number" (or "below", turned round) that has not ended, with the change of its last price from one look to the next, weighted by contracts traded: how far the crowd moved up or down, in cents. Questions priced under 3 or over 97 cents are left out.
             fed      a higher interest rate            prices   higher inflation
             jobs     more jobs or fewer unemployed     growth   more growth, less recession
           Each comes in two kinds: the change over the day until 19:00 UTC, an hour or two before the close (fed, prices, jobs, growth), and the change from then until 13:00 UTC on the next trading day, before the opening (fednight, pricesnight, jobsnight, growthnight).
Rules      lab/signalmill.txt, one a line: name | direction | when | funds joined by + | rule | why. `when` is
             close   bought at today's close, sold at tomorrow's. May use today's day words, last night's night words, and the fund's prices up to YESTERDAY's close (c, r).
             open    bought at the opening and sold at the close of the same day. May use this morning's night words, yesterday's day words and yesterday's prices.
           lag, mean, high, low as in fundmill.txt: lag(fed, 1) is the day before.
Judged on  The lead over holding the same funds just as much on all days. 0.05% each way, so 0.1% for every day held from opening to close.
Step 1     2022 to June 2024.   Step 2   July 2024 to June 2025.   Step 3   July 2025 to the end of the archive in January 2026: 1% luck, and money left at double costs.
           Years from 2023 on are closed for stocks everywhere else here. This is an exception, for this mill alone, because Kalshi has no older ones.
At least   40 days held in step 1 and 15 in the others. That is little: only a clear effect can be seen, about 0.25% a day held.
The echo   Before any rule: how the odds' change goes with the funds' return on the same day, and on the next. Only over step 1.

Odds: TrevorJS/kalshi-trades on Hugging Face, CC-BY 4.0. Prices: Tiingo, private cache. Nothing of either is saved in the repo.
"""
import os
import sys

import numpy as np
import pandas as pd

from skud import bills
from skud.store import ROOT

from . import bets as B, fundmill as F, sieve as S

LIST, KEPT, SHOWN = ROOT / "lab" / "signalmill.txt", ROOT / "data" / "signalmill.json", ROOT / "site" / "signalmill.json"
FIELDS, FUNDS = ("name", "way", "when", "funds", "rule", "why"), "spy qqq iwm xlf xlu kre xhb gdx tlt ief hyg gld uup uso".split()
START, EXAM, HIDDEN, END = (pd.Timestamp(x) for x in ("2022-01-01", "2024-07-01", "2025-07-01", "2026-02-01"))
# which questions belong to a theme, and which way "more" points
THEMES = {"fed": (r"^(KX)?(FED|FEDDECISION|FEDHIKE|RATEHIKE|FEDFUNDS)$", 1), "prices": (r"^(KX)?(CPI|CPIYOY|CPICORE|CPICOREYOY|PCECORE|ACPI|ACPICORE.*)$", 1), "jobs": (r"^(KX)?(PAYROLLS?|JOBS)$", 1), "slack": (r"^(KX)?(U3|UNRATE|JOBLESS|JOBLESSCLAIMS|ECONSTATU3)$", -1),
          "growth": (r"^(KX)?(GDP|GDPYEAR)$", 1), "slump": (r"^(KX)?(RECSSNBER|RECSS|GDPNEG|RECESSION).*$", -1)}
INTO = {"slack": "jobs", "slump": "growth"}
DAYS = ["fed", "prices", "jobs", "growth"]
WORDS = {*DAYS, *(d + "night" for d in DAYS), "c", "r", "weekday"}
COST, FEW, ENOUGH = .0005, 15, 40


def test(x):
    if x["when"] not in ("open", "close") or not set(x["funds"].split("+")) <= set(FUNDS):
        raise ValueError(f"{x['name']}: odd time or unknown fund")
    S.check(x["rule"], WORDS, F.BLOCKS)


def lines(text):
    return S.lines(text, FIELDS, test)


# ---- odds

def sign(title, name, series):
    """1 where yes means more, -1 where it means less, 0 where that can't be read."""
    t = f"{title} {name}".lower()
    if any(w in t for w in ("hike", "increase")) and "FEDDECISION" in series:
        return 1
    if any(w in t for w in ("cut", "decrease")) and "FEDDECISION" in series:
        return -1
    if "REC" in series.upper() or "NEG" in series.upper():
        return 1
    name = str(name).lower()
    up, down = any(w in name for w in ("above", "or more", "or higher", "at least", "more than", "over")), any(w in name for w in ("below", "or less", "or lower", "less than", "under", "at most"))
    return 1 if up and not down else -1 if down and not up else 0


def changes(q, cuts):
    """q: hourly prices of one theme (ticker, hour, p, n, way). cuts: times at which one looks. For each stretch between two looks the average change, weighted by contracts."""
    q = q.sort_values("hour")
    ends, out = pd.Series(cuts, name="cut"), []
    for t, g in q.groupby("ticker", sort=False):
        k = pd.merge_asof(ends.to_frame(), g[["hour", "p"]], left_on="cut", right_on="hour", allow_exact_matches=False)      # an hour counts once it is over
        live = (k.cut <= g.hour.iloc[-1] + pd.Timedelta(hours=1)) | (k.hour >= k.cut - pd.Timedelta(days=4))
        p = k.p.where(live & k.p.between(.03, .97))
        n = g.groupby(np.searchsorted(ends.to_numpy(), g.hour.to_numpy(), side="right")).n.sum()
        d = pd.DataFrame({"cut": k.cut, "d": p.diff() * g.way.iloc[0], "n": n.reindex(range(len(ends))).fillna(0).to_numpy()})
        out.append(d[d.d.notna() & (d.n > 0)])
    if not out:
        return pd.Series(np.nan, cuts)
    a = pd.concat(out)
    a["w"] = a.d * a.n
    s = a.groupby("cut")[["w", "n"]].sum()
    return (s.w / s.n * 100).reindex(cuts)


def odds(days):
    """One row a trading day: day words (yesterday's look at 19:00 UTC to today's) would mix day and night, so the day word is 13:00 to 19:00 UTC plus the night before it, and the night word 19:00 to 13:00."""
    c = B.prepare()
    m = c.execute(f"SELECT ticker, series, title, yes_sub_title AS name, close_time FROM '{B.MARKETS}'").df()
    out, said = pd.DataFrame(index=days), {}
    late, early = [d.tz_localize("UTC") + pd.Timedelta(hours=19) for d in days], [d.tz_localize("UTC") + pd.Timedelta(hours=13) for d in days]
    got = {}
    for theme, (rx, way) in THEMES.items():
        x = m[m.series.str.fullmatch(rx.strip("^$"))].copy()
        x["way"] = [sign(a, b, s) * way for a, b, s in zip(x.title, x.name, x.series)]
        x = x[x.way != 0]
        c.register("mine", x[["ticker", "way"]])
        q = c.execute(f"SELECT ticker, hour + INTERVAL 1 HOUR AS hour, arg_max(last, n) / 100.0 AS p, sum(n) AS n, any_value(way) AS way FROM '{B.HOURS}' JOIN mine USING (ticker) GROUP BY ticker, hour ORDER BY hour").df()
        q["hour"] = pd.to_datetime(q.hour, utc=True)
        said[theme] = [len(x), len(q), sorted(x.series.unique())[:6]]
        got.setdefault(INTO.get(theme, theme), []).append(q)
    for theme, parts in got.items():
        q = pd.concat(parts)
        both = pd.DatetimeIndex(sorted([*late, *early]))
        s = changes(q, both)
        out[theme] = changes(q, pd.DatetimeIndex(late)).to_numpy()                                  # the whole day, last night included
        out[theme + "night"] = s.reindex(pd.DatetimeIndex(early)).to_numpy()
    print("::notice::CHECK questions, hours traded, series:", said, "| days with a change since 2022:", {k: int(v[days >= START].notna().sum()) for k, v in out.items()}, "| usual size in cents:", {k: round(float(v[days >= START].abs().mean()), 2) for k, v in out.items()}, flush=True)
    return out.fillna(0.0)


# ---- rules

def held(x, own, sig):
    """True on the days whose return a rule earns, one column per fund."""
    code, out, close = S.check(x["rule"], WORDS, F.BLOCKS), {}, x["when"] == "close"
    for f in x["funds"].split("+"):
        c = own[f]["c"].shift(1)
        words = {k: (sig[k] if close or k.endswith("night") else sig[k].shift(1)) for k in sig}
        got = eval(code, {"__builtins__": {}}, words | F.BLOCKS | {"c": c, "r": c.pct_change(fill_method=None), "weekday": pd.Series(sig.index.dayofweek, sig.index)})
        s = pd.Series(np.asarray(got, float) > 0, sig.index).astype(float)
        out[f] = s.shift(1) if close else s
    return pd.DataFrame(out)


def book(x, own, sig, first, last, wait=0):
    p = held(x, own, sig).shift(wait).fillna(0.0)
    r = pd.DataFrame({f: own[f]["c"].pct_change(fill_method=None) if x["when"] == "close" else own[f]["c"] / own[f]["o"] - 1 for f in p})
    k = (p.index >= first) & (p.index < last)
    fee = (p.diff().abs() if x["when"] == "close" else 2 * p).mean(axis=1)[k] * COST
    p, r = p[k], r[k].fillna(0.0)
    e = p * (r - r.mean())
    return pd.DataFrame({"extra": e.mean(axis=1), "fee": fee.fillna(0.0)}), p.to_numpy(), ((r - r.mean()) / r.shape[1]).to_numpy()


def seen(d, days):
    x = d.extra - d.fee
    return {"ahead": round(float(x.mean() * 252), 4), "z": round(float(x.mean() / x.std() * np.sqrt(len(x))), 2) if x.std() > 0 else 0.0, "days": days, "fees": round(float(d.fee.mean() * 252), 4), "paid": round(float((x - d.fee).mean() * 252), 4)}


def steps(own, sig):
    def look(x, a, b, least):
        d, p, e = book(x, own, sig, a, b)
        n = int((p.sum(axis=1) > 0).sum())
        return (d, n, p, e) if n >= least else f"only {n} days held"

    def first(x):
        g = look(x, START, EXAM, ENOUGH)
        return g if isinstance(g, str) else (seen(g[0], g[1]), g[0].extra - g[0].fee)

    def later(x, a, b):
        g = look(x, a, b, FEW)
        return g if isinstance(g, str) else {**seen(g[0], g[1]), "p": round(F.luck(g[2], g[3]), 5)}

    def hidden(x):
        s = later(x, HIDDEN, END)
        return {"why": s, "ok": False} if isinstance(s, str) else {**s, "ok": bool(s["p"] <= .01 and s["paid"] > 0)}
    return first, lambda x: later(x, EXAM, HIDDEN), hidden


def echo(own, sig, last=EXAM):
    """{theme: {fund: [same day, next day, night odds with the day after the opening]}} as correlations, step 1 only, and over how many days."""
    k, out = (sig.index >= START) & (sig.index < last), {}
    for t in DAYS:
        for f in ("spy", "tlt", "gld", "uup"):
            r, day = own[f]["c"].pct_change(fill_method=None), own[f]["c"] / own[f]["o"] - 1
            a, n = sig[t][k], sig[t + "night"][k]
            on, night = a != 0, n != 0
            out.setdefault(t, {})[f] = [round(float(a[on].corr(r[k][on])), 3), round(float(a[on].corr(r.shift(-1)[k][on])), 3), round(float(n[night].corr(day[k][night])), 3)]
        out[t]["days"] = [int(on.sum()), int(night.sum())]
    return out


def load():
    key = os.environ["TIINGO_KEY"].strip()
    own = {f: F.prices(f, key, 30) for f in FUNDS}
    days = own["spy"].index
    days = days[(days >= pd.Timestamp("2021-07-01")) & (days < END)]
    own = {f: d.reindex(days) for f, d in own.items()}
    sig = odds(days)
    print("::notice::ECHO same day, next day, night to day:", echo(own, sig), "| 2 standard errors at 600 days: .08", flush=True)
    return steps(own, sig)


def main():
    S.run("a year", lines(LIST.read_text(encoding="utf-8")), KEPT, SHOWN, load)


if __name__ == "__main__":
    main() if len(sys.argv) < 2 else print(len(lines(LIST.read_text(encoding="utf-8"))), "rules, all readable")
