"""Five agents, always in this order. Each reads the files, does one job and writes down what it did.

  scout   thinks up strategies, on six separate islands that search in their own way
  tester  backtests them, runs the research checks, and measures why each failure failed
  judge   opens the sealed years for the best new one in each family
  trader  paper trades the best strategies, one decision per trading day, benched ones included
  coach   benches what slips, brings back what recovers, and learns which fix cures which failure

How it learns. Every failure has a measured cause, every cause has a list of possible fixes, and each fix is tried on real failures and
scored: did the fixed copy do better than the original? Fixes that work get used more. A quarter of all ideas stay purely random, as a
control group, because published tests found that "self-improving" searches often don't beat plain ones. If the learned ideas stop
beating the random ones, the random share goes up.

What the coach learns comes only from research years and paper results. Sealed results never steer the search: a strategy bred from one
whose family has been opened can only earn "good" by proving itself on paper.
"""
import hashlib
import json
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from . import breaker, checks, engine as E, real
from .strategy import ANY, COMPANIES, CURES, FIXES, KNOWN, REASONED, check, cross, dated, family, fix, name, on, random_spec, recent, sid, tops, weights
from .words import DO, WHEN
from . import team as T
from .market import BASKETS, FULL, SIDES
from .store import ROOT, now

ISLANDS = {"trend": ["momentum", "smooth", "residual", "breakout", "above_average", "cross", "consistent"], "rebound": ["reversal", "oversold", "bands", "pullback"],
           "steady": ["calm", "beta", "residual", "smooth"], "wild": ANY, "funds": ANY, COMPANIES: ANY}
MOST = 3000    # everything that is a different bet goes on paper. MOST only keeps a run short, so raise it if it is ever reached and runs are still quick
LIVE, PER_ISLAND, ROOM = 20, 5, 3                      # the core: the best of them, which the practice accounts follow
REPAIRS = 20               # paper failures to repair in one run, so that a bad week on the market doesn't crowd out every new idea
WORTH = 0.04                            # a trial must at least beat what plain savings pay, or paper has nothing to prove
# On 31 December 2026 paper held 937 strategies, and most only have a steady taste (their decisions earned less than one standard error in 18 years). They move together so much
# that they teach what about 15 would. So new ones must have decided well, except for one in CONTROL, drawn by its fingerprint: without some that didn't, nobody could tell if deciding well goes on.
DECIDED, CONTROL = 1.0, 20
ALIKE = 0.5                             # past this overlap two strategies are one bet, and only the stronger goes on paper
HAIRCUT = 0.74             # published strategies made 26% less once they left the years they were found in (McLean and Pontiff, 2016)
MIN_DAYS, BACK_DAYS, BENCH_DAYS, PROOF_DAYS, PROOF = 20, 15, 120, 60, 0.002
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
    return r["checks"][1]["z"] if len(r["checks"]) > 1 else -1.0


def home(pool, island):
    """Strategies that only buy funds all live on the funds island, wherever the idea came from."""
    return "funds" if pool in BASKETS or pool in SIDES else COMPANIES if pool == COMPANIES else island


def history(st, m):
    return [{**r, "island": home(r["spec"]["pool"], r["island"])} for r in st.read("attempts") if r["market"] == m.name and r["version"] == checks.VERSION]


def looks(st, m):
    """Every exam ever sat. The hidden years are the same whatever else changes, so nobody gets a second look."""
    stopped = st.state.get("stopped", {})                   # {id: the day it broke on paper}. The verdict on the sealed years stands, but it isn't called good any more
    return {r["id"]: {**r, "stopped": stopped[r["id"]]} if r["id"] in stopped and r["check"]["ok"] else r for r in st.read("sealed") if r["market"].split("-")[0] == m.name.split("-")[0]}


def teams(st, m):
    return [r for r in st.read("teams") if r["market"] == m.name and r["version"] == checks.VERSION]


def unbred(past):
    """Ideas that owe nothing to earlier results, in an order that means nothing."""
    return sorted((r for r in past if r["from"] in ("random", "published") and r["spec"]["pool"] != COMPANIES), key=lambda r: r["id"])


def tried(st, m):
    """Every different strategy ever tested on this source's prices, however long the history was or whichever checks it met."""
    return {r["id"] for r in st.read("attempts") if r["market"].split("-")[0] == m.name.split("-")[0]}


