"""Writes site/data.json, which the dashboard reads."""
import json

import numpy as np

from . import agents as A, checks, engine as E, team as T
from .market import FULL
from .store import now
from .strategy import on, weights, words
from .words import learned

SHOW = 150                 # newest failures of each cause sent to the page; the files keep them all
STAGES = 9                 # ideas, costs, luck, spy, eras, exit, nudge, sealed, paper


def _points(x, n=90):
    eq = np.cumprod(1 + np.asarray(x))
    k = np.unique(np.linspace(0, len(eq) - 1, min(n, len(eq))).astype(int))
    return [round(float(v), 4) for v in eq[k]]


def mix(r):
    """What a marble looks like: the signal, whether it waits for the market, whether it can sell early."""
    s = r["spec"]
    if "team" in s:
        return ["team", 0, 0]
    return [s["signal"]["kind"], int(s["filter"]["kind"] != "none"), int(s["exit"]["kind"] != "none")]


def flow(rows, seen, slots, judged=True, traded=True):
    """How many were still alive after each stage, and the marbles that dropped out there. None means it hasn't run yet."""
    n = [sum(A.far(r) >= k for r in rows) for k in range(checks.RESEARCH + 1)]
    lost = [[]] + [[mix(r) for r in rows if A.far(r) == k][:14] for k in range(checks.RESEARCH)]
    passed = [r for r in rows if r["id"] in seen and seen[r["id"]]["check"]["ok"]]
    lost.append([mix(r) for r in rows if A.far(r) == checks.RESEARCH and r not in passed][:14] if judged else [])
    on = [r for r in rows if r["id"] in slots and slots[r["id"]]["state"] == "live"]
    return {"n": n + [len(passed) if judged else None, len(on) if traded else None], "lost": lost + [[]], "on": [mix(r) for r in on][:14]}


def journal(log, names, attempts, lessons):
    """One page per trading day: what every live strategy made, what was bought and sold, and what was learned.
    usd is the day in dollars for each account size: every strategy starts with that much and carries its own balance on, fees included.
    The dashboard's front page counts the same way."""
    days = {}
    for i, rows in log.items():
        if i not in names:
            continue
        has = np.array(E.SIZES, float)
        for k, r in enumerate(rows):
            made = has * r["r"] - np.where(has > 0, r.get("b", 0) * E.BUY_FEE + r.get("s", 0) * E.SELL_FEE, 0)      # the first few records have no counts
            has = has + made
            if r.get("state") != "live":
                continue
            d = days.setdefault(r["day"], {"n": 0, "r": 0.0, "usd": np.zeros(len(E.SIZES)), "b": 0, "s": 0, "spy": r["spy"] or 0, "each": [], "buy": {}, "sell": {}, "events": []})
            d["n"] += k > 0                                  # on its first day a strategy only decides, and has nothing at work yet
            d["r"] += r["r"]
            d["usd"] = d["usd"] + made
            d["b"] += r["b"]
            d["s"] += r["s"]
            d["each"].append((r["r"], names[i]))
            held, before = (rows[k - 2]["w"] if k >= 2 else {}), (rows[k - 3]["w"] if k >= 3 else {})
            for c in set(held) | set(before):
                gap = held.get(c, 0) - before.get(c, 0)
                if abs(gap) > 1e-6:
                    side = d["buy" if gap > 0 else "sell"]
                    side[c] = side.get(c, 0) + 1
    for d in days.values():
        d["each"].sort()
        d["best"], d["worst"] = d["each"][-1], d["each"][0]
        del d["each"]
        d["r"], d["usd"] = round(d["r"], 6), [round(float(x), 4) for x in d["usd"]]
        for side in ("buy", "sell"):
            d[side] = [c for c, _ in sorted(d[side].items(), key=lambda x: -x[1])][:12]
    for l in lessons:
        if l["at"][:10] in days:
            days[l["at"][:10]]["events"].append(f"{l['name']}: {l['what']}")
    tried = {}
    for r in attempts:
        tried[r["at"][:10]] = tried.get(r["at"][:10], 0) + 1
    for k, d in days.items():
        d["tried"] = tried.get(k, 0)
    return dict(sorted(days.items())[-400:])


