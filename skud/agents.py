"""Five agents, always in this order. Each reads the files, does one job and writes down what it did.

  scout   thinks up strategies: some random, some leaning on what has worked, some bred from strong ones
  tester  backtests them and runs the four research checks
  judge   opens the sealed years for the best new one in each family
  trader  paper trades the best strategies, one decision per trading day
  coach   retires paper strategies that broke, and works out where Scout should look next

What the coach learns comes only from research years and paper results. Sealed results never steer the search.
"""
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from . import checks, engine as E
from .strategy import GRID, KNOWN, check, child, family, name, random_spec, sid, weights
from .store import now

SLOTS = 12                 # paper strategies running at once
CASH = 10_000              # pretend dollars each
MIN_DAYS = 40              # paper days before being slow can retire a strategy
_m = None


def _init(m):
    global _m
    _m = m


def _research(job):
    spec, n, seed = job
    r = checks.research(spec, _m, n, seed)
    r.pop("curve")
    return r


def seed_of(i):
    return int(i[:7], 16)


def far(r):
    return sum(c["ok"] for c in r["checks"])


def z_of(r):
    return r["checks"][1]["z"] if len(r["checks"]) > 1 else -9.0


def history(st, m):
    return [r for r in st.read("attempts") if r["market"] == m.name and r["version"] == checks.VERSION]


def looks(st, m):
    return {r["id"]: r for r in st.read("sealed") if r["market"] == m.name and r["version"] == checks.VERSION}


def scout(st, m, count):
    g = np.random.default_rng([st.state["round"], 17])
    past = history(st, m)
    have = {r["id"] for r in past} | {i["id"] for i in st.state["queue"]}
    opened = {family(r["spec"]) for r in past if r["id"] in looks(st, m)}
    strong = sorted((r for r in past if far(r) >= 1 and z_of(r) > 1 and family(r["spec"]) not in opened), key=z_of, reverse=True)[:30]
    lean, kinds = st.state["lessons"].get("lean", {}), list(GRID)
    p = np.array([lean.get(k, 1.0) for k in kinds])
    p = p / p.sum()
    fresh = [{"spec": k["spec"], "name": k["name"], "from": "published"} for k in KNOWN] if not past else []
    out = [{**f, "id": sid(f["spec"])} for f in fresh]
    have |= {o["id"] for o in out}
    made, tries = {"bred": 0, "leaning": 0, "random": 0}, 0
    while len(out) < count and tries < count * 100:
        tries += 1
        roll = g.random()
        if strong and roll < 0.4:
            how, parent = "bred", strong[int(g.integers(len(strong)))]
            s = child(parent["spec"], g)
        else:
            how, parent = ("leaning", None) if lean and roll < 0.7 else ("random", None)
            s = random_spec(g, kinds[int(g.choice(len(kinds), p=p))] if how == "leaning" else None)
        i = sid(check(s))
        if i not in have:
            have.add(i)
            made[how] += 1
            out.append({"id": i, "spec": s, "name": name(s), "from": how, **({"parent": parent["id"]} if parent else {})})
    st.state["queue"] += out
    st.state["round"] += 1
    return f"{len(out)} ideas" + (f", {made['bred']} bred" if made["bred"] else "")


def tester(st, m, workers=2):
    seen = {r["id"] for r in history(st, m)}
    todo = [q for q in st.state["queue"] if q["id"] not in seen]
    # every attempt ever made on this market counts, whatever version of the checks it met
    total = sum(r["market"] == m.name for r in st.read("attempts")) + len(todo)
    jobs, r = [(q["spec"], total, seed_of(q["id"])) for q in todo], m.research()
    if workers > 1:
        with ProcessPoolExecutor(workers, initializer=_init, initargs=(r,)) as ex:
            done = list(ex.map(_research, jobs, chunksize=4))
    else:
        _init(r)
        done = [_research(j) for j in jobs]
    st.add("attempts", [{**q, **d, "market": m.name, "version": checks.VERSION, "attempts": total, "at": now()} for q, d in zip(todo, done)])
    st.state["queue"] = []
    return f"Tested {len(todo)}, {sum(far(d) == 4 for d in done)} passed"


def judge(st, m):
    past, seen = history(st, m), looks(st, m)
    opened = {family(r["spec"]) for r in past if r["id"] in seen}
    best = {}
    for r in past:
        f = family(r["spec"])
        if far(r) == 4 and f not in opened and (f not in best or z_of(r) > z_of(best[f])):
            best[f] = r
    rows = []
    for r in best.values():
        c, _ = checks.sealed(r["spec"], m, seed_of(r["id"]) + 1)
        rows.append({"id": r["id"], "check": c, "market": m.name, "version": checks.VERSION, "at": now()})
    st.add("sealed", rows)
    good = sum(r["check"]["ok"] for r in rows)
    return f"Judged {len(rows)}, {good} passed" if rows else "Nothing to judge"


def _rank(r, seen):
    s = seen.get(r["id"])
    return (bool(s and s["check"]["ok"]), far(r), z_of(r))