def fit(r):
    """Good enough for a paper slot without having passed: ahead of most random picks, worth more than savings, and usable on a small account."""
    return far(r) >= 1 and z_of(r) > 1 and r.get("alone", r["stats"]["yearly"]) >= WORTH and bool(r["needs"]) and r["needs"] <= E.SMALL


def worth(r):
    """Would paper learn something from it? See DECIDED. A strategy from before that was measured counts as not."""
    own = r["checks"][1].get("own", 0) if len(r["checks"]) > 1 else 0
    return own >= DECIDED or seed_of(r["id"]) % CONTROL == 0


def paper_log(st):
    log = {}
    for r in st.read("paper"):
        log.setdefault(r["id"], []).append(r)
    return log


def is_good(i, seen, slots):
    """Passed the sealed years and hasn't broken on paper since, or proved itself on paper. Until 31 December 2026 a sealed pass counted for ever, even on the bench and after it was let go."""
    return bool(i in seen and seen[i]["check"]["ok"] and not seen[i].get("stopped")) or bool(slots.get(i, {}).get("proved"))


# ------------------------------------------------------------------------------------------------ what has been learned
def lessons(past):
    """Worked out from the files each time, so it can always be checked: how often each fix helped, and which signals do best."""
    by, fixes, kinds = {r["id"]: r for r in past}, {}, {}
    for r in past:
        p = by.get(r.get("parent"))
        if r["from"] == "fixed" and p:
            better = far(r) > far(p) or z_of(r) > z_of(p) + 0.25
            t = fixes.setdefault(f"{r['cured']}|{r['fix']}", [0, 0])
            t[0] += 1
            t[1] += better
        if r["from"] in ("random", "leaning"):
            t = kinds.setdefault(r["spec"]["signal"]["kind"], [0, 0])
            t[0] += 1
            t[1] += z_of(r) > 1.64
    return {"fixes": fixes, "kinds": kinds}


def learning(past, recent=1500):
    """Learned ideas against the random control group, most recent first."""
    past = past[-recent:]
    out = {}
    for label, group in (("learned", ("fixed", "crossed", "leaning")), ("random", ("random",))):
        mine = [r for r in past if r["from"] in group]
        out[label] = [len(mine), round(sum(z_of(r) > 1.64 for r in mine) / len(mine), 4) if mine else 0]
    enough = out["learned"][0] >= 150 and out["random"][0] >= 50
    out["random_share"] = 0.5 if enough and out["learned"][1] <= out["random"][1] else 0.25
    return out


# ------------------------------------------------------------------------------------------------ scout
def _best_per_family(rows):
    best = {}
    for r in rows:
        f = family(r["spec"])
        if f not in best or (far(r), z_of(r)) > (far(best[f]), z_of(best[f])):
            best[f] = r
    return sorted(best.values(), key=lambda r: (far(r), z_of(r)), reverse=True)


def _choose_fix(cause, learned, g):
    """Thompson sampling: usually the fix with the best record, sometimes one that hasn't had a fair go."""
    options = [h for h in CURES[cause]]
    draw = lambda h: g.beta(1 + learned.get(f"{cause}|{h}", [0, 0])[1], 1 + learned.get(f"{cause}|{h}", [0, 0])[0] - learned.get(f"{cause}|{h}", [0, 0])[1])
    return sorted(options, key=draw, reverse=True)


