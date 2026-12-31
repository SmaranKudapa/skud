"""The rotation mill: short formulas about WHICH funds to hold, dozens at a time.

Written down on 29 December 2026, before the first formula was run. The steps are in sieve.py and are never changed after seeing a result.

Why        The formula mill picks among 1,000 companies, but has only four years to sort and two for the exam, so that a lead must be huge to be seen. The fund mill has twenty years, but asks only WHEN to hold a fund. Here formulas pick among sectors, industries, countries and kinds
           of investment, with ten years to sort and ten for the exam: a lead half as large can be told from luck.
Why not    Everybody can buy these funds. Skud's own rotations by last year's gain are on paper already and no wonder. A pre-registered study of European countries (quanterlab.com, 2026) finds little in rotating them. Strong sectors after a bad week did nothing in the fund mill.
Formulas   lab/pickmill.txt, one a line: name | direction | group | how many to hold | days held | formula | why somebody should keep losing the money. Highest score first.
           Groups: sectors (9), industries (sectors and 8 narrower ones), countries (15), kinds (13: shares, bonds, metals, oil, crops, property). A fund counts from its first year on.
           Blocks and letters as in mill.txt, without shares traded: o h l c, r (the day's return), m (the average return of the group that day).
Trade      Every day a part of the money, 1 / days held, goes into the best ones, bought at the NEXT close, 0.05% each way.
Judged on  The lead over holding the whole group in equal parts, after taking out how much stronger or weaker the pick moves with the group. Picking what swings most earns nothing here.
Step 1     2003 to 2012.   Step 2   2013 to 2022.   Step 3   2023 on: 1% luck and the SPY rule.

Prices: Tiingo, kept only in the runner's private cache, never saved in the repo. Bill rates: US Treasury.
"""
import os
import sys

import numpy as np
import pandas as pd

from skud import bills, checks
from skud.store import ROOT

from . import fundmill as F, mill as M, sieve as S

LIST, KEPT, SHOWN = ROOT / "lab" / "pickmill.txt", ROOT / "data" / "pickmill.json", ROOT / "site" / "pickmill.json"
FIELDS = ("name", "way", "funds", "best", "hold", "rule", "why")
SECTORS = "xle xlf xlk xlv xlp xlu xly xli xlb".split()
GROUPS = {"sectors": SECTORS, "industries": SECTORS + "smh xbi xhb xrt kre iyt gdx vnq".split(), "countries": "ewj ewg ewu ewh ewy ewa ewz fxi ewc ewp ewq ewi ewl eww ewt".split(),
          "kinds": "spy iwm efa eem tlt ief lqd hyg gld slv uso dba vnq".split()}
FRESH = 30          # days a price file may be old. New days only matter for the hidden years, and a free account gets 50 requests an hour


def test(x):
    if x["funds"] not in GROUPS or not 1 <= int(x["best"]) <= len(GROUPS[x["funds"]]) // 3 or not 1 <= int(x["hold"]) <= 60:
        raise ValueError(f"{x['name']}: odd group, number or days")
    M.check(x["rule"])
    import ast
    if {n.id for n in ast.walk(ast.parse(x["rule"], mode="eval")) if isinstance(n, ast.Name)} & {"v", "w", "adv"}:
        raise ValueError(f"{x['name']}: shares traded aren't offered here")


def lines(text):
    return S.lines(text, FIELDS, test)


def held(x, own):
    """Share of the money in each fund on the days whose return it earns."""
    names = x["funds"] if isinstance(x["funds"], list) else GROUPS[x["funds"]]
    t = {k: np.column_stack([own[f][k].to_numpy(float) for f in names]) for k in "ohlc"}
    r = np.full_like(t["c"], np.nan)
    r[1:] = t["c"][1:] / t["c"][:-1] - 1
    seen = np.isfinite(r).sum(1)
    m = np.where(seen > 0, np.nansum(r, 1) / np.maximum(seen, 1), np.nan)[:, None] * np.ones((1, r.shape[1]))
    with np.errstate(all="ignore"):
        got = np.asarray(eval(M.check(x["rule"]), {"__builtins__": {}}, M.BLOCKS | t | {"r": r, "m": m}), float)
    s = pd.DataFrame(np.where(np.isfinite(got) & np.isfinite(t["c"]), got, np.nan), own[names[0]].index, names)
    n = int(x["best"])
    top = (s.rank(axis=1, ascending=False, method="first") <= n).where(s.notna().sum(axis=1) >= 3 * n, False).astype(float) / n
    return top.rolling(int(x["hold"])).mean().shift(2).fillna(0.0)