def trader(st, m):
    past, seen = history(st, m), looks(st, m)
    by, days = {r["id"]: r for r in past}, [str(d.date()) for d in m.prices.index]
    slots, retired, today = st.state["slots"], st.state["retired"], days[-1]
    # A sealed fail sits out, unless it was still ahead of the average random pick there.
    ok = [r for r in past if r["id"] not in slots and r["id"] not in retired and far(r) >= 1 and z_of(r) > 1
          and (r["id"] not in seen or seen[r["id"]]["check"]["ok"] or seen[r["id"]]["check"]["z"] > 0)]
    fams, added = {family(by[i]["spec"]) for i in slots if i in by}, 0
    for r in sorted(ok, key=lambda r: _rank(r, seen), reverse=True):
        good = bool(r["id"] in seen and seen[r["id"]]["check"]["ok"])
        weak = [i for i in slots if not (i in seen and seen[i]["check"]["ok"])]
        twins = [i for i in weak if family(by[i]["spec"]) == family(r["spec"])]
        if family(r["spec"]) in fams or len(slots) >= SLOTS:
            pool = twins if family(r["spec"]) in fams else weak
            if not good or not pool:                      # only a strategy that passed everything may push another out
                continue
            out = min(pool, key=lambda i: _rank(by[i], seen))
            retired[out] = {"why": "made room", "at": today}
            del slots[out]
        slots[r["id"]] = {"start": today}
        fams.add(family(r["spec"]))
        added += 1
    log = {}
    for r in st.read("paper"):
        log.setdefault(r["id"], []).append(r)
    cols, rows, new = list(m.prices.columns), [], set()
    for i, s in slots.items():
        W, mine = weights(by[i]["spec"], m), log.get(i, [])
        if mine and mine[-1]["day"] not in days:            # prices are behind what is already written: wait
            continue
        start = days.index(mine[-1]["day"]) + 1 if mine else days.index(s["start"])
        for t in range(start, len(days)):
            held, before = (_vec(mine, -2, cols), _vec(mine, -3, cols)) if mine else (np.zeros(len(cols)),) * 2
            r = float(held @ m.returns[t] - np.abs(held - before).sum() * E.COST)
            w = {cols[j]: round(float(W[t, j]), 5) for j in np.flatnonzero(W[t])}
            row = {"id": i, "day": days[t], "w": w, "r": round(r, 7), "spy": round(float(m.returns[t, cols.index("SPY")]), 7) if "SPY" in cols else None,
                   "late": t < len(days) - 1, "at": now()}
            mine.append(row)
            rows.append(row)
            new.add(days[t])
    st.add("paper", rows)
    did = f"{len(slots)} on paper" if new else "Waiting for new prices"
    return did + (f", {added} started" if added else "")


def _vec(rows, k, cols):
    """Weights decided k rows back. On the row being written, -2 is two trading days ago: decided, then bought a day later."""
    v = np.zeros(len(cols))
    if len(rows) >= -k:
        for s, w in rows[k]["w"].items():
            if s in cols:
                v[cols.index(s)] = w
    return v


def coach(st, m):
    past = history(st, m)
    by, log = {r["id"]: r for r in past}, {}
    for r in st.read("paper"):
        log.setdefault(r["id"], []).append(r)
    slots, dropped = st.state["slots"], []
    for i in list(slots):
        x = np.array([r["r"] for r in log.get(i, [])])
        if i not in by or len(x) < 3:
            continue
        s = by[i]["stats"]
        fell, limit = E.stats(x)["worst_drop"], min(-0.05, 1.25 * s["worst_drop"])
        day_mean, day_sd = s["yearly"] / E.YEAR, max(s["yearly"] / max(s["sharpe"], 0.05), 0.01) / E.YEAR ** 0.5
        slow = len(x) >= MIN_DAYS and (x.mean() - day_mean) / (day_sd / len(x) ** 0.5) < -2
        if fell < limit or slow:
            st.state["retired"][i] = {"why": "fell too far" if fell < limit else "slower than its backtest", "at": log[i][-1]["day"]}
            dropped.append(i)
            del slots[i]
    lean, broke = {}, {}
    for i, r in st.state["retired"].items():
        if i in by and r["why"] != "made room":
            k = by[i]["spec"]["signal"]["kind"]
            broke[k] = broke.get(k, 0) + 1
    for k in GRID:
        mine = [r for r in past if r["spec"]["signal"]["kind"] == k and r["from"] != "bred"]
        hit = sum(far(r) >= 2 or z_of(r) > 2 for r in mine)
        lean[k] = round((hit + 1) / (len(mine) + 20) * 0.5 ** broke.get(k, 0), 4)
    st.state["lessons"] = {"lean": lean}
    if dropped:
        return f"Retired {len(dropped)}: " + ", ".join(f"{by[i]['name']} ({st.state['retired'][i]['why']})" for i in dropped[:3])
    top = max(lean, key=lean.get)
    return f"Leaning towards {LABEL[top]}"


LABEL = {"momentum": "risers", "reversal": "fallers", "oversold": "oversold names", "breakout": "names near highs", "calm": "calm names",
         "above_average": "trends"}