def scout(st, m, count):
    g = np.random.default_rng([st.state["round"], 29])
    isles = {k: v for k, v in ISLANDS.items() if k != COMPANIES or m.big is not None}      # practice and made-up markets have no such list
    past, seen = history(st, m), looks(st, m)
    by, known = {r["id"]: r for r in past}, lessons(past)
    have = set(by) | {q["id"] for q in st.state["queue"]}
    opened = {family(r["spec"]) for r in past if r["id"] in seen}
    share, out = learning(past)["random_share"], []

    def put(spec, how, island, **more):
        if island == "funds" and spec["pool"] not in BASKETS and not dated(spec):
            spec, more = {**spec, "pool": "etfs"}, {k: v for k, v in more.items() if k != "name"}
        if island == COMPANIES and spec["pool"] != COMPANIES:
            spec, more = {**spec, "pool": COMPANIES, "top": max(spec["top"], tops({"pool": COMPANIES})[0])}, {k: v for k, v in more.items() if k != "name"}
        if spec["pool"] == COMPANIES and m.big is None:
            return False
        island = home(spec["pool"], island)
        i = sid(check(spec))
        if i in have:
            return False
        have.add(i)
        out.append({"id": i, "spec": spec, "name": more.pop("name", None) or name(spec), "from": how, "island": island, **more})
        return True
    again = 0
    if not past:                                            # new prices or new checks: everything tried so far is tested again
        for r in st.read("attempts"):
            if r["market"].split("-")[0] != m.name.split("-")[0]:
                continue
            try:
                check(r["spec"])
            except (ValueError, KeyError):                 # from before today's format
                continue
            if r["from"] in ("random", "leaning", "fixed", "crossed", "published") and "island" in r:
                again += put(r["spec"], r["from"], r["island"], **{k: r[k] for k in ("name", "parent", "other", "fix", "cured", "source", "paper_only") if k in r})
    count += again
    for k in KNOWN:                                         # published ideas come first, and any added later join in
        again += put(k["spec"], "published", k["island"], name=k["name"], source=k["source"]) and bool(past)
    # Paper failures come first: these are lessons from days nobody had seen.
    for job in st.state["repairs"][:REPAIRS]:
        p = by.get(job["id"])
        made = 0
        for how in _choose_fix(job["cause"], known["fixes"], g) if p else []:
            s = fix(p["spec"], how, g)
            if s and made < 3:
                made += put(s, "fixed", p["island"], parent=p["id"], fix=how, cured=job["cause"],
                            **({"paper_only": True} if family(p["spec"]) in opened or p.get("paper_only") else {}))
    st.state["repairs"] = st.state["repairs"][REPAIRS:]
    # Islands that find more get somewhat more room. None gets less than half a fair share.
    rate = {k: (1 + sum(z_of(r) > 1.64 for r in past if r["island"] == k and not dated(r["spec"]))) / (12 + sum(r["island"] == k and not dated(r["spec"]) for r in past)) for k in isles}
    size = {k: 0.5 / len(isles) + 0.5 * rate[k] / sum(rate.values()) for k in isles}
    pools = {}
    for k in isles:
        ok = [r for r in past if r["island"] == k and family(r["spec"]) not in opened and not r.get("paper_only")]
        pools[k] = ([r for r in _best_per_family(ok) if z_of(r) > 0.8][:15], [r for r in ok if r["cause"] in ("costs", "too few trades") and r["stats"]["yearly"] > 0][-40:])
    everyone = [r for k in isles for r in pools[k][0][:5]]
    start, pools_of = len(out), {k: BASKETS if k == "funds" else [COMPANIES] if k == COMPANIES else ["all", "stocks"] for k in isles}
    for k, kinds in isles.items():
        want, tries = round((count - start) * size[k]), 0
        w = np.array([(1 + known["kinds"].get(x, [0, 0])[1]) / (15 + known["kinds"].get(x, [0, 0])[0]) for x in kinds])
        strong, near = pools[k]
        made = 0
        while made < want and tries < want * 60:
            tries += 1
            roll = g.random()
            if roll < share or not past:
                made += put(random_spec(g, kinds, pools_of[k]), "random", k)
            elif roll < share + 0.2:
                made += put(random_spec(g, [kinds[int(g.choice(len(kinds), p=w / w.sum()))]], pools_of[k]), "leaning", k)
            elif roll < share + (0.4 if k == "wild" else 0.3) and len(everyone) > 1:
                a = (everyone if k == "wild" or not strong else strong)[int(g.integers(len(everyone if k == "wild" or not strong else strong)))]
                b = everyone[int(g.integers(len(everyone)))]
                if a["id"] != b["id"]:
                    made += put(cross(a["spec"], b["spec"], g), "crossed", k, parent=a["id"], other=b["id"])
            else:
                pool = near if near and (not strong or g.random() < 0.25) else strong
                if not pool:
                    continue
                p = pool[int(g.integers(len(pool)))]
                cause = p["cause"] if p["cause"] in CURES else p["checks"][1].get("mood", "luck") if len(p["checks"]) > 1 and g.random() < 0.5 else "luck"
                for how in _choose_fix(cause, known["fixes"], g):
                    s = fix(p["spec"], how, g)
                    if s and sid(s) not in have:
                        made += put(s, "fixed", k, parent=p["id"], fix=how, cured=cause)
                        break
    free, reasons = len(out), 0
    if set(SIDES["mixes"]) <= set(m.prices.columns):         # ideas with a reason: a short list, all of it at once. The exam is closed to them, see strategy.REASONED
        reasons = sum(put(s, "reason", "funds", paper_only=True, source="Harvey, Mazzoleni and Melone 2025") for s in REASONED)
    st.state["queue"] += out
    st.state["round"] += 1
    n = sum(o["from"] == "fixed" for o in out[again:])
    return (f"{again} tested again, " if again else "") + f"{free - again} ideas" + (f", {n} repairing failures" if n else "") + (f", {reasons} with a reason" if reasons else "")


