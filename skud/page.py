"""Writes site/data.json, the only file the dashboard reads."""
import json

import numpy as np

from . import agents as A, checks, engine as E
from .store import now
from .strategy import weights, words

SHOW = 300                 # newest failures of each sort sent to the page; the files keep them all


def _points(x, n=90):
    eq = np.cumprod(1 + np.asarray(x))
    k = np.unique(np.linspace(0, len(eq) - 1, min(n, len(eq))).astype(int))
    return [round(float(v), 4) for v in eq[k]]


def flow(rows, seen, slots, judged=True):
    """How many were still alive after each stop. None means that stop hasn't run yet."""
    n = [sum(A.far(r) >= k for r in rows) for k in range(5)]
    sealed = sum(r["id"] in seen and seen[r["id"]]["check"]["ok"] for r in rows) if judged else None
    return n + [sealed, sum(r["id"] in slots for r in rows) if judged else None]


def build(st, m):
    past, seen, paper = A.history(st, m), A.looks(st, m), {}
    for r in st.read("paper"):
        paper.setdefault(r["id"], []).append(r)
    slots, retired, out = st.state["slots"], st.state["retired"], []
    a = int(m.prices.index.searchsorted(m.sealed_from))
    for r in past:
        i, n, s = r["id"], A.far(r), seen.get(r["id"])
        passed = bool(s and s["check"]["ok"])
        gone = retired.get(i, {}).get("why")
        broke = gone in ("fell too far", "slower than its backtest")
        group = "good" if passed and not broke else "trial" if i in slots else "failed"
        why = gone if broke else "" if group != "failed" else "sealed years" if s else ["costs", "luck", "one good spell", "nudging", "a better sibling"][n]
        o = {"id": i, "name": r["name"], "group": group, "why": why, "year": round(r["stats"]["yearly"], 4), "drop": round(r["stats"]["worst_drop"], 4),
             "at": r["at"][:10], "live": i in slots,
             "mix": [r["spec"]["signal"]["kind"], r["spec"]["filter"]["kind"] != "none", r["spec"]["exit"]["kind"] != "none"]}
        mine = paper.get(i, [])
        if mine:
            o["paper"] = {"days": len(mine), "gain": round(float(np.prod([1 + q["r"] for q in mine]) - 1), 5),
                          "spy": round(float(np.prod([1 + (q["spy"] or 0) for q in mine[1:]]) - 1), 5), "line": _points([q["r"] for q in mine]),
                          "holds": sorted(mine[-1]["w"], key=mine[-1]["w"].get, reverse=True)}
        if group != "failed" or n >= 2 or r["from"] == "published" or mine:
            # The sealed years are drawn only for strategies the judge has already opened them for.
            W, mk = weights(r["spec"], m), len(m.returns) if s else a
            o |= {"words": words(r["spec"]), "line": _points(E.daily(W, m.returns)[0][:mk]), "cut": round(a / mk, 4),
                  "checks": [bool(c["ok"]) for c in r["checks"]] + ([bool(s["check"]["ok"])] if s else [])}
        out.append(o)
    failed = {}
    for o in out:
        if o["group"] == "failed":
            failed.setdefault(o["why"], []).append(o)
    out = [o for o in out if o["group"] != "failed"] + [o for v in failed.values() for o in v[-SHOW:]]
    busy, queue = {k for k, v in st.state["agents"].items() if v.get("state") == "working"}, len(st.state["queue"])
    last = [r for r in past if r["attempts"] == past[-1]["attempts"]] if past else []
    now_ = [queue] + [None] * 6 if queue else flow(last, seen, slots, "judge" not in busy)
    if "trader" in busy and not queue:
        now_[6] = None
    spy = m.returns[:, list(m.prices.columns).index("SPY")] if "SPY" in m.prices else m.returns.mean(1)
    st.page.parent.mkdir(parents=True, exist_ok=True)
    st.page.write_text(json.dumps({
        "at": now(), "prices": str(m.prices.index[-1].date()), "from": str(m.prices.index[0].date()), "sealed": str(m.sealed_from.date()),
        "practice": m.name.startswith("practice"), "attempts": len(past), "cash": A.CASH, "spy": _points(spy), "spy_year": round(E.stats(spy[:a])["yearly"], 4),
        "agents": st.state["agents"], "flow": {"round": now_, "all": flow(past, seen, slots)}, "activity": st.read("activity")[-60:][::-1], "failed": {k: len(v) for k, v in failed.items()}, "strategies": out}, separators=(",", ":")))