def _paper(slot, mine):
    """held: bought already, earning now. next: decided at the last close, bought at the next one."""
    return {"state": slot["state"], "since": slot["since"], "why": slot.get("why"), "health": slot.get("health", "new"), "returns": slot["returns"],
            "held": mine[-2]["w"] if len(mine) > 1 else {}, "next": mine[-1]["w"] if mine else {},
            "days": [[q["day"], q["r"], q.get("b", 0), q.get("s", 0), q["spy"] or 0] for q in mine][-250:]}


def build(st, m):
    past, seen, log = A.history(st, m), A.looks(st, m), A.paper_log(st)
    slots, gone, out, failed = st.state["slots"], st.state["gone"], [], {}
    a = int(m.prices.index.searchsorted(m.sealed_from))
    f, stamp, crowd = st.page.with_name("crowd.json"), [m.name, checks.VERSION], []
    drawn = json.loads(f.read_text()) if f.exists() else {}
    drawn = {o["id"]: o for o in drawn["rows"]} if drawn.get("for") == stamp else {}       # research years never change, so each is only drawn once
    crew = [r for r in A.teams(st, m) if r["spec"]["team"]]
    for r in past + [r for r in crew if r["id"] in slots]:
        i, s, slot, mine = r["id"], seen.get(r["id"]), slots.get(r["id"]), log.get(r["id"], [])
        good = A.is_good(i, seen, slots)
        cause = r["cause"] or ("sealed years" if s and not s["check"]["ok"] else "waiting for paper proof" if r.get("paper_only") else "a better twin")
        if not good and not slot:
            if i in gone and gone[i]["why"] not in ("made room", "too similar", "too weak"):
                cause = "failed on paper"
            if s and s.get("stopped"):
                cause = "passed, then stopped working"
            failed.setdefault(cause, []).append({"i": i, "n": r["name"], "x": mix(r), "y": round(r["stats"]["yearly"], 3)})
            continue
        core = good or not slot or r["island"] == "team" or slot.get("core", True)
        if not core and not s and i in drawn:
            o = {k: v for k, v in drawn[i].items() if k not in ("state", "since", "why", "health", "returns", "held", "next", "d")} | {"name": r["name"], "good": good}
            crowd.append(o | _paper(slot, mine))
            continue
        q = on(r["spec"], m)                               # the 1,000 companies have their own days and prices
        mine_a = a if q is m else int(q.prices.index.searchsorted(q.sealed_from))
        W, mk, k = weights(r["spec"], q), len(q.returns) if s else mine_a, len(r["checks"])
        x = E.daily(W, q.returns)[0][:mk]
        o = {"id": i, "name": r["name"], "island": r["island"], "mix": mix(r), "good": good, "words": words(r["spec"]), "year": round(r["stats"]["yearly"], 4),
             "drop": round(r["stats"]["worst_drop"], 4), "needs": r["needs"], "rough": round(float(np.percentile(x, 1)), 4), "a_year": [round(r["buys_year"], 1), round(r["sells_year"], 1)], "top": r["spec"].get("top", 20), "cause": r["cause"], "origin": r["from"], "fix": r.get("fix"), "cured": r.get("cured"), "source": r.get("source"),
             "line": _points(x), "cut": round(mine_a / mk, 4),           # sealed years are drawn only once the judge has opened them
             "checks": [bool(c["ok"]) for c in r["checks"]] + [None] * (checks.RESEARCH - k) + [bool(s["check"]["ok"]) if s else None]}
        if s and s.get("stopped"):                         # passed everything, then broke on paper
            o["stopped"] = s["stopped"]
        if s and s["check"].get("attacks"):                # what the breaker did to it
            o |= {"attacks": s["check"]["attacks"], "broken": s["check"]["attacks"]["verdict"] == "broke"}
        if q is not m:                                     # compared with SPY over the same, shorter stretch
            o |= {"from": str(q.prices.index[0].date()), "spy": _points(q.yardstick()), "spy_year": round(E.stats(q.yardstick()[:mine_a])["yearly"], 4)}
        if r["island"] == "team":                          # its chart is the year-by-year walk; the chosen team itself was picked with hindsight
            o |= {"line": r["line"], "rough": round(r["rough"], 4), "cut": 1, "top": 20, "spy_year": round(r["spy_year"], 4),
                  "walk": str(m.prices.index[r["first"]].date()), "size": r["size"], "members": [[n, mix({"spec": q})] for n, q in zip(r["names"], r["spec"]["team"])]}
        if slot:
            o |= _paper(slot, mine)
        (out if core else crowd).append(o)
    specs, out, main_ = {r["id"]: r["spec"] for r in past + crew}, out + crowd, len(out)
    same = [o["name"] for o in out]
    for o in out:                                          # two strategies can share a name and differ only in when they buy or sell
        if same.count(o["name"]) > 1:
            q = specs[o["id"]]
            o["name"] += ", " + {"none": "any market", "above_average": "rising names", "market_above_average": "rising market", "market_buffer": "clear uptrend",
                                 "calm_market": "calm market", "month_turn": "month start"}[q["filter"]["kind"]] + ("" if q["exit"]["kind"] == "none" else ", sells early")
    busy, queue = {k for k, v in st.state["agents"].items() if v.get("state") == "working"}, st.state["queue"]
    last = [r for r in past if r["round"] == past[-1]["round"]] if past else []

    def views(rows, queued):
        if queued:
            return {"n": [len(queued)] + [None] * (STAGES - 1), "lost": [[]] * STAGES, "on": []}
        return flow(rows, seen, slots, "judge" not in busy, not busy & {"judge", "trader"})
    lanes = {k: views([r for r in last if r["island"] == k], [q for q in queue if q["island"] == k] if queue else []) for k in A.ISLANDS}
    every = {k: flow([r for r in past if r["island"] == k], seen, slots) for k in A.ISLANDS}
    known = A.lessons(past)
    fixes = sorted(([*k.split("|"), *v] for k, v in known["fixes"].items() if v[0] >= 3), key=lambda f: (f[3] + 1) / (f[2] + 2), reverse=True)
    spy = m.returns[:, list(m.prices.columns).index("SPY")] if "SPY" in m.prices else m.day
    st.page.parent.mkdir(parents=True, exist_ok=True)
    shared = sorted({(q[0], q[4]) for o in out[main_:] for q in o["days"]})                   # the dates and SPY are the same for all of them, so they are written once
    where = {d: k for k, (d, _) in enumerate(shared)}
    thin = lambda line: line if len(line) <= 50 else line[:-1:2] + line[-1:]                  # these charts are most of what a phone downloads, and half the points look the same
    small = [{k: v for k, v in o.items() if k != "days"} | {"line": thin(o["line"]), "d": [[where[q[0]], round(q[1], 5), *q[2:4]] for q in o["days"]]} for o in out[main_:]]
    f.write_text(json.dumps({"for": stamp, "days": shared, "rows": small}, separators=(",", ":")))         # in a file of its own, because the dashboard asks for data.json every few seconds
    out, f = out[:main_], st.root / "health.json"
    st.page.write_text(json.dumps({
        "at": now(), "prices": str(m.prices.index[-1].date()), "from": str(m.prices.index[0].date()), "sealed": str(m.sealed_from.date()),
        "practice": m.name.startswith("practice"), "attempts": len(past), "bar": checks.bar(len(A.tried(st, m))),
        "fees": [E.BUY_FEE, E.SELL_FEE], "sizes": E.SIZES, "spy": _points(spy), "spy_year": round(E.stats(spy[:a])["yearly"], 4),
        "agents": st.state["agents"], "flow": {"round": views(last, queue), "all": flow(past, seen, slots), "lanes": lanes, "lanes_all": every},
        "failed": {k: [len(v), v[-SHOW:]] for k, v in failed.items()}, "strategies": out, "fixes": fixes, "learning": A.learning(past), "learned": learned(known), "team": {"pool": len(A.unbred(past)), "next": next((n for n in T.SIZES if n > max([t["size"] for t in A.teams(st, m)] + [q for q in T.SIZES if q <= len(A.unbred(past))], default=0)), None),
                                                       "ready": not m.name.startswith("alpaca") or m.name == FULL}, "kinds": known["kinds"],
        "lessons": st.read("lessons")[-40:][::-1], "journal": journal(log, {r["id"]: r["name"] for r in past}, past, st.read("lessons")), "activity": st.read("activity")[-60:][::-1], "errors": st.read("errors")[-20:][::-1],
        "feed": {**m.note, "companies": m.big.tables[max(m.big.tables)].shape[1] if m.big else 0}, "health": json.loads(f.read_text()) if f.exists() else None}, separators=(",", ":")))