# ------------------------------------------------------------------------------------------------ tester and judge
def tester(st, m, workers=2):
    seen = {r["id"] for r in history(st, m)}
    todo = [q for q in st.state["queue"] if q["id"] not in seen]
    # every idea ever tried counts, whatever version of the checks it met
    total = len(tried(st, m) | {q["id"] for q in todo})
    jobs, r = [(q["spec"], total, seed_of(q["id"])) for q in todo], m.research()
    if workers > 1:
        with ProcessPoolExecutor(workers, initializer=_init, initargs=(r,)) as ex:
            done = list(ex.map(_research, jobs, chunksize=4))
    else:
        _init(r)
        done = [_research(j) for j in jobs]
    st.add("attempts", [{**q, **d, "market": m.name, "version": checks.VERSION, "attempts": total, "round": st.state["round"], "at": now()} for q, d in zip(todo, done)])
    st.state["queue"] = []
    return f"Tested {len(todo):,}, {sum(far(d) == checks.RESEARCH for d in done)} went on to the judge"


def judge(st, m):
    past, seen = history(st, m), looks(st, m)
    opened = {family(r["spec"]) for r in past if r["id"] in seen}
    todo = [r for r in _best_per_family(r for r in past if far(r) == checks.RESEARCH and not r.get("paper_only") and not dated(r["spec"])) if family(r["spec"]) not in opened]
    rows = [{"id": r["id"], "check": checks.sealed(r["spec"], m, seed_of(r["id"]) + 1, len(seen) + k), "market": m.name, "version": checks.VERSION, "at": now()} for k, r in enumerate(todo)]
    for r, q in zip(todo, rows):
        if q["check"]["ok"]:                                    # a winner is attacked before anybody believes it
            q["check"]["attacks"] = breaker.strategy(r["spec"], m)
    st.add("sealed", rows)
    said = f"Judged {len(rows)}, {sum(r['check']['ok'] for r in rows)} passed" if rows else "Nothing to judge"
    t = form_team(st, m, past)
    if t:
        said += f". Picked a team of {len(t['spec']['team'])}" + ("" if t["cause"] else ", and it passed the walk through history")
        if not t["cause"] and not any(r["id"] in seen for r in st.read("teams")):
            c = checks.sealed(t["spec"], m, seed_of(t["id"]) + 1, len(seen) + len(rows))
            st.add("sealed", [{"id": t["id"], "check": c, "market": m.name, "version": checks.VERSION, "at": now()}])
            said += ". The team " + ("passed" if c["ok"] else "failed") + " the sealed years"
    return said


def form_team(st, m, past):
    """Tries the team recipe each time the pool of unbred ideas doubles. Waits until every fund has arrived, so that no try is wasted."""
    if m.name.startswith("alpaca") and m.name != FULL:
        return None
    pool, tried_at = unbred(past), {t["size"] for t in teams(st, m)}
    size = max((n for n in T.SIZES if n <= len(pool)), default=None)
    if size is None or size in tried_at:
        return None
    specs = [r["spec"] for r in pool[:size]]
    r = checks.team(specs, m.research())
    chosen = r.pop("pick")
    if len(chosen) < 3:
        st.add("teams", [{"id": f"none-{size}", "spec": {"team": []}, "size": size, "market": m.name, "version": checks.VERSION, "at": now()}])
        return None
    spec = {"team": [specs[i] for i in chosen]}
    t = {"id": sid(spec), "spec": spec, "name": name(spec), "names": [pool[i]["name"] for i in chosen], "from": "team", "island": "team", "size": size,
         "market": m.name, "version": checks.VERSION, "at": now(), **r}
    st.add("teams", [t])
    return t


# ------------------------------------------------------------------------------------------------ trader
def _rank(r, seen, slots):
    return (is_good(r["id"], seen, slots), far(r), z_of(r))