def look(x, own, r, idle, first, last, p=None):
    """Daily lead over the group, own result and costs. p: other positions than the rule's own, for the breaker."""
    p = held(x, own) if p is None else p
    k = (p.index >= first) & (p.index < last)
    full = p.sum(axis=1)
    fee = (p.diff().abs().sum(axis=1) * F.COST)[k]
    p, q, i = p[k], r.loc[p.index[k], p.columns], idle[k]
    usual, mine = q.mean(axis=1).fillna(i) - i, (p * q.fillna(0)).sum(axis=1) + (1 - full[k]) * i - i
    d = pd.DataFrame({"usual": usual, "mine": mine, "fee": fee, "in": full[k] > .99, "own": mine + i - fee})
    d = d[d["in"]]
    b = float(np.cov(d.mine, d.usual)[0, 1] / d.usual.var()) if len(d) > 250 else 1.0
    return d.assign(extra=d.mine - b * d.usual)


def swing(x, back=5):
    """How much a day's lead swings, with what it remembers of the last days (Newey and West, 1987). Leads of industries whose prices are partly old go on for a day or two, and counted as fresh days they looked too sure:
    with a memory of 0.2 a blind lead passed at 1% in 2.9% of cases (31 December 2026)."""
    e = x - x.mean()
    return float(np.sqrt(max((e @ e + 2 * sum((1 - k / (back + 1)) * (e[k:] @ e[:-k]) for k in range(1, back + 1))) / len(x), 1e-12 * x.var() + 1e-300)))


def seen(d):
    x = d.extra - d.fee
    z = float(x.mean() / swing(x.to_numpy()) * np.sqrt(len(x))) if x.std() > 0 else 0.0
    return {"ahead": round(float(x.mean() * 252), 4), "z": round(z, 2), "p": round(float(checks.tail(z)), 5), "fees": round(float(d.fee.mean() * 252), 4), "paid": round(float((x - d.fee).mean() * 252), 4)}


def steps(own, r, idle, spy):
    def first(x):
        d = look(x, own, r, idle, F.START, F.EXAM)
        return (seen(d), d.extra - d.fee) if len(d) > 1250 else f"only {len(d)} days"

    def exam(x):
        d = look(x, own, r, idle, F.EXAM, F.HIDDEN)
        return seen(d) if len(d) > 1250 else f"only {len(d)} days"

    def hidden(x):
        d = look(x, own, r, idle, F.HIDDEN, pd.Timestamp("2100-01-01"))
        s, (ok, said) = seen(d), checks.beats_spy(d.own.to_numpy(), spy.reindex(d.index).fillna(0).to_numpy(), idle.reindex(d.index).to_numpy())
        return {**s, "spy": ok, "yearly": round(said["got"], 4), "ok": bool(s["p"] <= .01 and s["ahead"] > 0 and ok)}
    return first, exam, hidden


def load():
    key, own = os.environ["TIINGO_KEY"].strip(), {}
    for s in sorted({"spy", *sum(GROUPS.values(), [])}):
        own[s] = F.prices(s, key, FRESH)
    days = own["spy"].index
    own = {s: d.reindex(days) for s, d in own.items()}
    print("CHECK first day:", {s: str(d["c"].first_valid_index())[:10] for s, d in own.items()}, flush=True)
    r = pd.DataFrame({s: d["c"].pct_change(fill_method=None) for s, d in own.items()})
    return steps(own, r, pd.Series(bills.daily(bills.rates(), days), days), r["spy"])


def main():
    S.run("a year", lines(LIST.read_text(encoding="utf-8")), KEPT, SHOWN, load)


if __name__ == "__main__":
    main() if len(sys.argv) < 2 else print(len(lines(LIST.read_text(encoding="utf-8"))), "formulas, all readable")
