"""Shared by experiments that pick from the 1,000 most traded US companies (skud/big.py) by price patterns.

An experiment gives one function: make(years, y) -> {level: weights at each close of year y's table}. It may use year y's table and older ones.
What is decided at a close is bought at the NEXT close and earns from the day after. Costs 0.05% each way.
Compared with   the average stock on the list that is about as jumpy, that day.
Checks          costs (double), luck (daily gain over similar stocks, with a bar that rises as more experiments are tried), SPY, eras (3 of 4). 2017 to 2022.
Hidden years    2023 on, opened once and only on a pass: the same luck bar and the SPY rule again.
"""
import json

import numpy as np
import pandas as pd

from skud import big, bills
from skud.store import ROOT

from . import worldquant as Q
from .insiders import SEALED, publish


def bar(id):
    """1%, and from the 11th experiment on 10% shared by all of them. Experiments before 25 December 2026 all used 1%."""
    return min(.01, .10 / place("lab.json", "queue-stocks.txt", id))


def place(results, queue, id):
    """How many experiments came before this one, itself included. Those further up in line count too, because several are tested at the same time."""
    f, q = ROOT / "site" / results, ROOT / "lab" / queue
    if not f.exists():
        return 1
    line = [x.strip() for x in q.read_text(encoding="utf-8").splitlines() if x.strip() and not x.startswith("#")] if q.exists() else []
    return len({x["id"] for x in json.loads(f.read_text())} | set(line[:line.index(id)] if id in line else []) | {id})


def span(days, y):
    return days.searchsorted(pd.Timestamp(y, 1, 1)), days.searchsorted(pd.Timestamp(y + 1, 1, 1))


def layers(score, first, last, hold, pick=50, best=True):
    """One part of the money each day into that day's best (or worst) scores, held `hold` days."""
    W = np.zeros(score.shape)
    for t in range(first, last):
        ok = np.flatnonzero(np.isfinite(score[t]))
        if len(ok) >= 4 * pick:
            W[t:t + hold, ok[np.argsort(-score[t, ok] if best else score[t, ok], kind="stable")[:pick]]] += 1 / pick / hold
    return W


def experiment(years, spy, cash, make, main, need, opened=None, strict=False):
    def whole(tables, keep):
        parts = {}
        for y in filter(keep, tables):
            for k, W in make(tables, y).items():
                parts.setdefault(k, []).append(Q.daily(tables[y]["close"], W, y))
        return {k: (lambda d: d[d.index >= pd.Timestamp(min(filter(keep, tables)), 1, 1)])(Q.join(v)) for k, v in parts.items()}
    got = whole({y: {k: v[v.index < SEALED] for k, v in t.items()} for y, t in years.items() if y < SEALED.year}, lambda y: True)
    res, x, s = Q.judge(got[main], spy, cash, need, strict)
    res["checks"][1]["need"] = need
    line = lambda q: [round(float(k), 4) for k in np.cumprod(1 + q)[np.linspace(0, len(q) - 1, 90).astype(int)]]
    res |= {"levels": {k: {"n": int((d["in"] > 0).sum()), "ahead": float(d.lead.mean() * 252)} for k, d in got.items()}, "unit": "days", "fees": float(got[main].fee.mean() * 252),
            "from": str(got[main].index[0].date()), "line": line(x), "spy_line": line(s), "sealed": opened}
    if all(k["ok"] for k in res["checks"]) and opened is None:
        late = whole(years, lambda y: y >= SEALED.year)[main]
        r = Q.judge(late[late.index >= SEALED], spy, cash, need, strict)[0]
        res["sealed"] = {**r, "ok": bool(r["checks"][1]["ok"] and r["checks"][2]["ok"])}
    return res


def run(id, name, labels, make, strict=False):
    """labels: {level: words}. The first level is the one that is judged. strict: tests written from the evening of 31 December 2026 on pass True (worldquant.judge)."""
    years, spy = big.years()
    publish(id, name, list(labels.values()), "Gain over similar stocks per year, before fees", lambda opened: experiment(years, spy, bills.rates(), make, next(iter(labels)), bar(id), opened, strict))