def _kept(st):
    return (ROOT if st.root == ROOT / "data" else st.root) / "cache-paper" / "samples.npz"


def _shape(m):
    """Says whether kept samples still fit: the same names in the same places on the same days. A fund added to the list moves all the others along."""
    research = lambda q: int(q.prices.index.searchsorted(q.sealed_from))
    said = [m.name, checks.VERSION, str(m.prices.index[0]), research(m), list(m.prices.columns)]
    if m.big is not None:
        said += [research(m.big), m.big.returns.shape[1], [(y, list(t.columns)) for y, t in m.big.tables.items() if y < m.big.sealed_from.year]]
    return hashlib.sha256(json.dumps(said).encode()).hexdigest()[:16]


def load_samples(st, m):
    """Research years never change, so what a strategy held in them is worked out once and kept: {id: (length, places, shares)}. Lost? Then it is worked out again."""
    try:
        with np.load(_kept(st)) as z:
            if str(z["for"]) != _shape(m):
                return {}
            at, size = np.cumsum([0, *z["counts"]]), z["sizes"]
            places, shares = z["places"], z["shares"]
            return {str(i): (int(size[k]), places[at[k]:at[k + 1]], shares[at[k]:at[k + 1]]) for k, i in enumerate(z["ids"])}
    except (OSError, KeyError, ValueError):
        return {}


def save_samples(st, m, got):
    if got:
        _kept(st).parent.mkdir(exist_ok=True)
        np.savez_compressed(_kept(st), **{"for": _shape(m), "ids": np.array(list(got)), "sizes": np.array([v[0] for v in got.values()]),
                                     "counts": np.array([len(v[1]) for v in got.values()]), "places": np.concatenate([v[1] for v in got.values()]), "shares": np.concatenate([v[2] for v in got.values()])})


def sample(W, q):
    """What a strategy held on every seventh day of the research years. Seven, so that it falls on every day of a five or ten day hold."""
    return W[:int(q.prices.index.searchsorted(q.sealed_from))][::7].astype(np.float32).ravel()


def overlaps(x, others):
    """How much x is the same bet as each of the others: the share of their money that sat in the same names on the same days. 1 is a twin."""
    gap, both = np.abs(others - x).sum(1), others.sum(1) + x.sum()
    return np.where(both > 0, (both - gap) / np.maximum(both + gap, 1e-9), 0)


def pick_core(slots, by, seen):
    """The best LIVE of everything on paper, no more than PER_ISLAND from one island while others have some, and at least ROOM from each that has them.
    The practice accounts in lives.py follow these. All the others are tracked just the same."""
    order = sorted((i for i, s in slots.items() if s["state"] == "live" and by[i]["island"] != "team"), key=lambda i: (_rank(by[i], seen, slots), i), reverse=True)
    core = []
    for most in (ROOM, PER_ISLAND):
        for i in order:
            if i not in core and len(core) < LIVE and sum(by[j]["island"] == by[i]["island"] for j in core) < most:
                core.append(i)
    for i, s in slots.items():
        s["core"] = i in core or (s["state"] == "live" and by[i]["island"] == "team")          # the team always counts: there is only ever one


