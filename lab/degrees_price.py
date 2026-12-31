"""Prediction markets: do five weather models know anything that the price of tomorrow's temperature doesn't? Part B of degrees.py, where all rules stand, written on 31 December 2026 before any price was looked at.

Counted once, on 3 April 2027 or later, and only if part A held. Until then it stops without fetching anything. It isn't in queue.txt: it takes about five hours, so it is started
by hand from the workflow degrees (what: price), which keeps the forecasts if the time runs out.
"""
import json

import pandas as pd

from skud import bills
from skud.store import now

from . import bets as B, degrees as D
from .insiders import publish


def ready(today, done):
    """Why it can't be counted yet, or None."""
    if today < D.END + 3 * D.DAY:
        return "too early: the months end on 31 March 2027"
    if not done or not done["holds"]:
        return "part A has not held, so no price is looked at"


def main():
    why = ready(pd.Timestamp(now()[:10]), json.loads(D.DONE.read_text()) if D.DONE.exists() else None)
    if why:
        raise SystemExit(why)
    q = D.beside(D.ladders(), D.forecasts(D.gather(D.END), D.START, D.END))
    b = {"mix": D.adds(q), "rule": D.adds(q, "rule"), **{k: D.adds(q[q.kind == k]) for k in D.KINDS}}
    bets, rates, need = D.bought(q), bills.rates(), B.bar(B.tried("degrees_price"))
    publish("degrees_price", "Five weather models beside the price", ["Highs", "Lows"], "Average gain on a question that pays $1, after fees",
            lambda opened: {**B.judge(bets, rates, need=need), "kind": "bets", "unit": "bets", "from": str(D.START.date()), "levels": {str(i): B.level(bets[bets.kind == k]) for i, k in enumerate(D.KINDS)}, "sealed": None, "line": [],
                            "adds": {**b, "need": need, "ok": bool(b["mix"]["luck"] <= need)}})


if __name__ == "__main__":
    main()
