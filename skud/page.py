"""Writes site/data.json, which the dashboard reads."""
import json

import numpy as np

from . import agents as A, checks, engine as E
from .store import now
from .strategy import weights, words

SHOW = 150                 # newest failures of each cause sent to the page; the files keep them all
STAGES = 8                 # ideas, costs, luck, eras, exit, nudge, sealed, paper


def _points(x, n=90):
    eq = np.cumprod(1 + np.asarray(x))
    k = np.unique(np.linspace(0, len(eq) - 1, min(n, len(eq))).astype(int))
    return [round(float(v), 4) for v in eq[k]]


def mix(r):
    """What a marble looks like: the signal, whether it waits for the market, whether it can sell early."""
    s = r["spec"]
    return [s["signal"]["kind"], int(s["filter"]["kind"] != "none"), int(s["exit"]["kind"] != "none")]


def flow(rows, seen, slots, judged=True, traded=True):
    """How many were still alive after each stage, and the marbles that dropped out there. None means it hasn't run yet."""
    n = [sum(A.far(r) >= k for r in rows) for k in range(checks.RESEARCH + 1)]
    lost = [[]] + [[mix(r) for r in rows if A.far(r) == k][:14] for k in range(checks.RESEARCH)]
    passed = [r for r in rows if r["id"] in seen and seen[r["id"]]["check"]["ok"]]
    lost.append([mix(r) for r in rows if A.far(r) == checks.RESEARCH and r not in passed][:14] if judged else [])
    on = [r for r in rows if r["id"] in slots and slots[r["id"]]["state"] == "live"]
    return {"n": n + [len(passed) if judged else None, len(on) if traded else None], "lost": lost + [[]], "on": [mix(r) for r in on][:14]}


def build(st, m):
    past, seen, log = A.history(st, m), A.looks(st, m), A.paper_log(st)
    slots, gone, out, failed = st.state["slots"], st.state["gone"], [], {}
    a = int(m.prices.index.searchsorted(m.sealed_from))
    for r in past:
        i, s, slot, mine = r["id"], seen.get(r["id"]), slots.get(r["id"]), log.get(r["id"], [])
        good = A.is_good(i, seen, slots)
        cause = r["cause"] or ("sealed years" if s and not s["check"]["ok"] else "waiting for paper proof" if r.get("paper_only") else "a better twin")
        if not good and not slot:
            if i in gone and gone[i]["why"] != "made room":
                cause = "failed on paper"
            failed.setdefault(cause, []).append({"i": i, "n": r["name"], "x": mix(r), "y": round(r["stats"]["yearly"], 3)})
            continue
        W, mk, k = weights(r["spec"], m), len(m.returns) if s else a, len(r["checks"])
        o = {"id": i, "name": r["name"], "island": r["island"], "mix": mix(r), "good": good, "words": words(r["spec"]), "year": round(r["stats"]["yearly"], 4),
             "drop": round(r["stats"]["worst_drop"], 4), "needs": r["needs"], "cause": r["cause"], "origin": r["from"], "fix": r.get("fix"), "cured": r.get("cured"),
             "line": _points(E.daily(W, m.returns)[0][:mk]), "cut": round(a / mk, 4),           # sealed years are drawn only once the judge has opened them
             "checks": [bool(c["ok"]) for c in r["checks"]] + [None] * (checks.RESEARCH - k) + [bool(s["check"]["ok"]) if s else None]}
        if slot:
            # held: bought already, earning now. next: decided at the last close, bought at the next one.
            o |= {"state": slot["state"], "since": slot["since"], "why": slot.get("why"), "health": slot.get("health", "new"), "returns": slot["returns"],
                  "held": mine[-2]["w"] if len(mine) > 1 else {}, "next": mine[-1]["w"] if mine else {},
                  "days": [[q["day"], q["r"], q["b"], q["s"], q["spy"] or 0] for q in mine][-250:]}
        out.append(o)
    busy, queue = {k for k, v in st.state["agents"].items() if v.get("state") == "working"}, st.state["queue"]
    last = [r for r in past if r["round"] == past[-1]["round"]] if past else []

    def views(rows, queued):
        if queued:
            return {"n": [len(queued)] + [None] * (STAGES - 1), "lost": [[]] * STAGES, "on": []}
        return flow(rows, seen, slots, "judge" not in busy, not busy & {"judge", "trader"})
    lanes = {k: views([r for r in last if r["island"] == k], [q for q in queue if q["island"] == k] if queue else []) for k in A.ISLANDS}
    known = A.lessons(past)
    fixes = sorted(([*k.split("|"), *v] for k, v in known["fixes"].items() if v[0] >= 3), key=lambda f: (f[3] + 1) / (f[2] + 2), reverse=True)
    spy = m.returns[:, list(m.prices.columns).index("SPY")] if "SPY" in m.prices else m.returns.mean(1)
    st.page.parent.mkdir(parents=True, exist_ok=True)
    f = st.root / "health.json"
    st.page.write_text(json.dumps({
        "at": now(), "prices": str(m.prices.index[-1].date()), "from": str(m.prices.index[0].date()), "sealed": str(m.sealed_from.date()),
        "practice": m.name.startswith("practice"), "attempts": len(past), "bar": checks.bar(sum(r["market"] == m.name for r in st.read("attempts"))),
        "fees": [E.BUY_FEE, E.SELL_FEE], "sizes": E.SIZES, "spy": _points(spy), "spy_year": round(E.stats(spy[:a])["yearly"], 4),
        "agents": st.state["agents"], "flow": {"round": views(last, queue), "all": flow(past, seen, slots), "lanes": lanes},
        "failed": {k: [len(v), v[-SHOW:]] for k, v in failed.items()}, "strategies": out, "fixes": fixes, "learning": A.learning(past), "kinds": known["kinds"],
        "lessons": st.read("lessons")[-40:][::-1], "activity": st.read("activity")[-60:][::-1], "errors": st.read("errors")[-20:][::-1],
        "feed": m.note, "health": json.loads(f.read_text()) if f.exists() else None}, separators=(",", ":")))