def trader(st, m):
    past, seen = history(st, m), looks(st, m)
    crew = [r for r in teams(st, m) if r["spec"]["team"]]
    by, days = {r["id"]: r for r in past + crew}, [str(d.date()) for d in m.prices.index]
    slots, gone, today, added = st.state["slots"], st.state["gone"], days[-1], 0
    twins, log = st.state.setdefault("twins", {}), paper_log(st)
    for i in [i for i in slots if i not in by or (by[i]["island"] == "team" and i != crew[-1]["id"])]:      # only the newest team trades
        gone[i] = {"why": "made room", "at": today}
        del slots[i]
    if crew and crew[-1]["id"] not in slots and crew[-1]["id"] not in gone:
        slots[crew[-1]["id"]] = {"start": today, "state": "live", "since": today, "returns": 0}
        added += 1
    for i, s in list(slots.items()):
        if by[i]["island"] != "team" and not is_good(i, seen, slots) and not fit(by[i]):
            gone[i] = {"why": "too weak", "at": today}
            del slots[i]
        elif by[i]["island"] != "team" and not is_good(i, seen, slots) and not worth(by[i]) and i not in st.state.get("entered", {}) and len(log.get(i, [])) >= PROOF_DAYS:      # those already running get their 60 days first
            gone[i] = {"why": "made room", "at": today}
            del slots[i]
        elif s["state"] == "bench" and s.get("why") == "made room":      # from when there were only 20 places
            s.update(state="live", since=today, why=None)
    # A sealed fail sits out, unless it was still ahead of the average random pick there.
    new = [r for r in past if r["id"] not in slots and r["id"] not in gone and ((fit(r) and worth(r)) or is_good(r["id"], seen, slots))
           and (r["id"] not in seen or seen[r["id"]]["check"]["ok"] or seen[r["id"]]["check"]["z"] > 0)
           and (twins.get(r["id"]) not in slots or is_good(r["id"], seen, slots))]
    known, kept, fresh = load_samples(st, m) if new else {}, {}, 0      # what each held in the research years, one table per market

    def look(i):
        nonlocal fresh
        q = on(by[i]["spec"], m)
        if i not in known:
            x = sample(weights(by[i]["spec"], q), q)
            at = np.flatnonzero(x)
            known[i], fresh = (len(x), at.astype(np.uint32), x[at]), fresh + 1
        x = np.zeros(known[i][0], np.float32)
        x[known[i][1]] = known[i][2]
        return id(q), x
    for i in slots if new else []:
        if by[i]["island"] != "team":
            k, x = look(i)
            kept.setdefault(k, ([], []))[0].append(i)
            kept[k][1].append(x)
    table = lambda size: np.zeros((len(slots) + len(new) + 1, size), np.float32)      # rows that are never filled take no memory
    tables = {}
    for k, (ids, xs) in kept.items():
        tables[k] = (ids, table(len(xs[0])))
        for j, x in enumerate(xs):
            tables[k][1][j] = x
    kept.clear()
    for r in sorted(new, key=lambda r: (_rank(r, seen, slots), r["id"]), reverse=True):
        i, good = r["id"], is_good(r["id"], seen, slots)
        k, x = look(i)
        if k not in tables:
            tables[k] = ([], table(len(x)))
        ids, T = tables[k]
        same = [ids[j] for j in np.flatnonzero(overlaps(x, T[:len(ids)]) > ALIKE) if ids[j] in slots] if ids else []      # two that are one bet teach nothing extra
        if same and (not good or any(is_good(j, seen, slots) for j in same)):
            twins[i] = same[0]
            continue
        if not same and len(slots) >= MOST:                 # full: whoever has had a fair go and looks weakest makes room for something better
            old = [j for j in slots if by[j]["island"] != "team" and not is_good(j, seen, slots) and j not in st.state.get("entered", {}) and len(log.get(j, [])) >= PROOF_DAYS and _rank(by[j], seen, slots) < _rank(r, seen, slots)]
            if not old:
                continue
            same = [min(old, key=lambda j: _rank(by[j], seen, slots))]
        for j in same:
            gone[j] = {"why": "made room", "at": today}
            del slots[j]
        T[len(ids)] = x
        ids.append(i)
        slots[i] = {"start": today, "state": "live", "since": today, "returns": 0}
        added += 1
    st.state["twins"] = {i: j for i, j in twins.items() if j in slots and i not in slots}
    if fresh:
        save_samples(st, m, {i: v for i, v in known.items() if i in slots})
    pick_core(slots, by, seen)
    fee = real.cost()                                          # what practice orders have really cost, once there are enough days of them
    rows = []
    spy = m.yardstick() if "SPY" in m.prices else None
    for i, s in slots.items():
        q, mine = on(by[i]["spec"], m), log.get(i, [])
        own_days = [str(d.date()) for d in q.prices.index]
        if mine and mine[-1]["day"] not in days:            # prices are behind what is already written: wait
            continue
        start = days.index(mine[-1]["day"]) + 1 if mine else days.index(s["start"])
        if start >= len(days):
            continue
        W = recent(by[i]["spec"], q, len(own_days) - own_days.index(days[start]))
        first = len(own_days) - len(W)
        for t in range(start, len(days)):
            # Two rows back is what was decided two trading days ago, bought a day later and held today.
            k = own_days.index(days[t])
            held, before = (mine[-j]["w"] if len(mine) >= j else {} for j in (2, 3))
            names, earned = q.names(k), dict(zip(q.names(k, earning=True), q.returns[k]))
            was = set(q.names(k - 1, earning=True))              # at New Year the list changes. Who isn't on the new one is sold, and that costs like any sale
            held, before = {c: w for c, w in held.items() if c in earned}, {c: w for c, w in before.items() if c in was}
            d = [held.get(c, 0) - before.get(c, 0) for c in sorted({*held, *before})]
            r = sum(w * earned[c] for c, w in held.items()) - sum(map(abs, d)) * fee + (max(1 - sum(held.values()), 0) * q.cash[k] if mine else 0)
            row = {"id": i, "day": days[t], "w": {names[j]: round(float(W[k - first, j]), 5) for j in np.flatnonzero(W[k - first])},
                   "r": round(float(r), 7), "b": sum(x > 1e-6 for x in d), "s": sum(x < -1e-6 for x in d),
                   "spy": None if spy is None else round(float(spy[t]), 7), "fee": round(fee, 6), "late": t < len(days) - 1, "state": s["state"], "at": now()}
            mine.append(row)
            rows.append(row)
    st.add("paper", rows)
    n, b = sum(s["state"] == "live" and by[i]["island"] != "team" for i, s in slots.items()), sum(s["state"] == "bench" for s in slots.values())
    did = f"{n} on paper" + (" and the team" if any(by[i]["island"] == "team" for i in slots) else "") + (f", {b} on the bench" if b else "") if rows else "Waiting for new prices"
    return did + (f", {added} started" if added else "")


# ------------------------------------------------------------------------------------------------ coach
def small_account(rows, r=None):
    """Paper returns with penny fees, at the small account size every strategy must survive. A team spreads thinner, so it gets the size it needs."""
    size = max(E.SMALL, r["needs"] or 10000) if r and r["island"] == "team" else E.SMALL
    return np.array([q["r"] - (q["b"] * E.BUY_FEE + q["s"] * E.SELL_FEE) / size for q in rows])


def health(rows, r):
    """How paper is going against a realistic version of the backtest. Returns (word, score, worst drop so far).
    It is read every day, so "broken" asks for 2.5 standard errors: at 2, a bot exactly as good as expected was benched within a year in 15% of cases, now in 5%."""
    x = small_account(rows, r)
    want = r["stats"]["yearly"] / E.YEAR * HAIRCUT
    sd = max(r["sd"], 0.002)
    z = float((x.mean() - want) / (sd / len(x) ** 0.5)) if len(x) else 0.0
    fell = E.stats(x)["worst_drop"] if len(x) else 0.0
    limit = min(-0.05, 1.25 * r["stats"]["worst_drop"])
    word = "new" if len(x) < MIN_DAYS and fell > limit else "broken" if fell <= limit or z < -2.5 else "slipping" if z < -1 else "ahead" if z > 1 else "on track"
    return word, z, fell


def autopsy(rows, m):
    """Why a paper strategy slipped: fees, a falling market, a wild one, or the pattern itself fading."""
    days = m.prices.index.searchsorted([np.datetime64(r["day"]) for r in rows])
    days = days[days < len(m.returns)]
    day = m.day
    raw, net = float(np.sum([r["r"] for r in rows])), float(small_account(rows).sum())
    if raw > 0 >= net or (net < 0 and (raw - net) > 0.5 * abs(net)):
        return "costs"
    if float(np.prod(1 + day[days]) - 1) < -0.03:
        return "falling market"
    if day[days].std() > 1.3 * np.median(np.abs(day)) * 1.4826:
        return "wild market"
    return "faded"


def enter(st, slots, seen, today):
    """Who sits the paper exam: {id: the day it was put down for it}. Once a year the core on that day, chosen by its backtests, and only days after that count. Until 31 December 2026 all 937 on paper sat it and
    shared one bar, so that a bot which truly is ahead by as much as it swings in a year had a chance of 1 in 300 within five years. With twenty new names a year the promise to be wrong is the same and the chance is many times better."""
    got = st.state.setdefault("entered", {})
    if not got or (np.datetime64(today) - np.datetime64(max(got.values()))).astype(int) >= 365:
        got.update({i: today for i, s in slots.items() if s.get("core") and s["state"] == "live" and i not in got and not is_good(i, seen, slots)})
    return got


def coach(st, m):
    past, seen, log = history(st, m), looks(st, m), paper_log(st)
    by, slots, gone, notes, said = {r["id"]: r for r in past + teams(st, m)}, st.state["slots"], st.state["gone"], [], []
    note = lambda i, what: notes.append({"id": i, "name": by[i]["name"], "what": what, "at": now()})
    entered = enter(st, slots, seen, str(m.prices.index[-1].date()))
    bar = PROOF * LIVE / max(LIVE, len(entered))            # the more ever sit the paper exam, the more would look proven by luck, so each one's bar rises with their number
    for i in list(slots):
        if i not in by:
            del slots[i]
            continue
        s, rows = slots[i], log.get(i, [])
        since = [r for r in rows if r["day"] > s["since"]]
        if s["state"] == "live":
            word, z, _ = health(since if s["returns"] else rows, by[i])
            s["health"] = word
            if word == "broken":
                cause = autopsy(rows[-60:], on(by[i]["spec"], m))
                st.state.setdefault("stopped", {})[i] = rows[-1]["day"]
                s.update(state="bench", since=rows[-1]["day"], why=cause, proved=False)
                st.state["repairs"].append({"id": i, "cause": cause})
                said.append(f"Benched {by[i]['name']}: {cause}")
                note(i, f"Benched: {WHEN.get(cause, cause)}. Up to 3 repaired copies are being tested.")
            elif i in entered and not is_good(i, seen, slots) and z > 0 and len(rows) // PROOF_DAYS > s.get("exam", 0) and len(late := [r for r in rows if r["day"] > max(entered[i], st.state.get("stopped", {}).get(i, ""))]) >= PROOF_DAYS:
                s["exam"], s["sat"] = len(rows) // PROOF_DAYS, s.get("sat", 0) + 1      # an exam every 60 days, not every day: daily exams hand luck too many tries
                rows = late                                  # only days after it was entered count. And whoever broke is judged on the days since: its good days before would prove it again although it has stopped working
                q = on(by[i]["spec"], m)
                W, days = np.zeros(q.returns.shape), [str(d.date()) for d in q.prices.index]
                for r in rows:
                    if r["day"] in days:
                        t = days.index(r["day"])
                        at = {c: j for j, c in enumerate(q.names(t))}
                        for c, w in r["w"].items():
                            if c in at:
                                W[t, at[c]] = w
                a = days.index(rows[0]["day"])
                kinds = checks.listed(by[i]["spec"], q)
                p = E.names_only(W[a:], q.control[a:], kinds, 2000, seed_of(i))
                mine = bar / (s["sat"] * (s["sat"] + 1))   # half the bar for the first exam, a sixth for the second, a twelfth ... Together never more than the bar, however many years a bot sits exams
                if mine < p <= PROOF:                        # close enough to be worth the many draws a strict bar needs
                    p = E.names_only(W[a:], q.control[a:], kinds, min(int(10 / mine), max(400_000, int(1.5 / mine))), seed_of(i) + 1, mine)
                if p <= mine and small_account(rows, by[i]).sum() > max(0, sum(r["spy"] or 0 for r in rows[1:])):      # rows: those since it last broke
                    s["proved"] = True
                    said.append(f"{by[i]['name']} proved itself on paper")
                    note(i, f"Proved itself: {len(rows)} paper days, ahead of SPY and of all but 1 in {round(1 / mine):,} random picks.")
        else:
            x = small_account(since, by[i])
            if len(x) >= BACK_DAYS and x.sum() > 0 and x.mean() >= 0.5 * by[i]["stats"]["yearly"] / E.YEAR:
                s.update(state="live", since=rows[-1]["day"], returns=s["returns"] + 1, why=None, health="new")
                said.append(f"{by[i]['name']} is back")
                note(i, f"Back from the bench after {len(x)} days: it recovered.")
            elif len(x) >= BENCH_DAYS:
                gone[i] = {"why": s["why"], "at": rows[-1]["day"]}
                del slots[i]
                note(i, f"Let go after {len(x)} days on the bench without recovering. Its repairs live on.")
    st.add("lessons", notes)
    st.state["learning"] = learning(past)
    if said:
        return "; ".join(said[:3])
    best = sorted(((v[1] / v[0], v[0], k) for k, v in lessons(past)["fixes"].items() if v[0] >= 8), reverse=True)
    if best:
        cause, how = best[0][2].split("|")
        return f"When {WHEN[cause]}, {DO[how]} helped {best[0][0]:.0%} of the time"
    return "Not enough results to learn from yet"
